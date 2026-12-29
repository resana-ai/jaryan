# Issue INFRA-002: Helm Umbrella Subchart Dependency Verification on Domestic Networks

## Metadata
- **Issue ID**: INFRA-002
- **Severity**: Medium
- **Category**: Kubernetes / Helm Infrastructure
- **Component**: `deploy/helm/jaryan`
- **Applicable Standards**:
  - `docs/rules/engineering-handbook.md §11.1` (Helm chart on shared library resana-service)
  - `docs/rules/engineering-handbook.md §21` (Domestic Network Restrictions & Mirroring)

---

## 1. Description & Code Evidence

In `deploy/helm/jaryan/Chart.yaml` (lines 14–17):
```yaml
dependencies:
  - name: resana-service
    version: "~3.0.0"
    repository: oci://ghcr.io/resana-ai/charts
```
The chart dependency is defined pointing to GitHub Container Registry (`ghcr.io`).

While `deploy/helm/jaryan/charts/resana-service-*.tgz` currently exists locally in the repository archive, executing:
```bash
helm dependency update deploy/helm/jaryan
```
will attempt to connect to `ghcr.io`. Under domestic network constraints in Iran, requests to `ghcr.io` frequently suffer from DNS poisoning, packet inspection throttling, or intermittent connectivity cuts.

---

## 2. Impact & Risk Analysis

1. **CI/CD Deployment Failure in Iranian Clusters**: If an automated deployment job or Argo CD cluster controller attempts to build dependencies without access to `ghcr.io`, the sync fails with `repository unreachable`.
2. **Cluster Rollout Delays**: Progressive rollouts are blocked if the base template cannot be resolved.

---

## 3. Expected Architecture per Handbook (§21)

All OCI charts and container images must be mirrored to an internal, highly available **Harbor** registry hosted within the domestic infrastructure:
`oci://harbor.internal.resana.ai/charts/resana-service`

---

## 4. Remediation Steps

1. **Vendor Chart Archive**: Ensure `charts/resana-service-*.tgz` remains committed in version control or cached in the artifact repository.
2. **Configure Harbor Mirror in Argo CD**: Update the Argo CD `ApplicationSet` in `gitops/` to map `ghcr.io/resana-ai/charts` to the domestic Harbor mirror.
3. **Add Mirror Override to Helm Values**: Provide a `repository` override flag in `deploy/helm/jaryan/values.yaml` for offline cluster builds.
