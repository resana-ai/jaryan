# Events

CloudEvents 1.0. The Kafka topic is the type without its last part: `jaryan.job.indexed` is on `jaryan.job`.
[`deploy/resana/product.yaml`](../../../deploy/resana/product.yaml)
declares them, and `tests/test_contracts.py` checks that the code publishes and consumes exactly those.

An event is written to the outbox in the same transaction as the change, and the worker publishes it at least once and in
order. Consumers recognise a repeat by `id`. Events carry ids and facts, never names, titles or text: whoever needs those
asks the API, which answers according to its own rules.

## Published

| Type | Subject | `data` |
|---|---|---|
| `jaryan.job.indexed` | `job/{id}` | `job_id`, `version`, `status`, `employer_id`, `remote_mode`, `quality_tier` (`flagged`, `standard`, `verified`), `redistribution` (`allowed`, `not_allowed`) |
| `jaryan.job.updated` | `job/{id}` | `job_id`, `version`, `changed_fields`, `reposted` |
| `jaryan.job.closed` | `job/{id}` | `job_id`, `version`, `reason` (`source_removed`, `expired`, `filled`, `source_opt_out`, `scam`) |
| `jaryan.alert.matched` | `alert/{id}` | `alert_id`, `user_id`, `job_id`, `mode` (`instant`, `digest`) |

## Consumed

By `services/jaryan-api/app/events/consumer.py`, once per event id: `core.dsr.requested` (exports or deletes, then answers
Core), `core.user.deleted` (erases), `core.consent.revoked`, `core.entitlement.changed`, `core.application.created`,
`core.application.status_changed`, `jooya.application.submitted`, `vaght.booking.created`, `vaght.booking.rescheduled`,
`vaght.booking.cancelled`, `sohbat.practice.completed`.

The JSON schemas are in [`contracts/events`](../../../contracts/events); those of the other products are copies of their
own files in `contracts/events/consumed`.

Applications, meetings and practice are kept only for people who switched that connection on under Account. Vaght's events
have no time: the website reads the meeting from Vaght with the person's own sign-in, and the person puts it on a card.
