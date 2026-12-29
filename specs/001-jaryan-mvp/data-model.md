# Data Model: Jaryan MVP

**Branch**: `feature/001-jaryan-mvp` | **Date**: 2026-10-04 | **Version**: 1.0.0

## Overview

This document defines the database schema for Jaryan's five services. Each service maintains its own PostgreSQL schema to ensure bounded contexts and independent deployment.

**Services and Schemas**:
- `jaryan_api`: REST API, search, alerts, tracker
- `jaryan_sources`: Sources, policies, raw postings
- `jaryan_normalizer`: Deduplication, quality scoring
- `jaryan_alerts`: Alerts, deliveries, percolation
- `jaryan_bot`: Bot sessions, interactions

---

## Shared Types (not tables)

### Enums (used across services)

```sql
-- Job status
CREATE TYPE jaryan_api.job_status AS ENUM ('active', 'closed', 'hidden');

-- Job source status
CREATE TYPE jaryan_sources.source_status AS ENUM (
  'pending_review', 'active', 'paused', 'opted_out'
);

-- Tracker item stage
CREATE TYPE jaryan_api.tracker_stage AS ENUM (
  'saved', 'applied', 'interview', 'offer', 'rejected', 'withdrawn'
);

-- Alert frequency
CREATE TYPE jaryan_api.alert_frequency AS ENUM ('instant', 'daily', 'weekly');

-- Alert channel
CREATE TYPE jaryan_api.alert_channel AS ENUM ('telegram', 'bale', 'email', 'push', 'in_app');

-- Processing status
CREATE TYPE jaryan_normalizer.processing_status AS ENUM (
  'pending', 'normalizing', 'completed', 'failed'
);
```

---

## jaryan_sources Schema

**Purpose**: Source definitions, policies, and raw postings.

### Table: sources

```sql
CREATE TABLE jaryan_sources.sources (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  slug VARCHAR(255) UNIQUE NOT NULL,
  name_fa TEXT NOT NULL,
  name_en TEXT NOT NULL,
  kind VARCHAR(50) NOT NULL CHECK (kind IN (
    'ats_greenhouse', 'ats_lever', 'ats_ashby', 'ats_workable',
    'remote_board', 'career_page_jsonld', 'career_page_manual',
    'telegram_mtproto', 'telegram_bot_admin', 'telegram_channel_code',
    'bale_mtproto', 'bale_bot_admin'
  )),
  status jaryan_sources.source_status NOT NULL DEFAULT 'pending_review',
  trust_score DECIMAL(3,2) NOT NULL DEFAULT 0.50 CHECK (trust_score BETWEEN 0.00 AND 1.00),
  poll_interval INTERVAL NOT NULL DEFAULT '1 hour',
  policy_id UUID NOT NULL REFERENCES jaryan_sources.source_policies(id),
  
  -- Ownership
  owner_claimed_at TIMESTAMPTZ,
  owner_email VARCHAR(255),
  owner_verification_code VARCHAR(64),
  owner_verification_expires_at TIMESTAMPTZ,
  
  -- Tracking
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_sources_status ON jaryan_sources.sources(status);
CREATE INDEX idx_sources_kind ON jaryan_sources.sources(kind);
```

### Table: source_policies

```sql
CREATE TABLE jaryan_sources.source_policies (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  version INTEGER NOT NULL DEFAULT 1,
  source_slug VARCHAR(255) NOT NULL REFERENCES jaryan_sources.sources(slug),
  
  -- Access method
  access_mode VARCHAR(20) NOT NULL CHECK (access_mode IN (
    'official_api', 'partnership_feed', 'robots_crawl', 
    'mtproto_public', 'bot_admin', 'code_in_description', 'dns_txt', 'wellknown_file'
  )),
  
  -- Terms of service
  tos_url VARCHAR(1000),
  tos_reviewed_at TIMESTAMPTZ CHECK (tos_reviewed_at IS NULL OR tos_reviewed_at < NOW()),
  
  -- Rate limiting
  rate_limit_requests_per_hour INTEGER NOT NULL DEFAULT 60,
  rate_limit_tokens INTEGER NOT NULL DEFAULT 100,
  rate_limit_tokens_per_request INTEGER NOT NULL DEFAULT 1,
  
  -- Field restrictions
  allowed_fields JSONB NOT NULL DEFAULT '["title", "company", "location", "salary", "description", "url", "published_at", "skills"]',
  display_full_text BOOLEAN NOT NULL DEFAULT FALSE,
  redistribution_allowed BOOLEAN NOT NULL DEFAULT FALSE,
  
  -- Retention
  retention_days INTEGER NOT NULL DEFAULT 90,
  
  -- Status
  is_active BOOLEAN NOT NULL DEFAULT TRUE,
  last_evaluated_at TIMESTAMPTZ,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  
  UNIQUE(source_slug, version)
);

CREATE INDEX idx_source_policies_source ON jaryan_sources.source_policies(source_slug);
```

### Table: raw_postings

```sql
CREATE TABLE jaryan_sources.raw_postings (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  source_id UUID NOT NULL REFERENCES jaryan_sources.sources(id),
  source_url VARCHAR(1000) NOT NULL,
  source_post_id VARCHAR(255),  -- ID from source system
  
  -- Raw content
  raw_payload JSONB NOT NULL,
  raw_text TEXT,
  content_hash VARCHAR(64) NOT NULL,  -- SHA-256 hex
  fetched_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  
  -- Status
  parsed_at TIMESTAMPTZ,
  normalized_at TIMESTAMPTZ,
  deduped_at TIMESTAMPTZ,
  processed_at TIMESTAMPTZ,
  
  -- Error handling
  parse_error TEXT,
  normalize_error TEXT,
  
  -- Soft delete
  deleted_at TIMESTAMPTZ,
  
  UNIQUE(source_id, source_post_id),
  UNIQUE(source_id, content_hash)
);

CREATE INDEX idx_raw_postings_source ON jaryan_sources.raw_postings(source_id);
CREATE INDEX idx_raw_postings_status ON jaryan_sources.raw_postings(parsed_at, normalized_at, deduped_at);
CREATE INDEX idx_raw_postings_content_hash ON jaryan_sources.raw_postings(content_hash);
```

---

## jaryan_normalizer Schema

**Purpose**: Canonical jobs, deduplication, quality scoring.

### Table: canonical_titles

```sql
CREATE TABLE jaryan_normalizer.canonical_titles (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  title_norm TEXT UNIQUE NOT NULL,  -- Normalized title (lowercase, no extra spaces)
  skills TEXT[],  -- Extracted skills from title
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_canonical_titles_norm ON jaryan_normalizer.canonical_titles(title_norm);
```

### Table: employers

```sql
CREATE TABLE jaryan_normalizer.employers (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  name_fa TEXT NOT NULL,
  name_en TEXT,
  website_domain VARCHAR(255),
  aliases TEXT[],
  channel_handles TEXT[],
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE UNIQUE INDEX idx_employers_name_fa ON jaryan_normalizer.employers(lower(name_fa));
CREATE INDEX idx_employers_domain ON jaryan_normalizer.employers(website_domain);
```

### Table: canonical_jobs

```sql
CREATE TABLE jaryan_normalizer.canonical_jobs (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  title_norm_id UUID REFERENCES jaryan_normalizer.canonical_titles(id),
  employer_id UUID REFERENCES jaryan_normalizer.employers(id),
  title_original TEXT NOT NULL,
  
  -- Location
  city_fa TEXT,
  city_en TEXT,
  state_fa TEXT,
  state_en TEXT,
  is_remote BOOLEAN NOT NULL DEFAULT FALSE,
  remote_regions TEXT[],  -- e.g., ['worldwide', 'emea', 'americas']
  timezone_offset_min INTEGER,  -- UTC offset range
  timezone_offset_max INTEGER,
  
  -- Compensation
  salary_min INTEGER,  -- Rial
  salary_max INTEGER,  -- Rial
  salary_currency VARCHAR(3),  -- 'IRR', 'USD', 'EUR'
  salary_period VARCHAR(10) CHECK (salary_period IN ('monthly', 'yearly', 'hourly', 'project')),
  
  -- Job details
  employment_type VARCHAR(20) CHECK (employment_type IN (
    'full_time', 'part_time', 'contract', 'internship', 'freelance'
  )),
  seniority VARCHAR(20) CHECK (seniority IN (
    'intern', 'entry', 'mid', 'senior', 'lead', 'principal'
  )),
  skills TEXT[],
  experience_years_min INTEGER,
  experience_years_max INTEGER,
  education_requirements TEXT,
  
  -- Timestamps
  published_at TIMESTAMPTZ NOT NULL,
  valid_through TIMESTAMPTZ,
  first_seen_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  last_seen_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  closed_at TIMESTAMPTZ,
  
  -- Status
  status jaryan_api.job_status NOT NULL DEFAULT 'active',
  
  -- Quality
  scam_score DECIMAL(3,2) NOT NULL DEFAULT 0.00,
  quality_tier SMALLINT NOT NULL CHECK (quality_tier BETWEEN 1 AND 3),
  flags TEXT[],
  
  -- Metadata
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_canonical_jobs_status ON jaryan_normalizer.canonical_jobs(status);
CREATE INDEX idx_canonical_jobs_remote ON jaryan_normalizer.canonical_jobs(is_remote);
CREATE INDEX idx_canonical_jobs_city ON jaryan_normalizer.canonical_jobs(city_fa);
CREATE INDEX idx_canonical_jobs_employer ON jaryan_normalizer.canonical_jobs(employer_id);
CREATE INDEX idx_canonical_jobs_skills ON jaryan_normalizer.canonical_jobs USING GIN(skills);
CREATE INDEX idx_canonical_jobs_published ON jaryan_normalizer.canonical_jobs(published_at DESC);
CREATE INDEX idx_canonical_jobs_scam ON jaryan_normalizer.canonical_jobs(scam_score) WHERE status = 'active';
```

### Table: job_sources

```sql
CREATE TABLE jaryan_normalizer.job_sources (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  canonical_job_id UUID NOT NULL REFERENCES jaryan_normalizer.canonical_jobs(id) ON DELETE CASCADE,
  source_url VARCHAR(1000) NOT NULL,
  source_name VARCHAR(255) NOT NULL,
  source_type VARCHAR(50) NOT NULL,
  raw_posting_id UUID REFERENCES jaryan_sources.raw_postings(id),
  
  -- Attribution
  is_canonical BOOLEAN NOT NULL DEFAULT FALSE,
  first_seen_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  last_seen_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  click_out_count INTEGER NOT NULL DEFAULT 0,
  
  -- Field provenance
  title_provenance VARCHAR(20) CHECK (title_provenance IN ('extracted', 'canonical', 'canonical_override')),
  
  UNIQUE(canonical_job_id, source_url)
);

CREATE INDEX idx_job_sources_canonical ON jaryan_normalizer.job_sources(canonical_job_id);
CREATE INDEX idx_job_sources_source ON jaryan_normalizer.job_sources(source_url);
CREATE INDEX idx_job_sources_canonical_first ON jaryan_normalizer.job_sources(canonical_job_id, first_seen_at);
```

### Table: dedup_clusters

```sql
CREATE TABLE jaryan_normalizer.dedup_clusters (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  job_hash VARCHAR(64) NOT NULL,  -- MinHash signature
  cluster_size INTEGER NOT NULL DEFAULT 1,
  canonical_job_id UUID REFERENCES jaryan_normalizer.canonical_jobs(id),
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  resolved_at TIMESTAMPTZ
);

CREATE INDEX idx_dedup_clusters_hash ON jaryan_normalizer.dedup_clusters(job_hash);
CREATE INDEX idx_dedup_clusters_canonical ON jaryan_normalizer.dedup_clusters(canonical_job_id);
```

### Table: outbox_events

```sql
CREATE TABLE jaryan_normalizer.outbox_events (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  topic VARCHAR(100) NOT NULL,
  payload JSONB NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  processed_at TIMESTAMPTZ,
  error TEXT
);

CREATE INDEX idx_outbox_events_topic ON jaryan_normalizer.outbox_events(topic, processed_at);
CREATE INDEX idx_outbox_events_created ON jaryan_normalizer.outbox_events(created_at);
```

---

## jaryan_api Schema

**Purpose**: User data, search index, tracker, alerts.

### Table: users

```sql
CREATE TABLE jaryan_api.users (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  core_user_id UUID NOT NULL UNIQUE,  -- Resana Core user ID
  locale VARCHAR(5) NOT NULL DEFAULT 'fa' CHECK (locale IN ('fa', 'en')),
  timezone VARCHAR(50) NOT NULL DEFAULT 'Asia/Tehran',
  currency VARCHAR(3) NOT NULL DEFAULT 'IRR' CHECK (currency IN ('IRR', 'Toman')),
  
  -- Theme settings
  theme jaryan_api.user_theme NOT NULL DEFAULT 'day',
  calendar_type VARCHAR(20) NOT NULL DEFAULT 'jalali' CHECK (calendar_type IN ('jalali', 'gregorian')),
  
  -- Preferences
  comms_enabled BOOLEAN NOT NULL DEFAULT TRUE,
  comms_quiet_hours_start TIME NOT NULL DEFAULT '23:00',
  comms_quiet_hours_end TIME NOT NULL DEFAULT '07:30',
  comms_timezone VARCHAR(50),
  
  -- Feature flags
  profile_match_enabled BOOLEAN NOT NULL DEFAULT FALSE,
  core_applications_sync BOOLEAN NOT NULL DEFAULT FALSE,
  
  -- Limits
  instant_alerts_quota INTEGER NOT NULL DEFAULT 1,
  tracker_cards_limit INTEGER NOT NULL DEFAULT 25,
  active_reminders_limit INTEGER NOT NULL DEFAULT 5,
  
  -- Privacy
  search_history_enabled BOOLEAN NOT NULL DEFAULT TRUE,
  view_history_enabled BOOLEAN NOT NULL DEFAULT TRUE,
  
  -- Status
  is_active BOOLEAN NOT NULL DEFAULT TRUE,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- UserSettings for per-user settings
CREATE TYPE jaryan_api.user_theme AS ENUM ('day', 'night', 'dark-blue');

CREATE INDEX idx_users_core_id ON jaryan_api.users(core_user_id);
```

### Table: saved_jobs

```sql
CREATE TABLE jaryan_api.saved_jobs (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID NOT NULL REFERENCES jaryan_api.users(id) ON DELETE CASCADE,
  job_id UUID NOT NULL REFERENCES jaryan_normalizer.canonical_jobs(id),
  saved_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  source_url VARCHAR(1000),
  
  UNIQUE(user_id, job_id)
);

CREATE INDEX idx_saved_jobs_user ON jaryan_api.saved_jobs(user_id);
CREATE INDEX idx_saved_jobs_job ON jaryan_api.saved_jobs(job_id);
CREATE INDEX idx_saved_jobs_saved ON jaryan_api.saved_jobs(saved_at DESC);
```

### Table: hidden_jobs

```sql
CREATE TABLE jaryan_api.hidden_jobs (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID NOT NULL REFERENCES jaryan_api.users(id) ON DELETE CASCADE,
  job_id UUID NOT NULL REFERENCES jaryan_normalizer.canonical_jobs(id),
  reason VARCHAR(50) NOT NULL CHECK (reason IN ('user', 'employer')),
  hidden_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  
  UNIQUE(user_id, job_id)
);

CREATE INDEX idx_hidden_jobs_user ON jaryan_api.hidden_jobs(user_id);
```

### Table: hidden_employers

```sql
CREATE TABLE jaryan_api.hidden_employers (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID NOT NULL REFERENCES jaryan_api.users(id) ON DELETE CASCADE,
  employer_id UUID NOT NULL REFERENCES jaryan_normalizer.employers(id),
  hidden_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  
  UNIQUE(user_id, employer_id)
);

CREATE INDEX idx_hidden_employers_user ON jaryan_api.hidden_employers(user_id);
```

### Table: search_history

```sql
CREATE TABLE jaryan_api.search_history (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID REFERENCES jaryan_api.users(id) ON DELETE CASCADE,
  query TEXT NOT NULL,
  filters JSONB NOT NULL,
  results_count INTEGER NOT NULL DEFAULT 0,
  clicked_job_id UUID REFERENCES jaryan_normalizer.canonical_jobs(id),
  clicked_at TIMESTAMPTZ,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_search_history_user ON jaryan_api.search_history(user_id, created_at DESC);
```

### Table: view_history

```sql
CREATE TABLE jaryan_api.view_history (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID NOT NULL REFERENCES jaryan_api.users(id) ON DELETE CASCADE,
  job_id UUID NOT NULL REFERENCES jaryan_normalizer.canonical_jobs(id),
  viewed_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  source VARCHAR(20) CHECK (source IN ('search', 'alert', 'saved', 'extension', 'bot')),
  
  UNIQUE(user_id, job_id, viewed_at::DATE)  -- One view per user/job/day
);

CREATE INDEX idx_view_history_user ON jaryan_api.view_history(user_id, created_at DESC);
CREATE INDEX idx_view_history_job ON jaryan_api.view_history(job_id);
```

### Table: alerts

```sql
CREATE TABLE jaryan_api.alerts (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID NOT NULL REFERENCES jaryan_api.users(id) ON DELETE CASCADE,
  
  -- Query and filters
  name VARCHAR(255) NOT NULL,
  query TEXT,
  filters JSONB NOT NULL,
  
  -- Delivery
  frequency jaryan_api.alert_frequency NOT NULL DEFAULT 'instant',
  channels jaryan_api.alert_channel[] NOT NULL DEFAULT ARRAY['telegram'],
  active BOOLEAN NOT NULL DEFAULT TRUE,
  
  -- Scheduling
  timezone VARCHAR(50) NOT NULL DEFAULT 'Asia/Tehran',
  daily_hour TIME,  -- For daily alerts
  weekly_day VARCHAR(10),  -- For weekly alerts (sat, sun, mon, tue, wed, thu, fri)
  
  -- Limits
  hourly_cap INTEGER NOT NULL DEFAULT 10 CHECK (hourly_cap BETWEEN 1 AND 10),
  
  -- Negative filters (from "less like this" feedback)
  negative_titles TEXT[],
  negative_employers UUID[],
  
  -- Stats
  estimated_weekly_matches INTEGER,
  last_matched_at TIMESTAMPTZ,
  last_delivered_at TIMESTAMPTZ,
  matches_count INTEGER NOT NULL DEFAULT 0,
  clicks_count INTEGER NOT NULL DEFAULT 0,
  
  -- Status
  is_auto_paused BOOLEAN NOT NULL DEFAULT FALSE,
  auto_paused_at TIMESTAMPTZ,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_alerts_user ON jaryan_api.alerts(user_id, active);
CREATE INDEX idx_alerts_frequency ON jaryan_api.alerts(frequency, active);
```

### Table: alert_deliveries

```sql
CREATE TABLE jaryan_api.alert_deliveries (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  alert_id UUID NOT NULL REFERENCES jaryan_api.alerts(id) ON DELETE CASCADE,
  user_id UUID NOT NULL REFERENCES jaryan_api.users(id) ON DELETE CASCADE,
  job_id UUID NOT NULL REFERENCES jaryan_normalizer.canonical_jobs(id),
  channel jaryan_api.alert_channel NOT NULL,
  sent_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  delivered_at TIMESTAMPTZ,
  clicked_at TIMESTAMPTZ,
  feedback VARCHAR(20) CHECK (feedback IN ('relevant', 'not_relevant', 'similar')),
  
  UNIQUE(alert_id, user_id, job_id, channel)
);

CREATE INDEX idx_deliveries_alert ON jaryan_api.alert_deliveries(alert_id, sent_at DESC);
CREATE INDEX idx_deliveries_user ON jaryan_api.alert_deliveries(user_id, sent_at DESC);
CREATE INDEX idx_deliveries_job ON jaryan_api.alert_deliveries(job_id);
```

### Table: tracker_items

```sql
CREATE TABLE jaryan_api.tracker_items (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID NOT NULL REFERENCES jaryan_api.users(id) ON DELETE CASCADE,
  job_id UUID REFERENCES jaryan_normalizer.canonical_jobs(id),
  external_url VARCHAR(1000),
  
  -- Job info (denormalized for offline access)
  title VARCHAR(500) NOT NULL,
  company_name VARCHAR(255),
  
  -- Stage and dates
  stage jaryan_api.tracker_stage NOT NULL DEFAULT 'saved',
  applied_at DATE,
  interview_at TIMESTAMPTZ,
  next_action_at TIMESTAMPTZ,
  
  -- Notes
  notes TEXT CHECK (length(notes) <= 5000),
  tags TEXT[],
  
  -- Contact info
  contact_name VARCHAR(255),
  contact_email VARCHAR(255),
  contact_phone VARCHAR(50),
  
  -- Resume reference
  resume_version UUID,
  
  -- Origin
  origin VARCHAR(20) NOT NULL DEFAULT 'jaryan' CHECK (origin IN (
    'jaryan', 'extension', 'manual', 'core_application', 'jooya'
  )),
  
  -- Metadata
  archived_at TIMESTAMPTZ,
  version INTEGER NOT NULL DEFAULT 1,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  
  CHECK ((job_id IS NULL) != (external_url IS NULL))  -- XOR: one must be set
);

CREATE INDEX idx_tracker_items_user ON jaryan_api.tracker_items(user_id, archived_at, stage);
CREATE INDEX idx_tracker_items_job ON jaryan_api.tracker_items(job_id);
CREATE INDEX idx_tracker_items_applied ON jaryan_api.tracker_items(user_id, applied_at);
```

### Table: tracker_activities

```sql
CREATE TABLE jaryan_api.tracker_activities (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tracker_item_id UUID NOT NULL REFERENCES jaryan_api.tracker_items(id) ON DELETE CASCADE,
  user_id UUID NOT NULL REFERENCES jaryan_api.users(id),
  activity_type VARCHAR(50) NOT NULL,
  from_stage jaryan_api.tracker_stage,
  to_stage jaryan_api.tracker_stage,
  field_changed VARCHAR(100),
  old_value TEXT,
  new_value TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_tracker_activities_item ON jaryan_api.tracker_activities(tracker_item_id, created_at DESC);
```

### Table: reminders

```sql
CREATE TABLE jaryan_api.reminders (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID NOT NULL REFERENCES jaryan_api.users(id) ON DELETE CASCADE,
  tracker_item_id UUID REFERENCES jaryan_api.tracker_items(id) ON DELETE CASCADE,
  title VARCHAR(255) NOT NULL,
  message TEXT,
  scheduled_at TIMESTAMPTZ NOT NULL,
  timezone VARCHAR(50) NOT NULL DEFAULT 'Asia/Tehran',
  channel jaryan_api.alert_channel NOT NULL DEFAULT 'in_app',
  sent_at TIMESTAMPTZ,
  triggered_at TIMESTAMPTZ,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  
  CHECK ((tracker_item_id IS NOT NULL) OR (message IS NOT NULL))  -- Must have tracker or custom message
);

CREATE INDEX idx_reminders_user ON jaryan_api.reminders(user_id, scheduled_at);
CREATE INDEX idx_reminders_scheduled ON jaryan_api.reminders(scheduled_at WHERE sent_at IS NULL);
```

### Table: job_reports

```sql
CREATE TABLE jaryan_api.job_reports (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID REFERENCES jaryan_api.users(id),
  job_id UUID NOT NULL REFERENCES jaryan_normalizer.canonical_jobs(id),
  reason VARCHAR(50) NOT NULL CHECK (reason IN (
    'closed', 'scam', 'duplicate', 'wrong_info', 'discriminatory', 'wrong_merge'
  )),
  description TEXT CHECK (length(description) <= 500),
  is_anonymous BOOLEAN NOT NULL DEFAULT FALSE,
  proof_of_work VARCHAR(128),  -- For anonymous reports
  status VARCHAR(20) NOT NULL DEFAULT 'pending' CHECK (status IN (
    'pending', 'reviewed', 'approved', 'rejected'
  )),
  reviewed_by UUID REFERENCES jaryan_api.users(id),
  reviewed_at TIMESTAMPTZ,
  resolved_at TIMESTAMPTZ,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_job_reports_job ON jaryan_api.job_reports(job_id, status);
CREATE INDEX idx_job_reports_user ON jaryan_api.job_reports(user_id, created_at DESC);
```

### Table: click_outs

```sql
CREATE TABLE jaryan_api.click_outs (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID REFERENCES jaryan_api.users(id),
  job_id UUID NOT NULL REFERENCES jaryan_normalizer.canonical_jobs(id),
  source_url VARCHAR(1000) NOT NULL,
  click_type VARCHAR(20) NOT NULL CHECK (click_type IN ('apply', 'view', 'source_link')),
  clicked_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  ip_hash VARCHAR(64),  -- SHA-256 of IP (anonymized)
  session_id VARCHAR(64),
  
  -- Anti-fraud
  is_fraud BOOLEAN NOT NULL DEFAULT FALSE,
  fraud_reason VARCHAR(50)
);

CREATE INDEX idx_click_outs_job ON jaryan_api.click_outs(job_id, clicked_at DESC);
CREATE INDEX idx_click_outs_user ON jaryan_api.click_outs(user_id, clicked_at DESC);
CREATE INDEX idx_click_outs_ip ON jaryan_api.click_outs(ip_hash, clicked_at DESC);
```

---

## jaryan_alerts Schema

**Purpose**: Alert percolation queries and delivery tracking.

### Table: percolator_queries

```sql
CREATE TABLE jaryan_alerts.percolator_queries (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  alert_id UUID NOT NULL REFERENCES jaryan_api.alerts(id) ON DELETE CASCADE,
  
  -- Elasticsearch/OpenSearch percolator query
  es_query JSONB NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_percolator_queries_alert ON jaryan_alerts.percolator_queries(alert_id);
```

### Table: daily_digests

```sql
CREATE TABLE jaryan_alerts.daily_digests (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID NOT NULL REFERENCES jaryan_api.users(id) ON DELETE CASCADE,
  date DATE NOT NULL,
  jobs_count INTEGER NOT NULL DEFAULT 0,
  delivered_at TIMESTAMPTZ,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  
  UNIQUE(user_id, date)
);

CREATE INDEX idx_daily_digests_user ON jaryan_alerts.daily_digests(user_id, date DESC);
```

### Table: alert_feedback

```sql
CREATE TABLE jaryan_alerts.alert_feedback (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  alert_id UUID NOT NULL REFERENCES jaryan_api.alerts(id) ON DELETE CASCADE,
  user_id UUID NOT NULL REFERENCES jaryan_api.users(id),
  feedback_type VARCHAR(20) NOT NULL CHECK (feedback_type IN (
    'similar', 'not_relevant', 'excellent'
  )),
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_alert_feedback_alert ON jaryan_alerts.alert_feedback(alert_id, created_at DESC);
```

---

## jaryan_bot Schema

**Purpose**: Bot sessions and user preferences.

### Table: bot_sessions

```sql
CREATE TABLE jaryan_bot.bot_sessions (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID NOT NULL REFERENCES jaryan_api.users(id) ON DELETE CASCADE,
  platform VARCHAR(10) NOT NULL CHECK (platform IN ('telegram', 'bale')),
  chat_id VARCHAR(255) NOT NULL,
  chat_type VARCHAR(20) NOT NULL CHECK (chat_type IN ('private', 'group', 'channel')),
  
  -- State
  current_handler VARCHAR(50),
  current_state JSONB,
  last_message_at TIMESTAMPTZ,
  
  -- Connection status
  status VARCHAR(20) NOT NULL DEFAULT 'active' CHECK (status IN (
    'active', 'revoked', 'blocked', 'broken'
  )),
  broken_reason VARCHAR(100),
  broken_at TIMESTAMPTZ,
  
  -- Rate limiting
  messages_sent_today INTEGER NOT NULL DEFAULT 0,
  messages_sent_reset_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  
  -- Session
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  
  UNIQUE(user_id, platform)
);

CREATE INDEX idx_bot_sessions_user ON jaryan_bot.bot_sessions(user_id);
CREATE INDEX idx_bot_sessions_status ON jaryan_bot.bot_sessions(platform, status);
```

### Table: bot_interactions

```sql
CREATE TABLE jaryan_bot.bot_interactions (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  session_id UUID NOT NULL REFERENCES jaryan_bot.bot_sessions(id) ON DELETE CASCADE,
  message_id VARCHAR(255),
  command VARCHAR(50),
  text TEXT,
  callback_data JSONB,
  response_message_id VARCHAR(255),
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_bot_interactions_session ON jaryan_bot.bot_interactions(session_id, created_at DESC);
CREATE INDEX idx_bot_interactions_message ON jaryan_bot.bot_interactions(message_id);
```

---

## Indexes Summary

### Critical Performance Indexes

| Table | Column(s) | Purpose |
|-------|-----------|---------|
| canonical_jobs | status, is_remote, city_fa, published_at DESC | Search query performance |
| canonical_jobs | scam_score WHERE status = 'active' | Scam filtering |
| canonical_jobs | using GIN(skills) | Skill-based filtering |
| raw_postings | content_hash | Deduplication |
| job_sources | canonical_job_id, first_seen_at | Source attribution |
| saved_jobs | user_id, saved_at DESC | Saved jobs listing |
| tracker_items | user_id, stage, archived_at | Tracker board |
| reminders | user_id, scheduled_at WHERE sent_at IS NULL | Reminder delivery |
| alert_deliveries | alert_id, sent_at DESC | Alert history |

---

## Migrations

Each service maintains its own Alembic migration directory:

```
services/jaryan_api/alembic.ini
services/jaryan_api/migrations/versions/

services/jaryan_sources/alembic.ini
services/jaryan_sources/migrations/versions/

services/jaryan_normalizer/alembic.ini
services/jaryan_normalizer/migrations/versions/

services/jaryan_alerts/alembic.ini
services/jaryan_alerts/migrations/versions/

services/jaryan_bot/alembic.ini
services/jaryan_bot/migrations/versions/
```

---

**Version**: 1.0.0 | **Date**: 2026-10-04