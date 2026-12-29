# Issue BE-004: Normalizer Background Kafka Consumer is a No-Op Sleep Stub

## Metadata
- **Issue ID**: BE-004
- **Severity**: High
- **Category**: Event Processing & Worker Implementation
- **Component**: `services/jaryan-normalizer/app/main.py`
- **Applicable Standards**:
  - `docs/rules/engineering-handbook.md §6.8` (Kafka consumer: aiokafka with consumer group)
  - `specs/001-jaryan-mvp/plan.md Track 5` (Missing Service Entrypoints & Lifespan workers)

---

## 1. Description & Code Evidence

In `services/jaryan-normalizer/app/main.py` (lines 38–48), the background event consumer responsible for processing raw crawl events is an empty sleep loop:

```python
# services/jaryan-normalizer/app/main.py:38-48
async def run_kafka_consumer():
    """Background consumer for jaryan.crawler.fetched events"""
    global is_running
    logger.info("Kafka consumer worker started for topic: jaryan.crawler.fetched")
    try:
        while is_running:
            # Poll / process events in worker loop
            await asyncio.sleep(1.0)
    except asyncio.CancelledError:
        logger.info("Kafka consumer worker stopped gracefully")
```

The service launches this task in its `lifespan` context, logging that the consumer started, but no `AIOKafkaConsumer` or `FastStream` subscriber is initialized.

---

## 2. Impact & Risk Analysis

1. **Ingestion Pipeline Severed**: When `jaryan-sources` ingests raw postings and publishes `jaryan.crawler.fetched` CloudEvents to Redpanda/Kafka, nobody consumes them.
2. **Silent System Stagnation**: Postings accumulate indefinitely in Kafka partitions. Search indices remain stale, alerts never trigger, and new job opportunities never reach applicants.

---

## 3. Expected Architecture per Handbook

The worker must instantiate an `aiokafka.AIOKafkaConsumer` subscribed to `jaryan.crawler.fetched`, deserialize the CloudEvent payload, pass the raw job through the normalizer/deduplicator pipeline, persist the canonical job to PostgreSQL, and write a `jaryan.job.indexed` event to the transactional outbox:

```python
consumer = AIOKafkaConsumer(
    "jaryan.crawler.fetched",
    bootstrap_servers=settings.KAFKA_BOOTSTRAP_SERVERS,
    group_id="jaryan-normalizer",
    enable_auto_commit=False
)
await consumer.start()
try:
    async for msg in consumer:
        event = parse_cloudevent(msg.value)
        await process_raw_job(event.data)
        await consumer.commit()
finally:
    await consumer.stop()
```

---

## 4. Remediation Steps

1. **Implement `AIOKafkaConsumer` Loop**: Replace the `asyncio.sleep(1.0)` stub with a real `AIOKafkaConsumer` with manual commit.
2. **Wire Idempotent Consumption**: Insert each event `id` into `processed_events` table with `ON CONFLICT DO NOTHING` per **Handbook §6.7**.
3. **Connect Pipeline**: Ensure incoming jobs pass through `extractor.extract_from_raw()` -> `deduplicator.deduplicate()` -> `outbox.publish_indexed_event()`.
