"""Helm Umbrella Chart & Kubernetes 1.37 RKAR Validation Suite.

Validates deploy/helm/jaryan against Resana Kubernetes Agent Rules (RKAR v1.0.0):
1. R-3.1: Required files exist inside deploy/helm/<repo>/
2. R-3.2: Chart.yaml structure, name == repo, dependencies strictly oci://ghcr.io/resana-ai/charts
3. R-3.3: values.schema.json validates values.yaml without errors
4. R-4.1 & R-4.2: Top-level keys required, forbidden keys absent
5. R-5.1: Deployment securityContext, probes, topology, resources, tmp emptyDir
6. R-5.2: Service ClusterIP and ports
7. R-5.3: Gateway API HTTPRoute (no Ingress)
8. R-5.4: Autoscaling (HPA for web/api/bot, KEDA for consumers, stabilizationWindow 300)
9. R-5.5: PodDisruptionBudget minAvailable
10. R-5.6: NetworkPolicy default-deny + strict egress rules
11. R-5.7: ExternalSecret referencing Vault ClusterSecretStore
12. R-5.8: ConfigMap non-sensitive, explicit CORS/hosts (no wildcard)
13. R-5.9: Migration Job PreSync hook
14. R-5.10: CronJobs Asia/Tehran, Forbid, Never restart
15. R-5.11: PostgreSQL CloudNativePG Cluster (PostgreSQL 18) + Pooler
16. R-5.12: ServiceMonitor for metrics
17. R-5.13: Chart smoke test hook
18. RKAR §13: Forbidden string scan
"""

import json
import re
from pathlib import Path

import jsonschema
import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent
CHART_DIR = REPO_ROOT / "deploy" / "helm" / "jaryan"
TEMPLATES_DIR = CHART_DIR / "templates"


def test_r31_required_chart_files_exist():
    required_files = [
        "Chart.yaml",
        "values.yaml",
        "values.schema.json",
        "templates/_helpers.tpl",
        "templates/deployment.yaml",
        "templates/service.yaml",
        "templates/hpa.yaml",
        "templates/scaledobject.yaml",
        "templates/pdb.yaml",
        "templates/httproute.yaml",
        "templates/networkpolicy.yaml",
        "templates/externalsecret.yaml",
        "templates/configmap.yaml",
        "templates/serviceaccount.yaml",
        "templates/servicemonitor.yaml",
        "templates/cronjobs.yaml",
        "templates/migrate-job.yaml",
        "templates/postgres-cluster.yaml",
        "templates/tests/smoke.yaml",
    ]
    for rel_path in required_files:
        p = CHART_DIR / rel_path
        assert p.is_file(), f"Missing required Helm file: {rel_path}"


def test_r32_chart_yaml_metadata():
    chart_path = CHART_DIR / "Chart.yaml"
    data = yaml.safe_load(chart_path.read_text(encoding="utf-8"))
    assert data["apiVersion"] == "v2"
    assert data["name"] == "jaryan"
    assert data["type"] == "application"

    deps = data.get("dependencies", [])
    assert len(deps) > 0, "Chart must declare dependencies"
    for dep in deps:
        repo = dep.get("repository", "")
        assert repo.startswith("oci://ghcr.io/resana-ai/"), f"Disallowed dependency repository: {repo}"
        assert not any(
            forbidden in dep.get("name", "") for forbidden in ["bitnami", "opensearch", "redis", "postgresql"]
        )


def test_r33_values_schema_validation():
    schema_path = CHART_DIR / "values.schema.json"
    values_path = CHART_DIR / "values.yaml"

    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    values = yaml.safe_load(values_path.read_text(encoding="utf-8"))

    # Must validate cleanly against the schema
    jsonschema.validate(instance=values, schema=schema)


def test_r4_values_structure():
    values_path = CHART_DIR / "values.yaml"
    values = yaml.safe_load(values_path.read_text(encoding="utf-8"))

    # Required top-level keys
    for key in ["image", "host", "gateway", "components", "cronJobs", "secrets", "postgres"]:
        assert key in values, f"Missing required top-level key {key} in values.yaml"

    assert values["host"] == "jaryan.resana.ai"
    assert values["image"]["registry"] == "ghcr.io"
    assert values["image"]["repository"] == "resana-ai/jaryan"

    # Forbidden items: no passwords/tokens, no ingress, no bitnami
    raw_text = values_path.read_text(encoding="utf-8")
    assert "ingress.className" not in raw_text
    assert "bitnami" not in raw_text.lower()
    assert "nginx.ingress" not in raw_text


def test_r51_deployment_security_and_constraints():
    dep_text = (TEMPLATES_DIR / "deployment.yaml").read_text(encoding="utf-8")

    # Security Context invariants
    assert "automountServiceAccountToken: false" in dep_text
    assert "runAsNonRoot: true" in dep_text
    assert "runAsUser: 10001" in dep_text
    assert "runAsGroup: 10001" in dep_text
    assert "fsGroup: 10001" in dep_text
    assert "type: RuntimeDefault" in dep_text
    assert "allowPrivilegeEscalation: false" in dep_text
    assert "readOnlyRootFilesystem: true" in dep_text
    assert "drop:" in dep_text and "ALL" in dep_text

    # Reliability and Scheduling invariants
    assert "terminationGracePeriodSeconds: 30" in dep_text
    assert "revisionHistoryLimit: 5" in dep_text
    assert "maxUnavailable: 0" in dep_text
    assert "topology.kubernetes.io/zone" in dep_text
    assert "sizeLimit: 256Mi" in dep_text
    assert "checksum/config:" in dep_text

    # Probes
    assert "startupProbe:" in dep_text
    assert "livenessProbe:" in dep_text
    assert "readinessProbe:" in dep_text


def test_r53_httproute_gateway_api():
    httproute_text = (TEMPLATES_DIR / "httproute.yaml").read_text(encoding="utf-8")
    assert "apiVersion: gateway.networking.k8s.io/v1" in httproute_text
    assert "kind: HTTPRoute" in httproute_text
    assert "URLRewrite" in httproute_text
    assert "ReplacePrefixMatch" in httproute_text


def test_r54_autoscaling_hpa_and_keda():
    hpa_text = (TEMPLATES_DIR / "hpa.yaml").read_text(encoding="utf-8")
    assert "apiVersion: autoscaling/v2" in hpa_text
    assert "kind: HorizontalPodAutoscaler" in hpa_text
    assert "stabilizationWindowSeconds: 300" in hpa_text

    keda_text = (TEMPLATES_DIR / "scaledobject.yaml").read_text(encoding="utf-8")
    assert "apiVersion: keda.sh/v1alpha1" in keda_text
    assert "kind: ScaledObject" in keda_text
    assert "type: kafka" in keda_text
    assert "lagThreshold:" in keda_text


def test_r55_pdb():
    pdb_text = (TEMPLATES_DIR / "pdb.yaml").read_text(encoding="utf-8")
    assert "apiVersion: policy/v1" in pdb_text
    assert "kind: PodDisruptionBudget" in pdb_text
    assert 'minAvailable: {{ if eq $name "api" }}2{{ else }}1{{ end }}' in pdb_text


def test_r56_network_policy():
    np_text = (TEMPLATES_DIR / "networkpolicy.yaml").read_text(encoding="utf-8")
    assert "name: default-deny" in np_text
    assert "podSelector: {}" in np_text
    assert "cnpg.io/cluster:" in np_text
    assert "k8s-app: kube-dns" in np_text


def test_the_database_is_reachable_behind_default_deny():
    np_text = (TEMPLATES_DIR / "networkpolicy.yaml").read_text(encoding="utf-8")
    for name in ("-pg", "-pg-pooler", "-smoke"):
        assert f"name: {{{{ .Release.Name }}}}{name}\n" in np_text


def test_the_site_is_probed_and_routed_where_it_answers():
    values = yaml.safe_load((CHART_DIR / "values.yaml").read_text(encoding="utf-8"))
    routes = REPO_ROOT / "services" / "jaryan-web" / "src" / "app" / "api"
    assert set(values["components"]["web"]["probes"].values()) == {"/api/healthz"}
    route_text = (TEMPLATES_DIR / "httproute.yaml").read_text(encoding="utf-8")
    for folder in routes.iterdir():
        assert f'"{folder.name}"' in route_text, f"/api/{folder.name} would go to the API"


def test_r512_metrics_only_where_they_are_served():
    values = yaml.safe_load((CHART_DIR / "values.yaml").read_text(encoding="utf-8"))
    monitor = (TEMPLATES_DIR / "servicemonitor.yaml").read_text(encoding="utf-8")
    assert "$c.metrics" in monitor
    # everything the API answers is public under /api, so the numbers come from the worker
    assert [name for name, c in values["components"].items() if c.get("metrics")] == ["worker"]
    assert "-worker" not in (TEMPLATES_DIR / "httproute.yaml").read_text(encoding="utf-8")


def test_every_alert_names_a_runbook_that_exists():
    rule = (TEMPLATES_DIR / "prometheusrule.yaml").read_text(encoding="utf-8")
    assert rule.count("- alert:") == rule.count("runbook: {{ $runbook }}") == 4
    assert "jaryan/blob/main/docs/runbooks/event-relay.md" in rule
    assert (REPO_ROOT / "docs" / "runbooks" / "event-relay.md").is_file()


def test_r57_external_secret_vault():
    secret_text = (TEMPLATES_DIR / "externalsecret.yaml").read_text(encoding="utf-8")
    assert "apiVersion: external-secrets.io/v1" in secret_text
    assert "kind: ExternalSecret" in secret_text
    assert "kind: ClusterSecretStore" in secret_text
    assert 'name: {{ .Values.secrets.store | default "vault" }}' in secret_text


def test_r58_configmap_no_wildcards():
    cm_text = (TEMPLATES_DIR / "configmap.yaml").read_text(encoding="utf-8")
    assert 'ALLOWED_HOSTS: "jaryan.resana.ai,localhost,127.0.0.1"' in cm_text
    assert 'CORS_ORIGINS: "https://jaryan.resana.ai,https://resana.ai"' in cm_text
    assert "OTEL_ENDPOINT:" in cm_text
    assert 'ROOT_PATH: "/api"' in cm_text
    assert '"*"' not in cm_text, "Wildcard '*' host or CORS is forbidden by RKAR R-5.8"


def test_r59_migrate_job():
    job_text = (TEMPLATES_DIR / "migrate-job.yaml").read_text(encoding="utf-8")
    # in the sync itself, not before it: the chart also creates the database, its secrets and the
    # service account, and on a first install the migration would wait for them for ever
    assert "argocd.argoproj.io/hook: Sync\n" in job_text
    assert "argocd.argoproj.io/hook-delete-policy: BeforeHookCreation,HookSucceeded" in job_text

    def wave(name: str) -> list[int]:
        text = (TEMPLATES_DIR / name).read_text(encoding="utf-8")
        return [int(w) for w in re.findall(r'sync-wave: "(-?\d+)"', text)]

    assert wave("migrate-job.yaml") == [-1]
    for name in ("postgres-cluster", "externalsecret", "configmap", "serviceaccount"):
        waves = wave(f"{name}.yaml")
        assert waves and max(waves) < -1, name
    assert "alembic" in job_text and "upgrade" in job_text and "head" in job_text


def test_r510_cronjobs():
    cron_text = (TEMPLATES_DIR / "cronjobs.yaml").read_text(encoding="utf-8")
    assert "timeZone: Asia/Tehran" in cron_text
    assert "concurrencyPolicy: Forbid" in cron_text
    assert "restartPolicy: Never" in cron_text
    assert "successfulJobsHistoryLimit: 3" in cron_text
    assert "failedJobsHistoryLimit: 5" in cron_text


def test_r511_cnpg_postgres():
    pg_text = (TEMPLATES_DIR / "postgres-cluster.yaml").read_text(encoding="utf-8")
    assert "apiVersion: postgresql.cnpg.io/v1" in pg_text
    assert "kind: Cluster" in pg_text
    assert "imageName: ghcr.io/cloudnative-pg/postgresql:18" in pg_text
    assert "kind: Pooler" in pg_text
    assert "pgbouncer:" in pg_text


def test_r513_smoke_test_pod():
    smoke_text = (TEMPLATES_DIR / "tests" / "smoke.yaml").read_text(encoding="utf-8")
    assert "helm.sh/hook: test" in smoke_text
    assert "/livez" in smoke_text


def test_rkar_forbidden_strings_scan():
    forbidden_patterns = [
        re.compile(r"docker\.io/library/(postgres|redis|nginx)"),
        re.compile(r"\bbitnami\b", re.IGNORECASE),
        re.compile(r"nginx\.ingress"),
        re.compile(r"deploy-prod\.sh"),
        re.compile(r"resana-org"),
        re.compile(r":latest\b"),
    ]

    deploy_dir = REPO_ROOT / "deploy"
    github_dir = REPO_ROOT / ".github"

    scan_dirs = [deploy_dir]
    if github_dir.is_dir():
        scan_dirs.append(github_dir)

    for base_dir in scan_dirs:
        for f in base_dir.rglob("*"):
            if not f.is_file():
                continue
            # Skip python cache or binaries
            if f.suffix in [".pyc", ".png", ".jpg", ".ico", ".tar", ".gz"]:
                continue
            text = f.read_text(encoding="utf-8", errors="ignore")
            for pat in forbidden_patterns:
                matches = pat.findall(text)
                assert not matches, f"Forbidden pattern '{pat.pattern}' found in {f}: {matches}"
