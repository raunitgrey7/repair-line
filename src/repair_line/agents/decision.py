"""Agent 3: turns the call results into tomorrow's schedule, with a reason for every choice.

This agent does not use the language model. Who gets which slot has to be repeatable and
explainable, so these are plain rules. The model only reads what people say (agent 2).
"""

from datetime import date

from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime
from langgraph.types import interrupt

from ..state import DayState, Tools


def judge_calls(state: DayState, runtime: Runtime[Tools]) -> dict:
    """One decision and one reason per booked visit, plus the list of cases for humans."""
    db, log, cases = runtime.context.db, runtime.context.log, []
    for call in sorted(state["calls"], key=lambda c: c["visit"]["id"]):
        visit, status = call["visit"], call["status"]
        cases += call["cases"]
        if status == "confirmed":
            reason = f"Customer confirmed {visit['slot']} by phone."
        elif status == "rescheduled":
            reason = f"Customer moved to {visit['slot']}, a technician was free then."
        elif status == "cancelled":
            reason = "Customer cancelled, the slot goes to the waiting list."
        else:
            reason = call["cases"][0]["reason"]
        db.save_visit(visit["id"], status, call.get("problem"), call.get("landmark"))
        db.set_reason(visit["id"], reason)
        if status != "needs_human":
            log.save_decision(state["run_id"], visit["id"], status, reason)
        for case in call["cases"]:
            log.save_decision(state["run_id"], visit["id"], "to_human", case["reason"],
                              kind=case["kind"], needs_human=True, urgent=case["urgent"])
    return {"human_cases": sorted(cases, key=lambda c: (not c["urgent"], c["visit_id"]))}


def fill_from_waiting_list(state: DayState, runtime: Runtime[Tools]) -> dict:
    """Longest waiting first. Each one gets the earliest free slot that they asked for."""
    db, day = runtime.context.db, date.fromisoformat(state["day"])
    for waiting in db.waiting():
        for place in db.free_places(day):
            if place["slot"] not in waiting["preferred_slots"]:
                continue
            reason = (f"From the waiting list since {waiting['waiting_since']:%d %b},"
                      f" asked for {' or '.join(waiting['preferred_slots'])}, this one was free.")
            if db.give_to_waiting(waiting, place, day, reason):
                runtime.context.log.save_decision(
                    state["run_id"], f"V-{waiting['id']}", "offered", reason)
                break
    return {}


def after_fill(state: DayState) -> str:
    waiting_for_human = any(c["slot_is_open"] for c in state["human_cases"])
    return "human_review" if waiting_for_human and not state.get("reviewed") else "publish"


def human_review(state: DayState) -> dict:
    """The graph stops here and is saved in PostgreSQL until a person has decided."""
    decisions = interrupt([c for c in state["human_cases"] if c["slot_is_open"]])
    return {"human_decisions": decisions, "reviewed": True}


def apply_review(state: DayState, runtime: Runtime[Tools]) -> dict:
    db, log = runtime.context.db, runtime.context.log
    for case in state["human_cases"]:
        visit_id = case["visit_id"]
        if not case["slot_is_open"]:
            continue
        # Without a clear "keep" nobody is sent to an unconfirmed home.
        if state["human_decisions"].get(visit_id) == "keep":
            status, reason = "confirmed", f"A person decided to keep it ({case['kind']})."
            db.set_reason(visit_id, reason)
        else:
            status, reason = "cancelled", f"A person decided to release it ({case['kind']})."
            db.release(visit_id)
        db.save_visit(visit_id, status)
        log.save_decision(state["run_id"], visit_id, status, reason)
    return {}


def publish(state: DayState, runtime: Runtime[Tools]) -> dict:
    """Read the final schedule back from PostgreSQL and note who is still waiting."""
    db = runtime.context.db
    for waiting in db.waiting():
        runtime.context.log.save_decision(
            state["run_id"], waiting["id"], "still_waiting",
            f"No free slot fits the wish for {' or '.join(waiting['preferred_slots'])}.")
    return {"schedule": db.schedule(date.fromisoformat(state["day"]))}


def build():
    graph = StateGraph(DayState, context_schema=Tools)
    for node in (judge_calls, fill_from_waiting_list, human_review, apply_review, publish):
        graph.add_node(node.__name__, node)
    graph.add_edge(START, "judge_calls")
    graph.add_edge("judge_calls", "fill_from_waiting_list")
    graph.add_conditional_edges("fill_from_waiting_list", after_fill, ["human_review", "publish"])
    graph.add_edge("human_review", "apply_review")
    graph.add_edge("apply_review", "fill_from_waiting_list")  # released slots are filled again
    graph.add_edge("publish", END)
    return graph.compile(name="decision_agent")
