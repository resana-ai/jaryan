# What an agent can do in Jaryan

Written by `scripts/write-contracts.py` from `services/jaryan-api/app/mcp/actions.py`. Do not edit it here.

A tool calls the same route as the page, with the person's own token. `read` changes nothing, `write` stays in
the person's account and can be undone, `outward` reaches somebody else and asks the person first. What deletes
for good or changes settings has no tool: `open_page` gives the person the page where they press the button.

| Action | Tool | Class |
| --- | --- | --- |
| `DELETE /v1/me/tracker/{item_id}` | `archive_application` | write |
| `POST /v1/me/tracker/{item_id}/offer-handover` | `compare_offer` | write |
| `GET /v1/me/tracker/stats` | `count_applications` | read |
| `POST /v1/alerts` | `create_alert` | write |
| `POST /v1/me/reminders` | `create_reminder` | write |
| `DELETE /v1/me/reminders/{reminder_id}` | `delete_reminder` | write |
| `PUT /v1/me/saved/dismissed/{job_id}` | `dismiss_job` | write |
| `DELETE /v1/me/searches/{search_id}` | `forget_search` | write |
| `GET /v1/me/tracker/{item_id}` | `get_application` | read |
| `GET /v1/me/tracker/{item_id}/history` | `get_application_history` | read |
| `GET /v1/me/tracker-report` | `get_application_report` | read |
| `GET /v1/me/pipeline` | `get_board` | read |
| `GET /v1/jobs/{job_id}` | `get_job` | read |
| `GET /v1/me/advice` | `get_next_steps` | read |
| `POST /v1/me/advice/hidden` | `hide_next_step` | write |
| `POST /v1/me/searches` | `keep_search` | write |
| `PUT /v1/me/tracker/{item_id}/meeting` | `link_interview` | write |
| `GET /v1/alerts` | `list_alerts` | read |
| `GET /v1/me/tracker/{item_id}/files` | `list_application_files` | read |
| `GET /v1/me/outside` | `list_linked_events` | read |
| `GET /v1/me/reminders` | `list_reminders` | read |
| `GET /v1/me/saved` | `list_saved_jobs` | read |
| `GET /v1/me/searches` | `list_saved_searches` | read |
| `GET /v1/me/tracker` | `list_tracked_applications` | read |
| `POST /v1/alerts/preview` | `preview_alert` | read |
| `POST /v1/jobs/{job_id}/reports` | `report_job` | outward |
| `POST /v1/me/tracker/{item_id}/restore` | `restore_application` | write |
| `DELETE /v1/me/saved/dismissed/{job_id}` | `restore_job` | write |
| `POST /v1/me/saved` | `save_job` | write |
| `GET /v1/jobs` | `search_jobs` | read |
| `POST /v1/jobs/search` | `search_jobs` | read |
| `GET /v1/wider-jobs` | `search_other_sites` | read |
| `GET /v1/me/tracker` | `search_records` | read |
| `POST /v1/me/tracker` | `track_application` | write |
| `DELETE /v1/me/saved/{job_id}` | `unsave_job` | write |
| `PATCH /v1/alerts/{alert_id}` | `update_alert` | write |
| `PATCH /v1/me/tracker/{item_id}` | `update_application` | write |
| `PUT /v1/me/pipeline` | `update_board` | write |
| `PATCH /v1/me/reminders/{reminder_id}` | `update_reminder` | write |
| no route | `open_page` | read |

## Without a tool of their own

| Action | Reason |
| --- | --- |
| `DELETE /v1/alerts/{alert_id}` | open_page: deletes for good. update_alert pauses it |
| `DELETE /v1/me/pipeline` | open_page: deletes what the person's own fields held |
| `DELETE /v1/me/tracker/{item_id}/files/{file_id}` | open_page: deletes for good |
| `POST /v1/me/tracker/{item_id}/files` | raw file bytes |
| `GET /v1/me/tracker/{item_id}/files/{file_id}/link` | raw file bytes: the person opens the file on the card |
| `POST /v1/me/tracker/import` | raw file bytes: the agent adds pasted rows with track_application |
| `GET /v1/me/tracker.csv` | raw file bytes: the button is on the list view of the tracker |
| `GET /v1/me/calendar.ics` | raw file bytes: the button is on the calendar view of the tracker |
| `GET /v1/me/calendar-feed` | open_page: the address of the calendar is a secret |
| `POST /v1/me/calendar-feed` | open_page: the address of the calendar is a secret |
| `DELETE /v1/me/calendar-feed` | open_page: the address of the calendar is a secret |
| `GET /v1/calendar-feeds/{token}` | read by calendar apps |
| `GET /v1/alerts/{alert_id}` | list_alerts has the same fields |
| `GET /v1/me/reminders/{reminder_id}` | list_reminders has the same fields |
| `GET /v1/me/saved/dismissed` | only ids, for the marks on a page |
| `POST /v1/jobs/read-sentence` | the agent reads the sentence itself and calls search_jobs |
| `POST /v1/jobs/batch-get` | for other services |
| `POST /v1/jobs/{job_id}/click` | counts a click: the person follows out_url |
| `GET /v1/jobs/{job_id}/out` | the address behind out_url |
| `GET /v1/me/siblings` | addresses for links on the pages |
| `GET /v1/offer-handovers/{handover_id}` | for Separ, with the person's own token |
| `GET /v1/me` | core.whoami |
| `GET /v1/me/entitlements` | open_page: settings and personal data are for the person alone, no agent gets this permission |
| `GET /v1/me/integrations` | open_page: settings and personal data are for the person alone, no agent gets this permission |
| `PUT /v1/me/integrations/{kind}` | open_page: settings and personal data are for the person alone, no agent gets this permission |
| `DELETE /v1/me/integrations/{kind}` | open_page: settings and personal data are for the person alone, no agent gets this permission |
| `GET /v1/me/export.json` | open_page: settings and personal data are for the person alone, no agent gets this permission |
| `DELETE /v1/me` | open_page: settings and personal data are for the person alone, no agent gets this permission |
| `GET /v1/settings` | open_page: settings and personal data are for the person alone, no agent gets this permission |
| `PATCH /v1/settings` | open_page: settings and personal data are for the person alone, no agent gets this permission |
| `GET /v1/review/queue` | for staff of Resana only: no agent gets this permission |
| `GET /v1/review/stats` | for staff of Resana only: no agent gets this permission |
| `GET /v1/review/queue/{job_id}` | for staff of Resana only: no agent gets this permission |
| `POST /v1/review/queue/{job_id}/assign` | for staff of Resana only: no agent gets this permission |
| `POST /v1/review/queue/{job_id}/decision` | for staff of Resana only: no agent gets this permission |
| `GET /v1/sources/stats` | for staff of Resana only: no agent gets this permission |
| `GET /v1/sources` | open_page: a public page |
| `GET /v1/sources/{slug}` | open_page: a public page |
| `GET /v1/sources/mine` | open_page: only the person can prove a source is theirs |
| `POST /v1/sources/{source_id}/claim` | open_page: only the person can prove a source is theirs |
| `GET /v1/sources/{source_id}/claim/status` | open_page: only the person can prove a source is theirs |
| `POST /v1/sources/{source_id}/claim/verify` | open_page: only the person can prove a source is theirs |
| `POST /v1/sources/{source_id}/opt-out` | open_page: takes every job of a source out of Jaryan |
| `GET /v1/sources/{source_id}/opt-out/status` | open_page: only the person can prove a source is theirs |
| `POST /v1/sources/read-posting` | the agent reads pasted text itself and calls track_application |
| `GET /v1/ops/sources` | for staff of Resana only: no agent gets this permission |
| `POST /v1/ops/sources` | for staff of Resana only: no agent gets this permission |
| `PATCH /v1/ops/sources/{source_id}` | for staff of Resana only: no agent gets this permission |
| `PUT /v1/ops/sources/{source_id}/policy` | for staff of Resana only: no agent gets this permission |
| `POST /v1/ops/sources/{source_id}/opt-out` | for staff of Resana only: no agent gets this permission |
