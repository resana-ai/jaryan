<p align="center"><img src="services/jaryan-web/public/reference/mark.svg" alt="Jaryan" width="64" height="64"></p>

<h1 align="center">Jaryan</h1>

<p align="center"><strong>Find the posting. Remember the follow-up.</strong></p>

Jaryan keeps your job search connected to the original listing. Check the source, save promising opportunities and track what happened after you applied. A single report shows which applications are turning into interviews.

<p align="center">
<a href="docs/guide/en/features.md"><img src="docs/guide/badges/features.svg" alt="14 Guides" height="28"></a>
<a href="docs/guide/en/interfaces.md#http-operations"><img src="docs/guide/badges/interfaces.svg" alt="76 API" height="28"></a>
<a href="docs/guide/en/agents.md#registered-workflows"><img src="docs/guide/badges/agents.svg" alt="2 Workflows" height="28"></a>
<a href="docs/guide/en/interfaces.md#mcp-tools"><img src="docs/guide/badges/tools.svg" alt="39 MCP tools" height="28"></a>
<a href="docs/guide/en/deployment.md#deploy-kubernetes"><img src="docs/guide/badges/kubernetes.svg" alt="7 Workloads" height="28"></a>
</p>

<p align="center">
<a href="DEVELOPMENT.md"><img src="docs/guide/badges/python.svg" alt="Python" height="28"></a>
<a href="docs/guide/en/interfaces.md"><img src="docs/guide/badges/fastapi.svg" alt="FastAPI" height="28"></a>
<a href="docs/architecture/system.json"><img src="docs/guide/badges/postgres.svg" alt="PostgreSQL" height="28"></a>
<a href="docs/guide/en/index.md"><img src="docs/guide/badges/web.svg" alt="Next.js" height="28"></a>
</p>

<p align="center">
<a href="docs/guide/en/index.md">Start here</a> · <a href="docs/guide/en/features.md">Features</a> · <a href="docs/guide/en/agents.md">AI agents</a> · <a href="docs/guide/en/deployment.md#deploy-kubernetes">Kubernetes</a> · <a href="docs/guide/en/deployment.md#deploy-infrastructure">OpenTofu &amp; Terraform</a> · <a href="docs/guide/en/interfaces.md">API and MCP</a> · <a href="docs/explore.html">Interactive manual (open from checkout)</a>
</p>

<p align="center">
<a href="docs/guide/en/features.md">
<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/images/journey.png">
  <img src="docs/images/journey.gif" alt="Jaryan workflow. Search jobs → Check a posting before you apply → Save postings for later" width="100%">
</picture>
</a>
</p>

**1** [Search jobs](docs/guide/en/features.md#topic-search-jobs) · **2** [Check a posting before you apply](docs/guide/en/features.md#topic-check-posting) · **3** [Save postings for later](docs/guide/en/features.md#topic-save-jobs)

### Inside Jaryan

Turn an open tab into a job you can follow up on. Search openings from many sources in one place, set alerts and track every application.

[![Jaryan home in dark mode](docs/images/resana-dark.png)](docs/guide/en/index.md)

## Start with a real task

### Find a remote job worth following up on

Search for remote support roles. Compare the posting date, employer and original source before saving one opening. Set a reminder and check its position on the board when the employer replies.

**[See which roles are still saved and which have reached the interview stage.](docs/guide/en/features.md#topic-track-applications)**

![See which roles are still saved and which have reached the interview stage.](docs/images/workspace.png)

### Follow the workflow

<p align="center"><img src="docs/guide/figures/guide-search-jobs.svg" alt="Search jobs" width="624"></p>

| Step | Guide | How to check your work |
| --- | --- | --- |
| 1 | [Search jobs](docs/guide/en/features.md#topic-search-jobs) | Open a result and check when and where the employer posted it. |
| 2 | [Check a posting before you apply](docs/guide/en/features.md#topic-check-posting) | Follow the source link. Report a mismatch without including personal details. |
| 3 | [Save postings for later](docs/guide/en/features.md#topic-save-jobs) | Reopen Saved jobs. The entry stays there even if the original posting closes. |

**[Review eight tracker cards, including three saved roles and five applications.](docs/guide/en/features.md#topic-track-applications)**

![Review eight tracker cards, including three saved roles and five applications.](docs/images/workflow.png)

> [!TIP]
> **The saved job belongs to the signed-in account.** Follow the original posting before applying. Check the date, location and employer. If two listings describe one vacancy, keep the current source and review the saved record before preparing a new application.

**[Check the report for five applications, two interviews and one offer.](docs/guide/en/features.md#topic-track-applications)**

![Check the report for five applications, two interviews and one offer.](docs/images/detail.png)

### Give every application a next step

Arrange the columns in the order you use, from saved roles to offers. After an interview, open the card, record the contact and add a follow-up date. If the card links to a posting, reopen it to check whether the role is still open.

**[Name and reorder the stages of your job search.](docs/guide/en/features.md#topic-track-applications)**

![Name and reorder the stages of your job search.](docs/images/page.png)

## AI agents and human review

<p>
<a href="docs/guide/en/agents.md"><img src="docs/guide/badges/copilot.svg" alt="AI assistant" height="28"></a>
<a href="docs/guide/en/agents.md#access-and-effects"><img src="docs/guide/badges/permissions.svg" alt="Permissions" height="28"></a>
</p>

Open Copilot in the relevant account. Try this request against a record you can inspect.

<p align="center"><img src="docs/guide/figures/ai.svg" alt="Request, assistant and review in Jaryan" width="624"></p>

> [!NOTE]
> List my open saved jobs in Jaryan by title and employer. For each matching tracker card, show the next action date if one is set. Leave all cards unchanged.

Choose **Review my saved jobs** in the workflow guide. The registered agent is `resana.talent_copilot`. This sequence uses registered tools. Reopen the source before applying. A saved card can outlive a posting. If a source needs a separate account, check its connection and search the other authorized sources in the meantime.

<details>
<summary>Trace the agent’s tool calls</summary>

```mermaid
sequenceDiagram
    actor Person
    participant Run as Workflow
    participant P0 as Jaryan
    Person->>Run: jaryan_saved
    Note over Person,Run: Check account, permissions and inputs
    Run->>P0: list_saved_jobs
    P0-->>Run: Result or request for review
    Run->>P0: list_tracked_applications
    P0-->>Run: Result or request for review
    Run-->>Person: Inspect the record and any outstanding decision
```

</details>

> [!IMPORTANT]
> Check the active account and workspace before confirming a proposal. If a tool stops at a permission or approval step, inspect the saved record before retrying.

[![The Jaryan AI guide and example request](docs/images/assistant-guide.png)](docs/guide/en/agents.md)

> [!CAUTION]
> A saved posting can outlive the opening. Reopen the original listing and check who receives the application before sending any documents.

**[Set a follow-up reminder on the Service designer card.](docs/guide/en/features.md#topic-set-reminder)**

![Set a follow-up reminder on the Service designer card.](docs/images/context.png)

## System design

Jaryan links a posting to its source. Compare its status and date with the original before saving it or setting an alert. Source availability depends on the connector. Reuse the selected opening when tailoring a résumé in Vitrin or preparing an application in Jooya. Check the employer and source address before approving the next step.

[![Jaryan system architecture, components and data flow](docs/images/system-design.png)](docs/images/system-design.svg)

Open the [architecture explorer](docs/architecture/explore.html) in your checkout. Select a service to follow the request, trace a Copilot review or change replica counts to see how Kubernetes resource requests change.

[Open the vector diagram](docs/images/system-design.svg) · [Diagram source](docs/architecture/system.py) · [Components and data paths](docs/architecture/system.json) · [Rendering instructions](docs/architecture/render.md)

<details>
<summary>Trace an individual request</summary>

```mermaid
flowchart LR
  U["Job seeker"] --> W["Search and source"]
  W --> P["Jaryan API"]
  P --> C["Listing details"]
  C --> S[("A saved opening")]
  U -. "Connected workflow" .-> A["Resana Copilot"]
  A --> G["Core identity and tool policy"]
  G --> P
  A -. "Optional inference" .-> M["Model router"]
  S --> V["Job sources"]
```

</details>

**76 documented HTTP operations** · **39 MCP tools** · **2 guided workflows** · **14 feature guides**

Use the [interface inventory](docs/guide/en/interfaces.md) to identify the operation and its product. The [interactive reference](services/jaryan-web/public/reference/index.html) includes the exported request and response definitions. A registered tool still needs the relevant user's access and an enabled product.

## Install with Docker

<p>
<a href="docs/guide/en/deployment.md#deploy-docker"><img src="docs/guide/badges/docker.svg" alt="Docker Compose" height="28"></a>
</p>

Run these commands in a checkout of this repository with Docker, Compose v2 and Make available. Start Core first. Reserve host port 5433 for Jaryan PostgreSQL. The app profile starts the API, source directory and web client with their dependencies. Use a distinct server-side session secret and register the service credential for connected calls. Keep alerts and bot delivery off during rehearsal.

```bash
set -eu
export JARYAN_POSTGRES_PORT=5433
docker compose --profile app up -d --build api sources web
```

Open [the development site](http://localhost:3310). Reserve the published host ports `3310`, `5433`, `8001`, `8002`, `9092`, `9200`, `9310`, `29092` when running the complete development stack. Use the same Compose project when reading the logs.

```bash
docker compose --profile app ps
docker compose --profile app logs --tail=60 api web sources
```

[Deployment guide](docs/guide/en/deployment.md) · [First workflow](docs/guide/en/features.md) · [Developer setup](DEVELOPMENT.md)

## Kubernetes and Helm

<p>
<a href="docs/guide/en/deployment.md#deploy-kubernetes"><img src="docs/guide/badges/helm.svg" alt="Helm" height="28"></a>
</p>

<p align="center"><img src="docs/guide/figures/kubernetes.svg" alt="Jaryan Helm chart and 7 workloads" width="624"></p>

The [jaryan chart](deploy/helm/jaryan/Chart.yaml) describes 7 application components. Inspect its [values](deploy/helm/jaryan/values.yaml) and render a preview before selecting an environment.

```bash
set -eu
umask 077
chart=deploy/helm/jaryan
helm lint "$chart"
preview=$(mktemp)
helm template jaryan "$chart" --namespace resana > "$preview"
grep '^kind:' "$preview" | sort | uniq -c
printf 'Review %s locally\n' "$preview"
```

| Chart key | Enabled | Replicas | CPU request | Memory request | Autoscaling |
| --- | --- | --- | --- | --- | --- |
| `components.api` | Yes | 3 | 250m | 256Mi | HPA 3–20 |
| `components.worker` | Yes | 2 | 100m | 256Mi | Off |
| `components.web` | Yes | 3 | 100m | 192Mi | HPA 3–10 |
| `components.bot` | Yes | 2 | 250m | 256Mi | HPA 2–10 |
| `components.sources` | Yes | 2 | 350m | 384Mi | HPA 2–10 |
| `components.normalizer` | Yes | 2 | 500m | 512Mi | HPA 2–10 |
| `components.alerts` | Yes | 2 | 250m | 256Mi | HPA 2–10 |

At the chart minimum, 16 application pods request 3.95 CPU cores and 4,672 MiB of RAM. [Compare replica counts](docs/explore.html?lang=en#kubernetes) in the downloaded guide and export the estimate as JSON.

The table shows requests per replica and the chart’s autoscaling range. A dash means the value is unspecified. KEDA workloads require its operator and event sources.

> [!WARNING]
> Allow capacity for data services, system pods and overlapping replicas during a rollout. Keep cluster credentials and production values out of the checkout.

Compare the last source update, normalized records and the public search index. A healthy web response can still show stale jobs. Inspect a saved posting and its upstream URL before replaying an import or delivering an alert.

## Ansible release checks

<p>
<a href="docs/guide/en/deployment.md#deploy-ansible"><img src="docs/guide/badges/ansible.svg" alt="Ansible" height="28"></a>
</p>

Use [the release playbook](deploy/ansible/release.yml) from the product checkout. The initial check leaves the cluster unchanged. Prepare an absolute, private values file for your target environment.

```bash
python3.13 -m venv .release-venv
. .release-venv/bin/activate
python -m pip install ansible==13.8.0
ansible-galaxy collection list kubernetes.core
helm version --short
ansible-playbook -i localhost, deploy/ansible/release.yml --check
```

[Review values, rollout and recovery](docs/guide/en/deployment.md) before enabling an install. Choose a single owner for a release. Check the existing state before switching tools.

## OpenTofu, Terraform and GitOps

<p>
<a href="docs/guide/en/deployment.md#deploy-infrastructure"><img src="docs/guide/badges/tofu.svg" alt="OpenTofu" height="28"></a>
<a href="deploy/cloud/preview/main.tf"><img src="docs/guide/badges/terraform.svg" alt="Terraform" height="28"></a>
<a href="docs/guide/en/deployment.md#deploy-vagrant"><img src="docs/guide/badges/vagrant.svg" alt="Vagrant" height="28"></a>
<a href="docs/guide/en/deployment.md#deploy-flux"><img src="docs/guide/badges/flux.svg" alt="Flux GitOps" height="28"></a>
</p>

<p align="center"><img src="docs/guide/figures/infrastructure.svg" alt="OpenTofu, Helm and Terraform" width="624"></p>

Compare a local render of the jaryan chart with the Helm provider. Install Python 3.10+, Helm 3 and one of the two supported engines. Pick one command and set the preview Kubernetes version to match your target.

```bash
python3 deploy/cloud/run.py preview tofu --kube-version 1.35.0
python3 deploy/cloud/run.py preview terraform --kube-version 1.35.0
```

The sample chart renders **48 Kubernetes objects** without test hooks. Open the [OpenTofu guide](docs/explore.html?lang=en&engine=tofu#infrastructure) or [Terraform guide](docs/explore.html?lang=en&engine=terraform#infrastructure) in the checkout to compare the JSON counts, then review the plan with the release owner.

| Path | What it does |
| --- | --- |
| [OpenTofu and Terraform](deploy/cloud/preview/main.tf) | Compare resources by kind with a provider plan. The preview has no writable release. |
| [Remote state](deploy/cloud/release/main.tf) | Prepare a separate stage, review the Kubernetes namespace and lock state before applying a plan. |
| [Vagrant lab](deploy/cloud/Vagrantfile) | Package the chart at HEAD. Compare both engines in an isolated Ubuntu or Debian guest. |
| [Flux GitOps](deploy/cloud/run.py) | Generate a suspended HelmRelease for a reviewed Git source and a namespace-scoped values Secret. |

### Verify a release from GitHub and GHCR

<p>
<a href="docs/releases.md"><img src="docs/guide/badges/ghcr.svg" alt="GHCR" height="28"></a>
<a href=".github/workflows/release.yml"><img src="docs/guide/badges/signatures.svg" alt="Signatures" height="28"></a>
</p>

[Download the release package](https://github.com/resana-ai/jaryan/releases) · [Browse GitHub Packages](https://github.com/orgs/resana-ai/packages)

Before rolling out Jaryan, match the signed container images to the Helm chart and Git commit. The [release guide](docs/releases.md) lists the image paths, checksums and verification commands.

[Follow the release, VM and GitOps instructions](docs/guide/en/deployment.md) · [Explore the interactive guide](docs/explore.html#infrastructure)

## Explore the guides

[![Jaryan interactive manual in dark mode](docs/images/manual-dark.png)](docs/explore.html)

Open `docs/explore.html` from the checkout in your browser. Select a numbered part of the illustration, search for a feature with **Ctrl+K** and follow its links to the relevant API and agent tools. The Markdown editions work directly in the repository.

[English guides](docs/guide/en/index.md) · [Workflow steps](docs/guide/en/agents.md) · [API inventory](docs/guide/en/interfaces.md)

[Docker Compose](docs/guide/en/deployment.md#deploy-docker) · [Helm](docs/guide/en/deployment.md#deploy-kubernetes) · [Ansible](docs/guide/en/deployment.md#deploy-ansible) · [OpenTofu and Terraform](docs/guide/en/deployment.md#deploy-infrastructure) · [Vagrant](docs/guide/en/deployment.md#deploy-vagrant) · [Flux](docs/guide/en/deployment.md#deploy-flux)
