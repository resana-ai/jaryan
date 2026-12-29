# Feature Specification: Jaryan MVP - Job Aggregation Platform

**Feature Branch**: `001-jaryan-mvp`

**Created**: 2026-10-02

**Status**: Draft

**Input**: User description: "MVP for Jaryan - Job aggregation microservice with source connectors, normalizer pipeline, search API, alerts system, Telegram/Bale bot, web interface, and browser extension. Focus on legal compliance, quality over quantity, and mobile-first performance."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Job Seeker Discovers Jobs Without Manual Channel Browsing (Priority: P1)

Narges is a mid-level UI/UX designer in Shiraz looking for remote or hybrid opportunities. Until today, she spent an hour every evening manually checking 7 Telegram channels and 3 job boards. She finds a Jaryan bot link in a Telegram group, clicks /start, signs in with Resana (OTP via SMS), and within 1 minute creates an alert: "UI/UX designer · Shiraz or remote · minimum 25 million Toman". The next morning at 9:40, she receives her first instant alert in Bale showing a job posted across a job board, a Telegram channel, and the company's career page - all as one card with 3 sources. She clicks "Save" and continues her day without missing opportunities.

**Why this priority**: This is the core value proposition - consolidating fragmented job sources into one searchable index with instant notifications. Without this, Jaryan has no product.

**Independent Test**: Can be fully tested by creating a test user account, setting up one alert, indexing test jobs from mock sources, and verifying alert delivery within 5 minutes. Delivers immediate value even if no other features exist.

**Acceptance Scenarios**:

1. **Given** Narges has no Jaryan account, **When** she clicks /start in the Telegram bot and completes "Sign in with Resana" OTP flow, **Then** her chat is linked to her Resana account within 60 seconds
2. **Given** Narges types "UI/UX designer Shiraz or remote, full-time" in the bot, **When** the bot extracts filters and shows them for confirmation, **Then** she confirms and the alert is created with estimated weekly matches shown
3. **Given** a new job matching Narges' alert is indexed, **When** the alert percolation runs, **Then** she receives an instant alert in Bale within 5 minutes showing job title, company, location, salary, and all 3 sources
4. **Given** Narges receives an alert, **When** she clicks "Save", **Then** the job is added to her saved jobs list and she can access it later from the web interface

---

### User Story 2 - Job Seeker Searches and Applies via Source Attribution (Priority: P1)

Reza is a fresh accounting graduate in Karaj accessing Jaryan only via mobile on slow internet. He opens jaryan.resana.ai on his phone, searches "accountant Karaj or Tehran, full-time" without signing in, and sees 14 results within 2 seconds on a page under 150 KB. Each job card shows the company name, salary range, how fresh it is ("40 minutes ago"), and a badge showing "3 sources". He clicks one job, sees it was found on a partner job board, a Telegram channel, and the company's career page. He clicks "Apply at source" which takes him to the company's career page. Later, he saves the job using the browser extension with one click, which prompts him to sign in, after which the job appears in his saved list.

**Why this priority**: Search and source attribution are mandatory for legal compliance (Principle II in constitution) and trust. Users must always know where jobs came from and apply at the source, not through Jaryan.

**Independent Test**: Index 20 test jobs from 3 different source types, perform 5 search queries with various filters, verify results appear within 300ms, each job shows correct source attribution, and "Apply at source" redirects correctly. Delivers standalone search functionality.

**Acceptance Scenarios**:

1. **Given** Reza searches without signing in, **When** he types "accountant Karaj" and applies city/employment filters, **Then** he sees relevant results sorted by recency with 20 jobs per page
2. **Given** Reza views a job card in search results, **When** he reads the card, **Then** he sees company name (or "Unknown Employer"), location, salary (or "Negotiable"), seniority, posting age, and source count badge
3. **Given** Reza clicks on a job to see details, **When** the job page loads, **Then** he sees the full structured job info, all sources listed with names and direct links, and a prominent "Apply at source" button
4. **Given** Reza clicks "Apply at source", **When** the redirect happens, **Then** he is taken to the canonical source URL (career page > partner board > remote board > channel > public channel priority order) and the click is tracked as an outbound click
5. **Given** Reza uses the browser extension on a job posting page, **When** he clicks the extension icon and confirms the captured data, **Then** the job is saved to his account (after signin prompt) and appears in his tracker

---

### User Story 3 - Job Seeker Tracks Applications Without Spreadsheets (Priority: P2)

Mahsa is a backend developer in Istanbul looking for remote jobs with rial-denominated salary. She has applied to 6 jobs in the past two weeks using various job boards and is tracking them in an Excel sheet. She discovers Jaryan's tracker feature, opens the web interface, and moves her saved jobs to the tracker board. She drags a card from "Saved" to "Applied", sets the application date, and Jaryan automatically suggests a 7-day follow-up reminder. When she gets an interview scheduled, she moves the card to "Interview" and sets the interview date - Jaryan sends her reminders 24 hours and 2 hours before the interview via her preferred channel (email).

**Why this priority**: The tracker differentiates Jaryan from pure aggregators by helping users manage the entire job hunt lifecycle. It's the second most valuable feature after alerts because it solves the "black hole" problem of not knowing application status.

**Independent Test**: Create 10 test jobs in various tracker stages, test drag-and-drop between stages, set reminders, advance time to trigger reminders, verify reminder delivery. Tracker works independently as a standalone Kanban board even if search/alerts are unavailable.

**Acceptance Scenarios**:

1. **Given** Mahsa has saved jobs, **When** she opens the tracker view, **Then** she sees a Kanban board with columns: Saved, Applied, Interview, Offer, Rejected, Withdrawn
2. **Given** Mahsa drags a job card from Saved to Applied, **When** she drops it, **Then** the system prompts for application date (defaults to today) and offers to set a follow-up reminder (default 7 days)
3. **Given** Mahsa sets a follow-up reminder, **When** the reminder time arrives, **Then** she receives a notification via her default channel with the job details and a "Mark as Followed Up" button
4. **Given** Mahsa moves a card to Interview and sets the interview date/time, **When** 24 hours before the interview arrives, **Then** she receives a reminder with job details, company name, and interview time
5. **Given** Mahsa's free plan tracker has 25 active cards, **When** she tries to add a 26th card, **Then** she sees an error suggesting she archive old cards or upgrade to Jaryan Plus

---

### User Story 4 - Source Owner Claims Channel and Opts Out (Priority: P2)

Ahmad manages a popular Telegram channel with 50k members posting 10 job listings daily. He discovers his channel is being indexed by Jaryan. He visits jaryan.resana.ai/for-channels, claims ownership by adding Jaryan bot as admin with minimal permissions, and within 5 minutes sees his channel verified. He reviews the traffic stats showing 230 click-outs to his channel last week and decides to opt for partnership to get instant notifications via Bot API. Two months later, he changes his mind and clicks "Opt Out" - within 24 hours, all jobs from his channel are removed from Jaryan's index and Core's mirror, and the raw snapshots are deleted.

**Why this priority**: Legal compliance (Principle II) and transparency (Principle VI) require source owners to have full control. Opt-out within 24 hours is a non-negotiable requirement.

**Independent Test**: Simulate channel claim flow, verify ownership verification methods (bot admin, code in description), test opt-in partnership mode (receive posts via Bot API), test opt-out execution (jobs removed within 24h, snapshots deleted). Can be tested independently with mock source data.

**Acceptance Scenarios**:

1. **Given** Ahmad visits the "For Channels" page, **When** he enters his channel handle and selects claim method "Add bot as admin", **Then** he receives instructions to add @JaryanBot to his channel with minimal permissions
2. **Given** Ahmad has added the bot, **When** he clicks "Verify Ownership", **Then** the system confirms the bot is an admin and marks the claim as verified within 5 minutes
3. **Given** Ahmad's channel is verified, **When** he selects "Partnership" mode, **Then** new posts from his channel are received instantly via Bot API and indexed with priority over MTProto public channel reading
4. **Given** Ahmad clicks "Opt Out" and confirms, **When** the opt-out request is processed, **Then** within 24 hours all jobs from his channel show status "closed" with reason "source_opt_out", disappear from search results, trigger core.job.closed events for Core's mirror, and raw snapshots older than 90 days or specific to opt-out are deleted
5. **Given** Ahmad has opted out, **When** he later clicks "Opt In" to rejoin, **Then** his source goes back to "pending_review" status and an operator must re-approve the SourcePolicy before indexing resumes

---

### User Story 5 - Operator Reviews Borderline Scam Listings (Priority: P3)

An operator at Resana opens the Jaryan operator dashboard at 9 AM and sees 12 jobs in the review queue flagged as "borderline scam" (scam_score between 0.4-0.7). The first job advertises "high income from home, just pay registration fee" with a scam_score of 0.65. The operator clicks "Mark as Scam", adds a reason "Requests payment for registration", and the job is immediately hidden from search, tagged with scam flag, and the source trust score is reduced. Three jobs later, the operator encounters a legitimate remote customer service job that was false-flagged due to mentioning "work from home" - they click "Approve" with reason "Legitimate remote work", and the job is unhidden and shown normally.

**Why this priority**: Quality over quantity (Principle IV) requires human review of borderline cases to maintain low false positive rates while catching scams that automated detection misses. This is lower priority than core user flows but essential for maintaining platform trust.

**Independent Test**: Seed review queue with 20 test jobs (10 scams, 10 legitimate), simulate operator reviewing and taking actions (approve/hide/mark scam), verify jobs are updated in search index, source trust scores adjust, and audit logs are written to core.audit.ingest. Can be tested independently with operator credentials.

**Acceptance Scenarios**:

1. **Given** an operator opens /ops/review-queue, **When** the page loads, **Then** they see a list of jobs sorted by priority (user report count * source trust score) with scam score, suspected signals, and source name
2. **Given** an operator selects a job flagged as borderline, **When** they read the full posting text and suspected signals ("requests payment", "multi-level marketing keywords"), **Then** they can choose: Approve, Hide, Mark as Scam, Merge, Split, Edit Field, Dismiss
3. **Given** an operator clicks "Mark as Scam", **When** they add a mandatory reason, **Then** the job status becomes "hidden", the scam_score is set to 1.0 with provenance "operator", a jaryan.job.closed event is published with reason "scam", and the action is logged to core.audit.ingest
4. **Given** an operator clicks "Approve" on a false positive, **When** they add a reason, **Then** the job's scam_score is overridden to 0 with provenance "operator", any warning labels are removed, the job appears normally in search, and the approval is audited
5. **Given** the review queue SLA for borderline scams is 24 hours, **When** a job has been in the queue for 23 hours without action, **Then** an alert is sent to the on-call operator

---

### Edge Cases

- **What happens when a job is posted in Persian with Finglish terms?** Normalizer handles mixed-script text; query normalizes "barnamenevis" → "برنامه‌نویس" via skills taxonomy
- **What happens when the same job appears with different salaries in different sources?** Deduplication keeps the job with the most trusted source as canonical; other sources are listed but canonical salary is used
- **What happens when a user creates an alert for a city that doesn't exist in the gazetteer?** Alert creation returns "invalid-filter" error with suggestion for nearest matching city names
- **What happens when a Telegram channel owner deletes a post after Jaryan indexed it?** Link-check runs every 72 hours for channels, detects deletion, publishes jaryan.job.closed with reason "source_removed"
- **What happens when AI services are unavailable?** Normalizer falls back to rule-based extraction for structured sources (ATS feeds, career pages with JobPosting), queues unstructured channel posts for up to 72 hours, search uses BM25 only without rerank
- **What happens when a user blocks the Telegram bot?** Within 15 minutes, the channel link status becomes "broken", alerts switch to email/in-app delivery, and user receives one notification about the broken connection
- **What happens when a user's Jaryan Plus subscription ends?** No data is deleted; instant alerts beyond quota convert to daily, tracker cards beyond 25 become read-only (movable to archive/delete but not editable), plus-only filters show "upgrade required" lock

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: System MUST aggregate job postings from multiple source types: ATS public feeds (Greenhouse, Lever, Ashby, Workable), remote job boards with public APIs, company career pages with JobPosting structured data, public Telegram channels via MTProto, partner Telegram/Bale channels via bot admin access
- **FR-002**: System MUST pass every source through a SourcePolicy gate before data collection, checking: policy status is "approved", ToS reviewed within 12 months, source is not in opt-out list, robots.txt allows crawling (for web sources), rate limit token bucket has capacity, only allowed_fields per policy are stored
- **FR-003**: System MUST deduplicate job postings using three-stage process: exact match via URL canonical or content hash, MinHash with Jaccard ≥ 0.8, embedding similarity with cosine ≥ 0.93 and same employer, with pairwise classifier for ambiguous pairs (0.85-0.93 range)
- **FR-004**: System MUST score every job for scam probability using rules + ML classifier, hiding jobs with scam_score ≥ 0.7, showing jobs with 0.4-0.7 with warning labels and sending to operator review queue, showing jobs < 0.4 normally
- **FR-005**: System MUST display every job with attribution showing all sources where it was found, source names, direct links, and canonical source URL for "Apply at source" button following priority: career page > partner board > remote board > partner channel > public channel
- **FR-006**: System MUST support full-text Persian search with normalization of "ي/ك" to "ی/ک", unifying whitespace types, handling Finglish via skills taxonomy mapping, supporting filters for city, remote mode, seniority, employment type, minimum salary, skills, posting recency
- **FR-007**: System MUST deliver instant alerts within 5 minutes of job indexing via percolation against all active user alerts, respecting per-user deduplication (never send same job twice), hourly cap (default 10), quiet hours from user preferences, and channel status (active/broken)
- **FR-008**: System MUST allow users to create alerts from natural language in bot ("accountant Karaj or Tehran, full-time") by extracting structured filters via AI, showing extracted filters for confirmation, or falling back to step-by-step button prompts when AI is unavailable or daily quota (30 parses) is exceeded
- **FR-009**: System MUST provide a Kanban-style tracker with stages: Saved, Applied, Interview, Offer, Rejected, Withdrawn, allowing drag-and-drop between stages, automatically suggesting follow-up reminders (default 7 days) when moved to Applied, sending interview reminders 24h and 2h before scheduled time
- **FR-010**: System MUST enforce free plan limits: 1 instant alert, 3 daily/weekly alerts, 25 active tracker cards, 5 active reminders, and Jaryan Plus limits: unlimited instant alerts (with 10/hour delivery cap), unlimited tracker cards (fair use 2,000), unlimited reminders, without deleting any user data when downgrading
- **FR-011**: System MUST allow source owners to claim ownership via: adding Jaryan bot as channel admin, placing verification code in channel description, DNS TXT record, or .well-known file for domains, and to opt out with complete removal of all jobs within 24 hours
- **FR-012**: System MUST provide operator dashboard for review queue showing jobs flagged as borderline scam, duplicate ambiguities, user reports, policy reviews, and source claims, with actions: approve, hide, mark scam, merge, split, edit field, dismiss, each requiring reason and logging to core.audit.ingest
- **FR-013**: System MUST track click-outs to source URLs, implementing anti-fraud detection (max 30 clicks/minute per IP, 10-minute deduplication per session+job), counting only valid clicks for source stats and partner CPC billing
- **FR-014**: System MUST respect user privacy by: keeping searches/saved jobs/tracker/alerts private, encrypting chat_id at rest, anonymizing user_id in clicks after 30 days, never displaying personal contact info from job postings in public pages, supporting full data export (GET /v1/me/export.json) and deletion (DELETE /v1/me) within 72 hours
- **FR-015**: System MUST provide browser extension for Chrome/Edge/Firefox with minimal permissions (activeTab, storage, identity), supporting three capture modes based on domain policy: structured (with JobPosting), readable (allowed domains with content parsing), bookmark-only (LinkedIn and prohibited domains with just URL+title), with offline queue up to 50 items
- **FR-016**: System MUST implement idempotency for all state-changing operations using: processed_events table for Kafka consumers (7-day TTL), Idempotency-Key header for API POSTs, Outbox pattern for transactional event publishing, with graceful degradation when dependencies unavailable
- **FR-017**: System MUST publish CloudEvents for: jaryan.job.indexed (new job), jaryan.job.updated (field changes or repost), jaryan.job.closed (expired/removed/opted-out), jaryan.alert.matched (alert triggered), with data payload containing only IDs and enums, requiring consumers to fetch full data via batch-get API
- **FR-018**: System MUST run link-checks on active jobs every 24 hours for ATS/career/partner sources and every 72 hours for channels, detecting closed/removed jobs via HTTP status, missing JobPosting, "completed" edit text, publishing jaryan.job.closed events to trigger removal from search index and Core's mirror

### Key Entities

- **Job**: A canonical job posting representing one unique opportunity, aggregating multiple JobSource entries, containing normalized fields (title_norm_id, employer_id, locations, remote_mode, salary range, seniority, skills, employment_type), quality metrics (scam_score, quality_tier, flags), lifecycle dates (first_seen_at, valid_through, closed_at), and status (active/closed/hidden)
- **JobSource**: A single occurrence of a job in one source, linking to raw snapshot in S3, canonical source URL, attribution text, field provenance, is_canonical flag, first/last seen timestamps
- **Source**: A data source (channel, board, ATS, domain) with kind (ats_greenhouse, telegram_mtproto, career_page_jsonld, etc.), status (pending_review/active/paused/opted_out), trust_score, poll_interval, owner claim status
- **SourcePolicy**: Version-controlled compliance rules for a source including access_mode (official_api, partnership_feed, robots_crawl, mtproto_public, bot_admin), tos_url, tos_reviewed_at (must be < 12 months old), rate_limit, allowed_fields, display_full_text flag, redistribution_allowed flag, retention_days
- **Alert**: User's saved search with automatic notification, containing query (text + filters), frequency (instant/daily/weekly), channels (telegram/bale/email/push), active status, negative_filters from "less like this" feedback, last_matched_at, entitlement requirements
- **TrackerItem**: User's application tracking card with job_id or external_url, title, company_name, stage enum (saved/applied/interview/offer/rejected/withdrawn), applied_at, notes (5,000 char limit), tags, contact info, interview_at, next_action_at, origin (jaryan/extension/manual/core_application/jooya), version for optimistic locking
- **Employer**: Aggregated company entity with name_fa, name_en, aliases, website_domain, channel_handles, used for consistent company display and deduplication constraints
- **SavedJob**: Simple join between user_id and job_id with saved_at timestamp, used for "Save" button and bulk operations to tracker

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Job seekers can discover relevant opportunities without manually checking multiple sources - measured by 60% of active users setting at least one alert within their first week
- **SC-002**: Users receive fresh job alerts faster than manual channel browsing - measured by p95 instant alert delivery within 5 minutes of job being indexed
- **SC-003**: Job seekers can search and view results on slow mobile connections - measured by search results page loading in under 3 seconds and consuming under 150 KB on lite mode when tested on throttled 3G connection
- **SC-004**: Users trust that jobs are legitimate and properly attributed - measured by scam leak rate below 1 false negative per 1,000 displayed jobs in weekly manual sampling, and every job page showing at least one source with name and working link
- **SC-005**: Source owners can opt out quickly with full data removal - measured by 100% of opt-out requests completing job removal from index and Core mirror within 24 hours, verified by automated monitoring
- **SC-006**: Job seekers can track applications without external spreadsheets - measured by 20% of monthly active users maintaining at least one tracker card, and 90% of set reminders delivering within 5 minutes of scheduled time
- **SC-007**: The platform handles the Iranian job market's scale and connectivity constraints - measured by maintaining 40,000+ unique active jobs in index by month 6, supporting 1,000 concurrent users without degradation, and achieving 99.9% API availability
- **SC-008**: Users convert to paid subscriptions for advanced features - measured by 2.5% of monthly active users upgrading to Jaryan Plus by month 12
- **SC-009**: Search returns relevant results quickly - measured by p95 search latency under 300ms and user engagement of 15%+ click-through rate on instant alerts and 8%+ on digest alerts
- **SC-010**: Users can complete core flows without assistance - measured by 90% task completion rate for: creating first alert from bot, searching and viewing job details, saving job with extension, moving tracker card between stages

## Assumptions

- Target users are Iranian job seekers (students, early career, mid-level professionals, remote workers) primarily accessing via mobile devices on potentially slow or intermittent internet connections
- Resana Core's identity, comms, ai, documents, skills, billing, and consent modules are operational and accessible via Platform API
- Legal compliance requires explicit source attribution and opt-out capability; partnership agreements or ToS acceptance is prerequisite for indexing each source
- Free tier with meaningful limits (1 instant alert, 25 tracker cards) provides sufficient value to attract users while creating clear upgrade path to Jaryan Plus
- Telegram and Bale are primary messaging platforms in Iran; bot-based interaction is familiar and preferred over app downloads
- MTProto access to public Telegram channels is legally permissible for read-only aggregation with proper attribution and opt-out; requires non-Iran hosting for connector service while keeping user data on domestic infrastructure
- Persian language search requires special handling for "ي/ك" variants, Finglish transliteration, and mixed-script queries
- Quality curation (scam detection, deduplication) is more valuable than raw quantity; better to show 100 verified jobs than 1,000 mixed with scams
- Users expect job alerts to arrive quickly (within minutes, not hours) to compete for opportunities before positions fill
- Browser extension requires minimal permissions and works offline to respect user privacy and handle connectivity issues
- Integration with other Resana products (Vitrin, Jooya, Shafaf, Separ) is optional and additive - Jaryan delivers standalone value even if those products are inactive for a user
- Operator review of borderline cases (scam score 0.4-0.7) is feasible with 24-hour SLA given expected volumes
- Source owners need visibility into traffic attribution to evaluate partnership value; CPC payment model is feasible for partners post-MVP
- Data export and deletion must complete within 72 hours per GDPR-style user rights even though Iranian data protection law may not strictly require it
- Performance targets (p95 search < 300ms, alert delivery < 5min, page size < 150KB) are achievable with proper caching, CDN, and lean frontends
- Users will accept that Jaryan doesn't provide direct application - "Apply at source" model is clear and maintains legal compliance
