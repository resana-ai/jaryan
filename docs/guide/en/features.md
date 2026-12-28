# Jaryan · Features

[Introduction](index.md) · **Features** · [AI agents](agents.md) · [Interfaces](interfaces.md) · [Deployment](deployment.md) · [فارسی](../fa/features.md)

Search for remote support roles. Compare the posting date, employer and original source before saving one opening. Set a reminder and check its position on the board when the employer replies.

<p align="center"><img src="../figures/features.svg" alt="First task, feature index and AI assistant" width="496"></p>

| Guide | Before you start |
| --- | --- |
| [Search jobs](features.md#topic-search-jobs) | No account is needed. |
| [Check a posting before you apply](features.md#topic-check-posting) | Open the posting. |
| [Save postings for later](features.md#topic-save-jobs) | Sign in with Resana. |
| [Set an alert](features.md#topic-create-alert) | Sign in. Your plan may limit instant alerts; daily and weekly ones have no limit. |
| [Follow your applications](features.md#topic-track-applications) | Sign in. |
| [Set a reminder](features.md#topic-set-reminder) | Open a card, or Reminders in the tracker. |
| [Search other sites and freelance projects](features.md#topic-other-sites) | Sign in with Resana. |
| [Bring your spreadsheet, or take the board with you](features.md#topic-bring-board) | A CSV file whose first row names the columns. |
| [See interviews in your own calendar](features.md#topic-calendar-feed) | Sign in and open Account. |
| [Bring interviews and practice to the board](features.md#topic-connect-products) | Sign in and open Account. |
| [Add a page from your browser](features.md#topic-browser-extension) | Install the Jaryan browser extension. |
| [Prove that a source is yours](features.md#topic-own-source) | Sign in and open the source. |
| [Take a source out](features.md#topic-leave-jaryan) | Only the verified owner can do this. |
| [Download or delete your data](features.md#topic-your-data) | Sign in. |

![Jaryan](../../images/workspace.png)

Jaryan links a posting to its source. Compare its status and date with the original before saving it or setting an alert. Source availability depends on the connector.

<a id="topic-search-jobs"></a>

## Search jobs

<p align="center"><img src="../figures/guide-search-jobs.svg" alt="Search jobs" width="496"></p>

No account is needed.

### Steps

1. Open Jobs, type a title, skill or company, then choose city, way of working, pay or date.

### Worked example

Sam searches for Python developer roles in Shiraz and limits the results to remote work posted this week. He finds only one opening.

Remove the date filter first. Compare the posting dates and sources of the extra results before deciding whether to widen the location.

### Check the result

Every posting names its source and its date. If nothing is found, remove a filter or set an alert.

> **Field note**
>
> If exact titles miss relevant roles, search for a required skill first, then narrow the results by city or work arrangement.

### Related API operations and tools

- [`GET /v1/jobs`](../../../services/jaryan-web/public/reference/index.html?lang=en&product=jaryan&section=api&item=get+%2Fv1%2Fjobs)
- [`POST /v1/jobs/search`](../../../services/jaryan-web/public/reference/index.html?lang=en&product=jaryan&section=api&item=post+%2Fv1%2Fjobs%2Fsearch)
- [`jaryan.search_jobs`](../../../services/jaryan-web/public/reference/index.html?lang=en&product=jaryan&section=tools&item=read+jaryan.search_jobs)

[Interactive chapter](../../explore.html?lang=en#guide/search-jobs) · [All features](features.md)

<a id="topic-check-posting"></a>

## Check a posting before you apply

<p align="center"><img src="../figures/guide-check-posting.svg" alt="Check a posting before you apply" width="496"></p>

Open the posting.

### Steps

1. Compare the sources, read any warnings and open the original to apply.
2. If details are wrong, select Report and check the reason, description and anonymity setting before sending.

### Worked example

The same job appears with two different locations. Nika checks the original source, selects a reporting reason and describes the conflicting cities without mentioning her own address.

Review the anonymity choice before sending. If another report is already pending, check the recorded choice before leaving. A second submission cannot replace it.

### Check the result

Jaryan staff review reports. The anonymous option marks the report. Jaryan keeps an account link to prevent duplicates. Remove identifying details from the description. A pending report cannot be overwritten.

> **Field note**
>
> If a second report is declined, check the anonymity choice on your existing report. Changing the checkbox won’t replace a pending submission.

### Related API operations and tools

- [`GET /v1/jobs/{job_id}`](../../../services/jaryan-web/public/reference/index.html?lang=en&product=jaryan&section=api&item=get+%2Fv1%2Fjobs%2F%7Bjob_id%7D)
- [`POST /v1/jobs/{job_id}/reports`](../../../services/jaryan-web/public/reference/index.html?lang=en&product=jaryan&section=api&item=post+%2Fv1%2Fjobs%2F%7Bjob_id%7D%2Freports)
- [`jaryan.get_job`](../../../services/jaryan-web/public/reference/index.html?lang=en&product=jaryan&section=tools&item=read+jaryan.get_job)
- [`jaryan.report_job`](../../../services/jaryan-web/public/reference/index.html?lang=en&product=jaryan&section=tools&item=outward+jaryan.report_job)

[Interactive chapter](../../explore.html?lang=en#guide/check-posting) · [All features](features.md)

<a id="topic-save-jobs"></a>

## Save postings for later

<p align="center"><img src="../figures/guide-save-jobs.svg" alt="Save postings for later" width="496"></p>

Sign in with Resana.

### Steps

1. Press Save in the results or on a posting.

### Worked example

Mina saves a design opening she wants to discuss with her mentor. By the next meeting, the posting has closed at its source.

Open Saved jobs and find the company and title. Keep the entry as a reference or remove it once the discussion is over. Check that a posting is open before applying.

### Check the result

Saved jobs keeps them, also after the source closes them.

> **Field note**
>
> If the saved posting no longer accepts applications, check its source and date before looking for a newer opening from that employer.

### Related API operations and tools

- [`POST /v1/me/saved`](../../../services/jaryan-web/public/reference/index.html?lang=en&product=jaryan&section=api&item=post+%2Fv1%2Fme%2Fsaved)
- [`GET /v1/me/saved`](../../../services/jaryan-web/public/reference/index.html?lang=en&product=jaryan&section=api&item=get+%2Fv1%2Fme%2Fsaved)
- [`DELETE /v1/me/saved/{job_id}`](../../../services/jaryan-web/public/reference/index.html?lang=en&product=jaryan&section=api&item=delete+%2Fv1%2Fme%2Fsaved%2F%7Bjob_id%7D)
- [`jaryan.save_job`](../../../services/jaryan-web/public/reference/index.html?lang=en&product=jaryan&section=tools&item=write+jaryan.save_job)
- [`jaryan.list_saved_jobs`](../../../services/jaryan-web/public/reference/index.html?lang=en&product=jaryan&section=tools&item=read+jaryan.list_saved_jobs)

[Interactive chapter](../../explore.html?lang=en#guide/save-jobs) · [All features](features.md)

<a id="topic-create-alert"></a>

## Set an alert

<p align="center"><img src="../figures/guide-create-alert.svg" alt="Set an alert" width="496"></p>

Sign in. Your plan may limit instant alerts; daily and weekly ones have no limit.

### Steps

1. From a search choose “Alert for this search”, look at the count, then choose how often and where.

### Worked example

Kian previews an alert for backend positions. The count includes unrelated Java roles, so he adds Python to his search and chooses daily delivery in Resana.

Preview the narrower search before saving. Check the alert list for Python, the daily schedule and the chosen destination.

### Check the result

Messages reach you in Resana or by email. If none arrive, check that they are switched on under Account.

> **Field note**
>
> If instant alerts are unavailable, choose a daily alert for the same search. Check the result count before saving.

### Related API operations and tools

- [`POST /v1/alerts/preview`](../../../services/jaryan-web/public/reference/index.html?lang=en&product=jaryan&section=api&item=post+%2Fv1%2Falerts%2Fpreview)
- [`POST /v1/alerts`](../../../services/jaryan-web/public/reference/index.html?lang=en&product=jaryan&section=api&item=post+%2Fv1%2Falerts)
- [`GET /v1/alerts`](../../../services/jaryan-web/public/reference/index.html?lang=en&product=jaryan&section=api&item=get+%2Fv1%2Falerts)
- [`jaryan.preview_alert`](../../../services/jaryan-web/public/reference/index.html?lang=en&product=jaryan&section=tools&item=read+jaryan.preview_alert)
- [`jaryan.list_alerts`](../../../services/jaryan-web/public/reference/index.html?lang=en&product=jaryan&section=tools&item=read+jaryan.list_alerts)

[Interactive chapter](../../explore.html?lang=en#guide/create-alert) · [All features](features.md)

<a id="topic-track-applications"></a>

## Follow your applications

<p align="center"><img src="../figures/guide-track-applications.svg" alt="Follow your applications" width="496"></p>

Sign in.

### Steps

1. Press “I have applied” on a posting or add a card yourself.
2. Drag cards, or use their menu.

### Worked example

After a design interview is arranged, Tara moves the Fieldstone card from Applied to Interview. Another tab already holds a newer note about the portfolio review.

If the card changed, read the latest note and move that version. Reopen it to check that Interview and the portfolio note both remain.

### Check the result

If somebody changed the card in another window, you see the new version and make your change again.

> **Field note**
>
> If a card won’t drag on your phone, use its menu to change the stage. Check the destination column before adding another card.

### Related API operations and tools

- [`GET /v1/me/tracker/{item_id}`](../../../services/jaryan-web/public/reference/index.html?lang=en&product=jaryan&section=api&item=get+%2Fv1%2Fme%2Ftracker%2F%7Bitem_id%7D)
- [`PATCH /v1/me/tracker/{item_id}`](../../../services/jaryan-web/public/reference/index.html?lang=en&product=jaryan&section=api&item=patch+%2Fv1%2Fme%2Ftracker%2F%7Bitem_id%7D)
- [`GET /v1/me/tracker/{item_id}/history`](../../../services/jaryan-web/public/reference/index.html?lang=en&product=jaryan&section=api&item=get+%2Fv1%2Fme%2Ftracker%2F%7Bitem_id%7D%2Fhistory)
- [`jaryan.get_application`](../../../services/jaryan-web/public/reference/index.html?lang=en&product=jaryan&section=tools&item=read+jaryan.get_application)
- [`jaryan.update_application`](../../../services/jaryan-web/public/reference/index.html?lang=en&product=jaryan&section=tools&item=write+jaryan.update_application)

[Interactive chapter](../../explore.html?lang=en#guide/track-applications) · [All features](features.md)

<a id="topic-set-reminder"></a>

## Set a reminder

<p align="center"><img src="../figures/guide-set-reminder.svg" alt="Set a reminder" width="496"></p>

Open a card, or Reminders in the tracker.

### Steps

1. Write the subject, choose a day, an hour of Tehran and where it should reach you.

### Worked example

Leila has a Thursday interview at 11 in the morning, Tehran time. She adds the interview time to its card and wants a separate Tuesday reminder to rehearse her presentation.

Keep the automatic interview reminders at 24 and two hours before the meeting. Add the rehearsal under its own subject so it is easy to distinguish.

### Check the result

Interviews with a time get reminders 24 and 2 hours before by themselves.

> **Field note**
>
> If an interview reminder is early or late, compare the time on the card in Tehran with the time zone on your device.

### Related API operations and tools

- [`PATCH /v1/me/tracker/{item_id}`](../../../services/jaryan-web/public/reference/index.html?lang=en&product=jaryan&section=api&item=patch+%2Fv1%2Fme%2Ftracker%2F%7Bitem_id%7D)
- [`POST /v1/me/reminders`](../../../services/jaryan-web/public/reference/index.html?lang=en&product=jaryan&section=api&item=post+%2Fv1%2Fme%2Freminders)
- [`GET /v1/me/reminders`](../../../services/jaryan-web/public/reference/index.html?lang=en&product=jaryan&section=api&item=get+%2Fv1%2Fme%2Freminders)
- [`jaryan.create_reminder`](../../../services/jaryan-web/public/reference/index.html?lang=en&product=jaryan&section=tools&item=write+jaryan.create_reminder)
- [`jaryan.list_reminders`](../../../services/jaryan-web/public/reference/index.html?lang=en&product=jaryan&section=tools&item=read+jaryan.list_reminders)

[Interactive chapter](../../explore.html?lang=en#guide/set-reminder) · [All features](features.md)

<a id="topic-other-sites"></a>

## Search other sites and freelance projects

<p align="center"><img src="../figures/guide-other-sites.svg" alt="Search other sites and freelance projects" width="496"></p>

Sign in with Resana.

### Steps

1. Under Jobs open Other sites or Freelance projects and set skill, level, pay or budget.

### Worked example

Arman finds a short illustration project under Freelance projects. He opens it on the source site to check the budget, then adds a card for the project to his board.

Look for the project title on the tracker. Use that card for notes because the external search results themselves are temporary.

### Check the result

Each result names its site and opens there. Jaryan stores none of them; you can add one to your board.

> **Field note**
>
> If a project is missing when you return to the board, reopen the original site and add a card with the project link.

### Related API operations and tools

- [`GET /v1/wider-jobs`](../../../services/jaryan-web/public/reference/index.html?lang=en&product=jaryan&section=api&item=get+%2Fv1%2Fwider-jobs)
- [`POST /v1/me/tracker`](../../../services/jaryan-web/public/reference/index.html?lang=en&product=jaryan&section=api&item=post+%2Fv1%2Fme%2Ftracker)
- [`GET /v1/me/tracker`](../../../services/jaryan-web/public/reference/index.html?lang=en&product=jaryan&section=api&item=get+%2Fv1%2Fme%2Ftracker)
- [`jaryan.search_other_sites`](../../../services/jaryan-web/public/reference/index.html?lang=en&product=jaryan&section=tools&item=read+jaryan.search_other_sites)
- [`jaryan.track_application`](../../../services/jaryan-web/public/reference/index.html?lang=en&product=jaryan&section=tools&item=write+jaryan.track_application)

[Interactive chapter](../../explore.html?lang=en#guide/other-sites) · [All features](features.md)

<a id="topic-bring-board"></a>

## Bring your spreadsheet, or take the board with you

<p align="center"><img src="../figures/guide-bring-board.svg" alt="Bring your spreadsheet, or take the board with you" width="496"></p>

A CSV file whose first row names the columns.

### Steps

1. Open Add card and choose the file.
2. To take the board out, use CSV in the list view.

### Worked example

Sam imports a CSV with five job applications. Four rows appear on the board and the import summary identifies a missing title on the last one.

Supply the title and import just the corrected row. Open the list and check for five distinct cards before exporting the board.

### Check the result

Rows that cannot be read are named with the reason; the others are added.

> **Field note**
>
> If a few rows fail, keep the header and retry only the corrected rows. Importing the entire file again can duplicate cards.

### Related API operations and tools

- [`POST /v1/me/tracker/import`](../../../services/jaryan-web/public/reference/index.html?lang=en&product=jaryan&section=api&item=post+%2Fv1%2Fme%2Ftracker%2Fimport)
- [`GET /v1/me/tracker`](../../../services/jaryan-web/public/reference/index.html?lang=en&product=jaryan&section=api&item=get+%2Fv1%2Fme%2Ftracker)
- [`GET /v1/me/tracker.csv`](../../../services/jaryan-web/public/reference/index.html?lang=en&product=jaryan&section=api&item=get+%2Fv1%2Fme%2Ftracker.csv)
- [`jaryan.list_tracked_applications`](../../../services/jaryan-web/public/reference/index.html?lang=en&product=jaryan&section=tools&item=read+jaryan.list_tracked_applications)

[Interactive chapter](../../explore.html?lang=en#guide/bring-board) · [All features](features.md)

<a id="topic-calendar-feed"></a>

## See interviews in your own calendar

<p align="center"><img src="../figures/guide-calendar-feed.svg" alt="See interviews in your own calendar" width="496"></p>

Sign in and open Account.

### Steps

1. Make a private address and add it to your calendar app as a subscribed calendar.

### Worked example

Nika once pasted her private calendar address into a shared document. She chooses to replace the address and reads the warning that the old subscription will stop.

After confirming, replace the subscription in her own calendar app. Verify a known interview appears after refresh and keep the new address private.

### Check the result

Anyone with the address sees your dates. If it got out, make a new one; the old one stops at once.

> **Field note**
>
> If interviews stopped updating after you replaced the private address, update your calendar subscription too. The old address stops working immediately.

### Related API operations and tools

- [`GET /v1/me/calendar-feed`](../../../services/jaryan-web/public/reference/index.html?lang=en&product=jaryan&section=api&item=get+%2Fv1%2Fme%2Fcalendar-feed)
- [`POST /v1/me/calendar-feed`](../../../services/jaryan-web/public/reference/index.html?lang=en&product=jaryan&section=api&item=post+%2Fv1%2Fme%2Fcalendar-feed)

[Interactive chapter](../../explore.html?lang=en#guide/calendar-feed) · [All features](features.md)

<a id="topic-connect-products"></a>

## Bring interviews and practice to the board

<p align="center"><img src="../figures/guide-connect-products.svg" alt="Bring interviews and practice to the board" width="496"></p>

Sign in and open Account.

### Steps

1. Switch on Vaght, Sohbat or Jooya.
2. In the tracker, put a meeting on its card with one press.

### Worked example

Kian has two engineering interviews this week. He connects Vaght and links the Wednesday meeting to the Northline card using the employer and time to identify it.

When that meeting moves to Thursday in Vaght, check the new time on the Northline card. The other employer’s card should still show its original appointment.

### Check the result

When a meeting moves in Vaght, the tracker shows the new time. Nothing comes before you switch it on.

> **Field note**
>
> If an interview is missing from a card, check the matching connection in Account and attach the meeting to the correct card.

### Related API operations and tools

- [`PUT /v1/me/integrations/{kind}`](../../../services/jaryan-web/public/reference/index.html?lang=en&product=jaryan&section=api&item=put+%2Fv1%2Fme%2Fintegrations%2F%7Bkind%7D)
- [`GET /v1/me/outside`](../../../services/jaryan-web/public/reference/index.html?lang=en&product=jaryan&section=api&item=get+%2Fv1%2Fme%2Foutside)
- [`PUT /v1/me/tracker/{item_id}/meeting`](../../../services/jaryan-web/public/reference/index.html?lang=en&product=jaryan&section=api&item=put+%2Fv1%2Fme%2Ftracker%2F%7Bitem_id%7D%2Fmeeting)
- [`jaryan.list_linked_events`](../../../services/jaryan-web/public/reference/index.html?lang=en&product=jaryan&section=tools&item=read+jaryan.list_linked_events)
- [`jaryan.link_interview`](../../../services/jaryan-web/public/reference/index.html?lang=en&product=jaryan&section=tools&item=write+jaryan.link_interview)

[Interactive chapter](../../explore.html?lang=en#guide/connect-products) · [All features](features.md)

<a id="topic-browser-extension"></a>

## Add a page from your browser

<p align="center"><img src="../figures/guide-browser-extension.svg" alt="Add a page from your browser" width="496"></p>

Install the Jaryan browser extension.

### Steps

1. On a posting anywhere on the web, press its button, check the title and continue in Jaryan.

### Worked example

On a publisher’s careers page, Tara opens the extension for an editor vacancy. The page title includes the whole site name, so she shortens the card title to Copy editor.

Check the employer and source address before choosing Add card. Find the corrected title on the board after saving.

### Check the result

Nothing is stored until you press Add card. Pages of the browser itself cannot be added.

> **Field note**
>
> If the extension picks up a list title, open the individual posting first. Check the employer and title before saving the card.

### Related API operations and tools

- [`POST /v1/me/tracker`](../../../services/jaryan-web/public/reference/index.html?lang=en&product=jaryan&section=api&item=post+%2Fv1%2Fme%2Ftracker)
- [`GET /v1/me/tracker`](../../../services/jaryan-web/public/reference/index.html?lang=en&product=jaryan&section=api&item=get+%2Fv1%2Fme%2Ftracker)
- [`jaryan.list_tracked_applications`](../../../services/jaryan-web/public/reference/index.html?lang=en&product=jaryan&section=tools&item=read+jaryan.list_tracked_applications)

[Interactive chapter](../../explore.html?lang=en#guide/browser-extension) · [All features](features.md)

<a id="topic-own-source"></a>

## Prove that a source is yours

<p align="center"><img src="../figures/guide-own-source.svg" alt="Prove that a source is yours" width="496"></p>

Sign in and open the source.

### Steps

1. Choose a code in the channel, a DNS record, a file on the site or an email to the domain.

### Worked example

An editor responsible for a publisher’s hiring site starts a claim and chooses verification through email at that domain.

Check the domain and expiry shown on the request. Use the code for that request and look for confirmed ownership in My sources before managing the listing.

### Check the result

Publish the code as shown and check. DNS can take some hours; the request says until when it is valid.

> **Field note**
>
> If a DNS check fails, compare the record name and value with the current request. An expired request needs a fresh code.

[Interactive chapter](../../explore.html?lang=en#guide/own-source) · [All features](features.md)

<a id="topic-leave-jaryan"></a>

## Take a source out

<p align="center"><img src="../figures/guide-leave-jaryan.svg" alt="Take a source out" width="496"></p>

Only the verified owner can do this.

### Steps

1. Open My sources, choose “Take it out of Jaryan” and confirm.

### Worked example

A publisher is retiring an old careers site while keeping a separate hiring channel. Its verified owner locates the old site in My sources.

Compare the exact site address with the channel before confirming removal. The selected site’s postings close and its saved texts cannot be recovered.

### Check the result

Its postings close at once and the stored texts are deleted. It cannot be undone.

> **Field note**
>
> If only one posting is wrong, report that posting. Removing the source closes every posting from it.

[Interactive chapter](../../explore.html?lang=en#guide/leave-jaryan) · [All features](features.md)

<a id="topic-your-data"></a>

## Download or delete your data

<p align="center"><img src="../figures/guide-your-data.svg" alt="Download or delete your data" width="496"></p>

Sign in.

### Steps

1. Open Account and choose “Download my data” or “Delete my data”.

### Worked example

After accepting an offer, Mina wants to keep her interview notes. She downloads her Jaryan data before deciding whether to delete anything.

Open the exported file and find a note from the design interview. If the aim was to keep a copy, leave the account data in place.

### Check the result

Deletion cannot be undone. Your Resana account stays.

> **Field note**
>
> If you need to keep a record of past applications, download and open the file before confirming deletion.

### Related API operations and tools

- [`GET /v1/me/export.json`](../../../services/jaryan-web/public/reference/index.html?lang=en&product=jaryan&section=api&item=get+%2Fv1%2Fme%2Fexport.json)
- [`DELETE /v1/me`](../../../services/jaryan-web/public/reference/index.html?lang=en&product=jaryan&section=api&item=delete+%2Fv1%2Fme)

[Interactive chapter](../../explore.html?lang=en#guide/your-data) · [All features](features.md)

[Introduction](index.md) · **Features** · [AI agents](agents.md) · [Interfaces](interfaces.md) · [Deployment](deployment.md)
