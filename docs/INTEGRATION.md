# How this plugs into an existing booking platform

The booking platform stays the owner of customers and visits. This service only borrows
tomorrow's visits, makes the calls and hands back decisions.

```mermaid
flowchart LR
    subgraph P[Booking platform]
        PA[Bookings API]
        PDB[(Bookings database)]
        OPS[Staff dashboard]
        PA --- PDB
        OPS --- PA
    end
    subgraph R[Repair line service]
        IN[Import job 5 PM]
        Q[[Call queue]]
        G[LangGraph: calling, detail, decision]
        HOOK[Webhook receiver]
        OUT[[Outbox]]
        PG[(PostgreSQL)]
        MG[(MongoDB)]
        IN --> Q --> G
        HOOK --> G
        G --- PG
        G --- MG
        G --> OUT
    end
    TEL[Telephony: Twilio or Exotel]
    IN -- "GET /visits?date=tomorrow" --> PA
    G -- "start call" --> TEL
    TEL -- "key pressed, speech, no answer (signed)" --> HOOK
    OUT -- "PATCH /visits/id" --> PA
    OUT -- "POST /tasks (human cases)" --> OPS
    OPS -- "webhook review.decided" --> HOOK
```

## APIs and webhooks

| Direction | Call | Content |
| --- | --- | --- |
| we ask | `GET /visits?date=…&status=booked` | visit, customer, phone, language, slot |
| we send | `PATCH /visits/{id}` with `Idempotency-Key: run_id:visit_id:step` | status, slot, technician, reason |
| we send | `POST /tasks` | visit, kind, urgent yes or no, reason |
| we receive | `POST /hooks/telephony` | call id, event, key or speech text |
| we receive | `POST /hooks/review` | run id, visit id, keep or release. Resumes the paused graph |
| we receive | `POST /hooks/visits` | a visit was changed by staff while the calls are running |

Every webhook is checked for its signature and its event id. An id that is already in
`webhook_events` is answered with 200 and skipped, because providers send events twice.

## Database tables

Already in this repository: `customers`, `technicians`, `visits`, `waiting_list`,
`call_responses`, `schedule` (PostgreSQL) and `transcripts`, `extractions`, `decisions` (MongoDB).

New for the integration: `external_ids` (our id, their id), `webhook_events` (event id unique,
received at), `outbox` (message, status, attempts, next try).

## When something fails

| What fails | What happens |
| --- | --- |
| Booking platform is down | Changes wait in `outbox`, written in the same transaction as the schedule. Retries after 1, 5, 25 minutes, then an alert |
| The same slot is taken in both systems | The platform answers 409, we release our row, offer the next free slot or make a human case |
| Telephony is down or the line drops | Counted as no answer. One more attempt, then a human case. The slot stays reserved |
| Webhook arrives twice or late | Skipped by event id. Late events for a finished call are stored, not acted on |
| Language model is slow or returns broken JSON | One retry, then a human case. Nothing is guessed |
| Our service restarts in the middle | LangGraph checkpoints in PostgreSQL, the run continues from the last finished step |
| Nobody reviews the cases by 8 PM | Reminder to the shift lead. Unconfirmed homes get no technician until someone decides |

Phone numbers are masked in logs and in LangSmith, transcripts are deleted after 90 days, and a
customer with `do_not_call` is never dialled, also not in a later run.
