# Jaryan · Interfaces

[Introduction](index.md) · [Features](features.md) · [AI agents](agents.md) · **Interfaces** · [Deployment](deployment.md) · [فارسی](../fa/interfaces.md)

Reuse the selected opening when tailoring a résumé in Vitrin or preparing an application in Jooya. Check the employer and source address before approving the next step.

<p align="center"><img src="../figures/connections.svg" alt="Service handoff and event delivery" width="496"></p>

Use the service base URL and audience-bound token for the target environment. Substitute identifiers from an authorized record. Inspect parameters, request fields and response types in the interactive reference before sending a request.

[Interactive reference](../../../services/jaryan-web/public/reference/index.html) · [Connections](../../explore.html?lang=en#connections) · [Filter tools](../../explore.html?lang=en#tools)

## Declared scopes

A dash means the public entry does not assert that flag. Verify effective permissions for the current session.

| Scope | Purpose | Assistant | Staff only |
| --- | --- | --- | --- |
| `jaryan.jobs:read` | Search and read job postings | Yes | — |
| `jaryan.saved:read` | See your saved jobs | Yes | — |
| `jaryan.saved:write` | Save and remove jobs | Yes | — |
| `jaryan.alerts:read` | See your job alerts | Yes | — |
| `jaryan.alerts:write` | Create and change job alerts | Yes | — |
| `jaryan.tracker:read` | See your application tracker | Yes | — |
| `jaryan.tracker:write` | Update your application tracker | Yes | — |
| `jaryan.settings:read` | See your Jaryan settings | — | — |
| `jaryan.settings:write` | Change your Jaryan settings | — | — |
| `jaryan.sources:write` | Claim or opt out a job source | — | — |
| `jaryan.ops:read` | See the review queue | — | Yes |
| `jaryan.ops:write` | Decide on postings in the review queue | — | Yes |

## MCP tools

<p align="center"><img src="../figures/tools.svg" alt="Workflow, tools and verification" width="496"></p>

Each row names a tool and its declared class. Read the tool policy and approval steps before a change.

| Tool | Class | Activation indicated in the reference |
| --- | --- | --- |
| `jaryan.report_job` | `outward` | No |
| `jaryan.count_applications` | `read` | No |
| `jaryan.get_application` | `read` | No |
| `jaryan.get_application_history` | `read` | No |
| `jaryan.get_application_report` | `read` | No |
| `jaryan.get_board` | `read` | No |
| `jaryan.get_job` | `read` | No |
| `jaryan.get_next_steps` | `read` | No |
| `jaryan.list_alerts` | `read` | No |
| `jaryan.list_application_files` | `read` | No |
| `jaryan.list_linked_events` | `read` | No |
| `jaryan.list_reminders` | `read` | No |
| `jaryan.list_saved_jobs` | `read` | No |
| `jaryan.list_saved_searches` | `read` | No |
| `jaryan.list_tracked_applications` | `read` | No |
| `jaryan.open_page` | `read` | No |
| `jaryan.preview_alert` | `read` | No |
| `jaryan.search_jobs` | `read` | No |
| `jaryan.search_other_sites` | `read` | No |
| `jaryan.search_records` | `read` | No |
| `jaryan.archive_application` | `write` | No |
| `jaryan.compare_offer` | `write` | No |
| `jaryan.create_alert` | `write` | No |
| `jaryan.create_reminder` | `write` | No |
| `jaryan.delete_reminder` | `write` | No |
| `jaryan.dismiss_job` | `write` | No |
| `jaryan.forget_search` | `write` | No |
| `jaryan.hide_next_step` | `write` | No |
| `jaryan.keep_search` | `write` | No |
| `jaryan.link_interview` | `write` | No |
| `jaryan.restore_application` | `write` | No |
| `jaryan.restore_job` | `write` | No |
| `jaryan.save_job` | `write` | No |
| `jaryan.track_application` | `write` | No |
| `jaryan.unsave_job` | `write` | No |
| `jaryan.update_alert` | `write` | No |
| `jaryan.update_application` | `write` | No |
| `jaryan.update_board` | `write` | No |
| `jaryan.update_reminder` | `write` | No |

## Events

| Direction | Published contract names |
| --- | --- |
| Publishes | `jaryan.job.indexed`, `jaryan.job.updated`, `jaryan.job.closed`, `jaryan.alert.matched`, `jaryan.job.saved`, `jaryan.card.interview_changed`, `jaryan.card.follow_up_due` |
| Consumes | `core.dsr.requested`, `core.user.deleted`, `core.consent.revoked`, `core.entitlement.changed`, `core.application.created`, `core.application.status_changed`, `jooya.application.submitted`, `vaght.booking.created`, `vaght.booking.rescheduled`, `vaght.booking.cancelled`, `sohbat.practice.completed`, `vitrin.resume.exported` |
| Webhooks | — |

Match the event identifier to the receiving record before replaying a delivery. Confirm the connection separately for this installation.

## HTTP operations

| Method | Path | Operation |
| --- | --- | --- |
| `GET` | `/livez` | Live |
| `GET` | `/readyz` | Ready |
| `GET` | `/v1/alerts` | List Alerts |
| `POST` | `/v1/alerts` | Create Alert |
| `POST` | `/v1/alerts/preview` | Preview |
| `DELETE` | `/v1/alerts/{alert_id}` | Delete Alert |
| `GET` | `/v1/alerts/{alert_id}` | Get Alert |
| `PATCH` | `/v1/alerts/{alert_id}` | Update Alert |
| `GET` | `/v1/calendar-feeds/{token}` | Read Feed |
| `GET` | `/v1/jobs` | List Jobs |
| `POST` | `/v1/jobs/batch-get` | Batch Get |
| `POST` | `/v1/jobs/read-sentence` | Read Sentence |
| `POST` | `/v1/jobs/search` | Search Jobs |
| `GET` | `/v1/jobs/{job_id}` | Get Job |
| `POST` | `/v1/jobs/{job_id}/click` | Track Click |
| `GET` | `/v1/jobs/{job_id}/out` | Redirect Out |
| `POST` | `/v1/jobs/{job_id}/reports` | Report Job |
| `DELETE` | `/v1/me` | Erase |
| `GET` | `/v1/me` | Who Am I |
| `GET` | `/v1/me/advice` | Advice |
| `POST` | `/v1/me/advice/hidden` | Hide |
| `DELETE` | `/v1/me/calendar-feed` | End Feed |
| `GET` | `/v1/me/calendar-feed` | Feed State |
| `POST` | `/v1/me/calendar-feed` | New Feed |
| `GET` | `/v1/me/calendar.ics` | Calendar File |
| `GET` | `/v1/me/entitlements` | Entitlements |
| `GET` | `/v1/me/export.json` | Export |
| `GET` | `/v1/me/integrations` | List Integrations |
| `DELETE` | `/v1/me/integrations/{kind}` | Disable Integration |
| `PUT` | `/v1/me/integrations/{kind}` | Enable Integration |
| `GET` | `/v1/me/outside` | Outside Facts |
| `DELETE` | `/v1/me/pipeline` | Reset Pipeline |
| `GET` | `/v1/me/pipeline` | Get Pipeline |
| `PUT` | `/v1/me/pipeline` | Save Pipeline |
| `GET` | `/v1/me/reminders` | List Reminders |
| `POST` | `/v1/me/reminders` | Create Reminder |
| `DELETE` | `/v1/me/reminders/{reminder_id}` | Delete Reminder |
| `GET` | `/v1/me/reminders/{reminder_id}` | Get Reminder |
| `PATCH` | `/v1/me/reminders/{reminder_id}` | Update Reminder |
| `GET` | `/v1/me/saved` | List Saved |
| `POST` | `/v1/me/saved` | Save Job |
| `GET` | `/v1/me/saved/dismissed` | List Dismissed |
| `DELETE` | `/v1/me/saved/dismissed/{job_id}` | Undismiss Job |
| `PUT` | `/v1/me/saved/dismissed/{job_id}` | Dismiss Job |
| `DELETE` | `/v1/me/saved/{job_id}` | Unsave Job |
| `GET` | `/v1/me/searches` | List Searches |
| `POST` | `/v1/me/searches` | Keep Search |
| `DELETE` | `/v1/me/searches/{search_id}` | Forget Search |
| `GET` | `/v1/me/siblings` | Siblings |
| `GET` | `/v1/me/tracker` | List Items |
| `POST` | `/v1/me/tracker` | Create Item |
| `GET` | `/v1/me/tracker-report` | Report |
| `GET` | `/v1/me/tracker.csv` | Board Csv |
| `POST` | `/v1/me/tracker/import` | Import Csv |
| `GET` | `/v1/me/tracker/stats` | Stats |
| `DELETE` | `/v1/me/tracker/{item_id}` | Archive Item |
| `GET` | `/v1/me/tracker/{item_id}` | Get Item |
| `PATCH` | `/v1/me/tracker/{item_id}` | Update Item |
| `GET` | `/v1/me/tracker/{item_id}/files` | List Files |
| `POST` | `/v1/me/tracker/{item_id}/files` | Add File |
| `DELETE` | `/v1/me/tracker/{item_id}/files/{file_id}` | Delete File |
| `GET` | `/v1/me/tracker/{item_id}/files/{file_id}/link` | File Link |
| `GET` | `/v1/me/tracker/{item_id}/history` | History |
| `PUT` | `/v1/me/tracker/{item_id}/meeting` | Link Meeting |
| `POST` | `/v1/me/tracker/{item_id}/offer-handover` | Make Handover |
| `POST` | `/v1/me/tracker/{item_id}/restore` | Restore Item |
| `GET` | `/v1/offer-handovers/{handover_id}` | Read Handover |
| `GET` | `/v1/review/queue` | Get Queue |
| `GET` | `/v1/review/queue/{job_id}` | Get Item |
| `POST` | `/v1/review/queue/{job_id}/assign` | Assign |
| `POST` | `/v1/review/queue/{job_id}/decision` | Decide |
| `GET` | `/v1/review/stats` | Get Stats |
| `GET` | `/v1/settings` | Get Settings |
| `PATCH` | `/v1/settings` | Update Settings |
| `GET` | `/v1/sources/stats` | Source Stats |
| `GET` | `/v1/wider-jobs` | Wider Jobs |

[Introduction](index.md) · [Features](features.md) · [AI agents](agents.md) · **Interfaces** · [Deployment](deployment.md)
