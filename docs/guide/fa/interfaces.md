# جریان · رابط‌ها

[معرفی](index.md) · [امکانات](features.md) · [دستیار و عامل‌ها](agents.md) · **رابط‌ها** · [راه‌اندازی](deployment.md) · [English](../en/interfaces.md)

هنگام تنظیم رزومه در ویترین یا آماده‌سازی درخواست در جویا، آگهی انتخاب‌شده را به کار ببرید. پیش از تأیید مرحلهٔ بعد کارفرما و نشانی منبع را بررسی کنید.

<p align="center"><img src="../figures/connections.svg" alt="اتصال و تبادل رویداد" width="496"></p>

برای هر درخواست از نشانی سرویس همان محیط و توکن مختص مخاطب آن استفاده کنید. الگوی مسیر را با شناسهٔ پروندهٔ مجاز پر کنید. روش، پارامترها و پاسخ را در مرجع تعاملی بخوانید.

[مرجع تعاملی](../../../services/jaryan-web/public/reference/index.html) · [اتصال‌ها](../../explore.html?lang=fa#connections) · [فیلتر ابزارها](../../explore.html?lang=fa#tools)

## دامنه‌های دسترسی

خط تیره یعنی این ویژگی در شرح عمومی آن دامنه ثبت نشده است. مجوز مؤثر را در نشست جاری بررسی کنید.

| دامنه | کاربرد | دستیار | فقط کارکنان |
| --- | --- | --- | --- |
| `jaryan.jobs:read` | جست‌وجو و خواندن آگهی‌ها | بله | — |
| `jaryan.saved:read` | دیدن آگهی‌های ذخیره‌شده | بله | — |
| `jaryan.saved:write` | ذخیره و حذف آگهی | بله | — |
| `jaryan.alerts:read` | دیدن هشدارهای شغلی | بله | — |
| `jaryan.alerts:write` | ساخت و تغییر هشدار شغلی | بله | — |
| `jaryan.tracker:read` | دیدن درخواست‌هایی که پیگیری می‌کنید | بله | — |
| `jaryan.tracker:write` | تغییر درخواست‌هایی که پیگیری می‌کنید | بله | — |
| `jaryan.settings:read` | دیدن تنظیمات جریان | — | — |
| `jaryan.settings:write` | تغییر تنظیمات جریان | — | — |
| `jaryan.sources:write` | اثبات مالکیت سایت یا کانال و خارج کردن آن | — | — |
| `jaryan.ops:read` | دیدن آگهی‌هایی که باید بررسی شوند | — | بله |
| `jaryan.ops:write` | تصمیم دربارهٔ آگهی‌هایی که باید بررسی شوند | — | بله |

## ابزارهای MCP

<p align="center"><img src="../figures/tools.svg" alt="گردش کار و ابزارها" width="496"></p>

ردیف‌ها کلاس هر ابزار را نشان می‌دهند. برای هر تغییر ابتدا سیاست همان ابزار و مراحل تأیید را بخوانید.

| ابزار | نوع | نیاز به فعال‌سازی در مرجع |
| --- | --- | --- |
| `jaryan.report_job` | `outward` | خیر |
| `jaryan.count_applications` | `read` | خیر |
| `jaryan.get_application` | `read` | خیر |
| `jaryan.get_application_history` | `read` | خیر |
| `jaryan.get_application_report` | `read` | خیر |
| `jaryan.get_board` | `read` | خیر |
| `jaryan.get_job` | `read` | خیر |
| `jaryan.get_next_steps` | `read` | خیر |
| `jaryan.list_alerts` | `read` | خیر |
| `jaryan.list_application_files` | `read` | خیر |
| `jaryan.list_linked_events` | `read` | خیر |
| `jaryan.list_reminders` | `read` | خیر |
| `jaryan.list_saved_jobs` | `read` | خیر |
| `jaryan.list_saved_searches` | `read` | خیر |
| `jaryan.list_tracked_applications` | `read` | خیر |
| `jaryan.open_page` | `read` | خیر |
| `jaryan.preview_alert` | `read` | خیر |
| `jaryan.search_jobs` | `read` | خیر |
| `jaryan.search_other_sites` | `read` | خیر |
| `jaryan.search_records` | `read` | خیر |
| `jaryan.archive_application` | `write` | خیر |
| `jaryan.compare_offer` | `write` | خیر |
| `jaryan.create_alert` | `write` | خیر |
| `jaryan.create_reminder` | `write` | خیر |
| `jaryan.delete_reminder` | `write` | خیر |
| `jaryan.dismiss_job` | `write` | خیر |
| `jaryan.forget_search` | `write` | خیر |
| `jaryan.hide_next_step` | `write` | خیر |
| `jaryan.keep_search` | `write` | خیر |
| `jaryan.link_interview` | `write` | خیر |
| `jaryan.restore_application` | `write` | خیر |
| `jaryan.restore_job` | `write` | خیر |
| `jaryan.save_job` | `write` | خیر |
| `jaryan.track_application` | `write` | خیر |
| `jaryan.unsave_job` | `write` | خیر |
| `jaryan.update_alert` | `write` | خیر |
| `jaryan.update_application` | `write` | خیر |
| `jaryan.update_board` | `write` | خیر |
| `jaryan.update_reminder` | `write` | خیر |

## رویدادها

| مسیر | نام‌های ثبت‌شده |
| --- | --- |
| انتشار | `jaryan.job.indexed`, `jaryan.job.updated`, `jaryan.job.closed`, `jaryan.alert.matched`, `jaryan.job.saved`, `jaryan.card.interview_changed`, `jaryan.card.follow_up_due` |
| مصرف | `core.dsr.requested`, `core.user.deleted`, `core.consent.revoked`, `core.entitlement.changed`, `core.application.created`, `core.application.status_changed`, `jooya.application.submitted`, `vaght.booking.created`, `vaght.booking.rescheduled`, `vaght.booking.cancelled`, `sohbat.practice.completed`, `vitrin.resume.exported` |
| وب‌هوک | — |

پیش از تکرار تحویل، شناسهٔ رویداد و وضعیت مقصد را با هم ببینید. مشخصات یک رویداد به معنای وجود اتصال فعال در محیط شما نیست.

## عملیات HTTP

| روش | مسیر | عنوان در قرارداد |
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

[معرفی](index.md) · [امکانات](features.md) · [دستیار و عامل‌ها](agents.md) · **رابط‌ها** · [راه‌اندازی](deployment.md)
