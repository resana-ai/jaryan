# Jaryan · AI agents

[Introduction](index.md) · [Features](features.md) · **AI agents** · [Interfaces](interfaces.md) · [Deployment](deployment.md) · [فارسی](../fa/agents.md)

Search for remote support roles. Compare the posting date, employer and original source before saving one opening. Set a reminder and check its position on the board when the employer replies.

<p align="center"><img src="../figures/ai.svg" alt="Request, assistant and review" width="496"></p>

## Try this request

> List my open saved jobs in Jaryan by title and employer. For each matching tracker card, show the next action date if one is set. Leave all cards unchanged.

Open Copilot and check the active account, product and workspace. Choose a record you can inspect yourself. If several records match, identify the intended one before continuing.

![Jaryan](../../images/assistant-guide.png)

## Review my saved jobs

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

The diagram follows the published workflow definition. A free-form model request can choose a different route. Read the inputs and tool order below before starting.

Reopen the source before applying. A saved card can outlive a posting. If a source needs a separate account, check its connection and search the other authorized sources in the meantime.

Follow the original posting before applying. Check the date, location and employer. If two listings describe one vacancy, keep the current source and review the saved record before preparing a new application.

## Registered workflows

### Find openings and check my résumés

`job_search` · `resana.talent_copilot` · Tool sequence

**Inputs** `job`

1. `jaryan.search_jobs`
2. `vitrin.list_resumes`
3. `jooya.list_jooya_applications`

### Review my saved jobs

`jaryan_saved` · `resana.talent_copilot` · Tool sequence

**Inputs** —

1. `jaryan.list_saved_jobs`
2. `jaryan.list_tracked_applications`

## Access and effects

<p align="center"><img src="../figures/access.svg" alt="Consent, scopes and restrictions" width="496"></p>

The list below describes registered tools. Product installation, consent, delegated scopes and the current role determine what a particular assistant can use. Direct product access and assistant access are checked separately.

`outward` × 1 · `read` × 19 · `write` × 19

For a proposed change, compare the destination, contents, subject and effect with the source. Decline a stale proposal. After approval, open the resulting record in the product. For external actions, check the separate delivery or acceptance receipt.

[Interface and permission inventory](interfaces.md)

## Connect a model in Core

Configure inference on the Core service. Supply the credential through the server's secret manager. Keep it out of the browser, repository, image and logs. Free routes depend on provider capacity and the models currently in its catalogue.

```dotenv
CORE_AI_FREE_MODELS_ONLY=true
CORE_AI_OPENROUTER_DATA_COLLECTION=deny
CORE_AI_TRACE_CONTENT=false
```

For OpenRouter, provide `CORE_AI_OPENROUTER_API_KEY` on the server. Use a synthetic record and inspect the selected route, usage, cost, result and run identifier. A guided workflow may complete entirely through tools. Look for the actual inference receipt to confirm a model call.

## When a run stops

| Symptom | Next check |
| --- | --- |
| Tool unavailable | Check installation, account, scope and consent in that order. |
| Waiting for a decision | Inspect the revision, the eligible reviewer and required votes. |
| Incomplete model response | Keep the original draft. Inspect the finish reason and route capacity. |
| Unknown outcome after retry | Read the run history and target record before submitting another change. |

Compare the last source update, normalized records and the public search index. A healthy web response can still show stale jobs. Inspect a saved posting and its upstream URL before replaying an import or delivering an alert.

[Introduction](index.md) · [Features](features.md) · **AI agents** · [Interfaces](interfaces.md) · [Deployment](deployment.md)
