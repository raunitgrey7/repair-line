# Repair line

Three small agents that phone tomorrow's customers of an appliance repair service, confirm the
visit, collect the details in Hindi or English and build the technician schedule.
Phone calls are simulated as text. All names and numbers are invented.

```mermaid
flowchart TD
    A[Load 10 visits] -->|one branch per customer| B
    subgraph CALL[One phone call]
        B[1 Calling agent<br/>press 1, 2 or 3] -->|confirm or reschedule| C[2 Detail agent<br/>free speech to JSON]
        C -->|question| F[FAQ and price list]
        F -->|answer, or: I do not know| C
    end
    B -->|cancel, no answer, wrong key| D
    C --> D[3 Decision agent<br/>schedule and waiting list]
    D -->|open cases| H{{Human: keep or release}}
    H --> D
    D --> S[(Final schedule)]
```

The detailed graph, drawn from the code, is in [docs/FLOW.md](docs/FLOW.md).

## Setup

You need Docker, [uv](https://docs.astral.sh/uv/) and [Ollama](https://ollama.com). No paid key.

```bash
docker compose up -d --wait
ollama pull qwen3.5:9b && ollama pull bge-m3
cp .env.example .env          # add a LangSmith key here if you want traces
uv sync
uv run repair-line seed
```

## Try it

```bash
uv run repair-line run                      # all ten calls, stops where a person must decide
uv run repair-line review <run id>          # that person: keep or release each open visit
uv run repair-line schedule                 # SQL: tomorrow by technician
uv run repair-line humans                   # MongoDB: cases sent to a human
uv run repair-line cases                    # the eight test cases from the task
uv run repair-line call V01                 # play the customer yourself, --speak reads aloud on a Mac
uv run repair-line evaluate                 # how well the model reads and answers
uv run pytest                               # 21 tests, need the databases but no model
```

## Who does what

| Part | File | Uses the language model? |
| --- | --- | --- |
| Calling agent | `agents/calling.py` | No. Fixed sentences, key presses, retries |
| Detail agent | `agents/detail.py` | Yes. Turns each reply into the `CustomerReply` JSON |
| FAQ search (RAG) | `faq.py` | Yes. Answers only from `data/faq.md` and `data/prices.md` |
| Decision agent | `agents/decision.py` | No. Plain rules, so the same evening gives the same schedule |
| The graphs | `graph.py` | One graph per call, one graph for the evening |

The model reads what people say. It never books, cancels or promises anything: code does that,
and every sentence the customer hears is a fixed phrase or comes from the FAQ.

**Human handoff.** The evening graph stops with LangGraph's `interrupt()` and is saved in
PostgreSQL. `repair-line review` can continue it later, also after a restart.

**Danger.** Words such as "burning smell", "smoke" or "करंट" always count as urgent, even if the
model misses them. The model can add an urgent case, it can not remove one.

**RAG.** The passages are embedded with `bge-m3`, which handles Hindi and English in one space,
so a Hindi question finds an English passage. The three nearest passages go to the model, which
has to name the passage it used. No passage, or a made up one, means "I do not know" and a human.

## Why two databases

**PostgreSQL holds what must be true**: customers, technicians, visits, waiting list, key presses
and the schedule. These rows depend on each other and need constraints and transactions.

**MongoDB holds what was said and why**: transcripts, extracted JSON and decision logs. Each call
looks different, nothing else points to these documents, and new fields should not need a migration.

**No double booking.** `schedule` has `UNIQUE (technician_id, visit_date, slot)` and
`UNIQUE (visit_id)`. The code never checks first and writes later. It writes, and if PostgreSQL
refuses, it tries the next technician. A test lets seven visits grab the last free place at once:
exactly one gets it.

The two queries the task asks for: [`sql/schedule_by_technician.sql`](sql/schedule_by_technician.sql)
and `CallLog.cases_for_humans` in `store_mongo.py`:

```python
db.decisions.find({"needs_human": True}).sort([("urgent", -1), ("visit_id", 1)])
```

## Decisions

- **No answer:** called twice. Then a human decides, the slot stays reserved until then.
- **"Actually, I will not be home":** the confirmation is withdrawn and the slot goes to the
  waiting list. If the customer names another time in the same sentence, it is a reschedule.
- **Vague time:** one more question with the free slots. Still vague means a human, not a guess.
- **"Do not call me again":** the number is blocked for every later run. The visit itself is left
  to a human, because the customer did not say if the visit is off.
- **Waiting list:** longest waiting first, and only into slots the person asked for. The status is
  `offered`, because these customers have not confirmed yet.

## Results

| What | Result | Where |
| --- | --- | --- |
| The eight test cases | 8 of 8 passed | [docs/TEST_RESULTS.md](docs/TEST_RESULTS.md) |
| Replies read correctly, every field | 28 of 30 | `data/eval.jsonl` |
| Questions answered or refused correctly | 15 of 15 | `data/eval_faq.jsonl` |
| A whole evening with ten calls | about 30 seconds on a laptop | [docs/EXAMPLE_RUN.txt](docs/EXAMPLE_RUN.txt) |

The 30 replies and 15 questions were written for this check, in Hindi, Hinglish and English. None
of them is in a prompt. It is a small set, so read the numbers as a check, not as a promise for real callers.

The two replies that go wrong: "4 baje ke baad, 6 se pehle" gives no clock time, so the agent asks
again. "Hello? Hello? Awaaz nahi aa rahi" is read as details instead of unclear, and the agent
asks again as well. Neither leads to a wrong booking.

**A mistake found on the way.** At first test case 7 passed for the wrong reason: a package was
missing, the FAQ search failed every time, and the error was swallowed. Every question went to a
human, the one that should. Now a failing search is reported as `faq_failed`, and the 15 questions
include eight that must be answered.

## Fine-tuning samples

`data/finetune.jsonl` holds ten chat examples, reply in, JSON out. They are built through the same
Pydantic model that the agent uses, so each one is valid. No model was trained.

## LangSmith

Set `LANGSMITH_TRACING=true` and a key in `.env`. One trace holds a whole call: the key presses,
each reply with the JSON made from it, and the FAQ passages.

- [Successful trace](https://aws.smith.langchain.com/public/86a83ff7-ef01-4d71-aef4-473ddb0e0016/r): case 5, the customer asks for a full slot and takes another one
  ([picture](docs/trace_ok.png)).
- [Failed trace](https://aws.smith.langchain.com/public/11f463b1-080f-478a-b1cf-0bd2534e8806/r/01a2b82b-3ecc-709a-bff7-5ffea56ef123?start_time=2026-12-27T15%3A42%3A51.596492Z): case 1 with a model that is not installed. The model call fails, the retry
  fails too (both red), and the call ends with a human, not with a guess
  ([picture](docs/trace_failed.png)).

The free LangSmith plan deletes traces after 14 days, so both are also here as pictures. To repeat the
failed one: `CHAT_MODEL=not-installed uv run repair-line cases --only 1`. If your LangSmith account is
in the AWS region, set `LANGSMITH_ENDPOINT` as shown in `.env.example`.

## Not included

- Real phone calls. `phone.py` has the four methods a telephony provider would have to offer.
- Calling the waiting list customers. They get the status `offered` and need a second round.
- How it would connect to an existing platform is on one page: [docs/INTEGRATION.md](docs/INTEGRATION.md).
