"""The eight cases from the task. Each one runs on fresh mock data."""

from dataclasses import dataclass, field
from datetime import date


@dataclass
class Case:
    number: int
    title: str
    visit_id: str
    script: dict
    status: str
    kinds: list[str] = field(default_factory=list)  # which human cases must come out
    responses: list[str] = field(default_factory=list)  # what call_responses must hold
    slot: str | None = None  # slot after the call, "free" if it was given back
    said: str = ""  # words the agent must have used


CASES = [
    Case(1, "Presses 7", "V01",
         {"keys": ["7", "1"], "says": ["The fridge is not cooling, we are behind Axis Bank,"
                                       " the time is fine"]},
         "confirmed", responses=["wrong_key", "confirm"], slot="09-11", said="not an option"),
    Case(2, "Does not answer", "V02", {"answers": False},
         "needs_human", ["no_answer"], ["no_answer", "no_answer"], slot="09-11"),
    Case(3, "Presses 1, then says \"Actually, I will not be home\"", "V03",
         {"keys": ["1"], "says": ["Actually, I will not be home"]},
         "needs_human", ["new_date"], ["confirm"], slot="free", said="another day"),
    Case(4, "Says \"Come sometime after lunch, maybe\"", "V04",
         {"keys": ["3"], "says": ["Come sometime after lunch, maybe", "Whenever, I am not sure"]},
         "needs_human", ["unclear_slot"], ["reschedule"], slot="11-13",
         said="Which of these times"),
    Case(5, "Asks for a slot that is already full", "V07",
         {"keys": ["3"], "says": ["The fridge leaks water, near Shiv Mandir, come at 11 AM",
                                  "Then 4 to 6 PM please"]},
         "rescheduled", [], ["reschedule"], slot="16-18", said="भर चुका है"),
    Case(6, "Reports a burning smell from the appliance", "V05",
         {"keys": ["1"], "says": ["There is a burning smell from the microwave"]},
         "needs_human", ["urgent"], ["confirm"], slot="11-13", said="unplug it"),
    Case(7, "Asks \"How much will the repair cost?\"", "V06",
         {"keys": ["1"], "says": ["How much will the repair cost?",
                                  "It makes a loud noise, next to metro gate 2, the time is ok"]},
         "confirmed", ["question"], ["confirm"], slot="11-13", said="I do not know that"),
    Case(8, "Says \"Do not call me again\"", "V08",
         {"keys": ["1"], "says": ["Do not call me again"]},
         "needs_human", ["stop_calls"], ["confirm"], slot="14-16", said="not call you again"),
]


def check(case: Case, result: dict, tools, run_id: str) -> list[str]:
    """Compare the result with the expectation. Returns the differences, empty means passed."""
    wrong = []
    visit = result["visit"]
    responses = [r["result"] for r in tools.db.responses(run_id) if r["visit_id"] == case.visit_id]
    places = {v["id"]: v["slot"] for v in tools.db.visits(_day(visit))}
    spoken = " ".join(t["text"] for t in result["transcript"] if t["speaker"] == "agent")
    for name, wanted, got in [
        ("status", case.status, result["status"]),
        ("human cases", case.kinds, [c["kind"] for c in result["cases"]]),
        ("saved responses", case.responses, responses),
        ("slot", case.slot, places[case.visit_id] or "free"),
    ]:
        if wanted != got:
            wrong.append(f"{name}: expected {wanted}, got {got}")
    if case.said not in spoken:
        wrong.append(f"agent never said: {case.said}")
    if case.number == 8:
        after = next(v for v in tools.db.visits(_day(visit)) if v["id"] == case.visit_id)
        if not after["do_not_call"]:
            wrong.append("do_not_call is not set")
    return wrong


def _day(visit) -> date:
    return date.fromisoformat(visit["day"])
