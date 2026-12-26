"""Agent 1: calls the customer, reads the key and saves every response."""

from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime

from .. import settings
from ..phrases import phrase
from ..state import CallState, Tools

CHOICES = {"1": "confirm", "2": "cancel", "3": "reschedule"}


def human_case(state, kind, reason, urgent=False, slot_is_open=True) -> dict:
    visit = state["visit"]
    return {"visit_id": visit["id"], "customer": visit["customer"], "kind": kind,
            "urgent": urgent, "slot_is_open": slot_is_open, "reason": reason}


def talk(state, runtime, phone, *lines) -> list[dict]:
    """Say the lines and return them for the transcript."""
    for line in lines:
        phone.say(line, state["visit"]["language"])
    return [{"speaker": "agent", "text": line} for line in lines]


def dial(state: CallState, runtime: Runtime[Tools]) -> dict:
    visit, attempt = state["visit"], state.get("attempt", 0) + 1
    if visit["do_not_call"]:
        return {"attempt": attempt, "ended": True, "status": "needs_human", "cases": [
            human_case(state, "do_not_call", "Customer asked for no calls, so nobody dialled.")]}
    if runtime.context.phone_for(visit).pick_up():
        return {"attempt": attempt}
    runtime.context.db.save_response(state["run_id"], visit["id"], attempt, None, "no_answer")
    update = {"attempt": attempt, "status": "no_answer",
              "transcript": [{"speaker": "system", "text": f"No answer, attempt {attempt}"}]}
    if attempt >= settings.MAX_CALL_ATTEMPTS:
        reason = f"No answer after {attempt} calls, so the visit is not confirmed."
        update |= {"ended": True, "status": "needs_human",
                   "cases": [human_case(state, "no_answer", reason)]}
    return update


def after_dial(state: CallState) -> str:
    if state.get("ended"):
        return END
    return "dial" if state.get("status") == "no_answer" else "menu"


def menu(state: CallState, runtime: Runtime[Tools]) -> dict:
    visit, phone = state["visit"], runtime.context.phone_for(state["visit"])
    language, wrong = visit["language"], state.get("wrong_keys", 0)
    line = phrase("wrong_key", language) if wrong else phrase("menu", language, visit)
    turns = talk(state, runtime, phone, line)
    key = phone.read_key()
    choice = CHOICES.get(key)
    turns.append({"speaker": "customer", "text": f"[pressed {key or 'nothing'}]"})
    runtime.context.db.save_response(
        state["run_id"], visit["id"], state["attempt"], key, choice or "wrong_key")

    update = {"choice": choice, "transcript": turns}
    if choice == "cancel":
        turns += talk(state, runtime, phone, phrase("cancelled", language))
        runtime.context.db.release(visit["id"])
        update |= {"ended": True, "status": "cancelled"}
    elif choice is None:
        update["wrong_keys"] = wrong + 1
        if wrong + 1 >= settings.MAX_WRONG_KEYS:
            turns += talk(state, runtime, phone, phrase("wrong_key_end", language))
            update |= {"ended": True, "status": "needs_human", "cases": [human_case(
                state, "wrong_key", f"Pressed a wrong key {wrong + 1} times.")]}
    return update


def after_menu(state: CallState) -> str:
    if state.get("ended") or state["choice"]:
        return END
    return "menu"


def build():
    graph = StateGraph(CallState, context_schema=Tools)
    graph.add_node("dial", dial)
    graph.add_node("menu", menu)
    graph.add_edge(START, "dial")
    graph.add_conditional_edges("dial", after_dial, ["dial", "menu", END])
    graph.add_conditional_edges("menu", after_menu, ["menu", END])
    return graph.compile(name="calling_agent")
