"""Agent 2: collects problem, landmark and time, and turns free speech into JSON."""

from datetime import date

from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime

from .. import settings
from ..phrases import phrase, slot_name
from ..state import CallState, Tools
from .calling import human_case, talk


def last_words(state: CallState) -> str:
    return next(t["text"] for t in reversed(state["transcript"]) if t["speaker"] == "customer")


def ask(state: CallState, runtime: Runtime[Tools]) -> dict:
    """Ask only for what is still missing, then listen."""
    visit, phone = state["visit"], runtime.context.phone_for(state["visit"])
    language, turn = visit["language"], state.get("detail_turns", 0) + 1
    update: dict = {"detail_turns": turn}
    if turn == 1:
        line = phrase(f"ask_all_{state['choice']}", language, visit)
    elif not state.get("slot_settled") and state["choice"] == "reschedule":
        free = runtime.context.db.free_slots(date.fromisoformat(visit["day"]))
        names = ", ".join(slot_name(s, language) for s in free)
        line = phrase("ask_slot", language, free=names)
        update["slot_asks"] = state.get("slot_asks", 0) + 1
    elif not state.get("problem"):
        line = phrase("ask_problem", language, visit)
    else:
        line = phrase("ask_landmark", language)
    turns = talk(state, runtime, phone, line)
    said = phone.listen()
    turns.append({"speaker": "customer", "text": said or "(silence)"})
    return update | {"asked": line, "transcript": turns}


def understand(state: CallState, runtime: Runtime[Tools]) -> dict:
    """The model turns the reply into JSON. If it fails twice, a human takes the case."""
    visit, said = state["visit"], last_words(state)
    if said == "(silence)":
        return {"reply": {"intent": "unclear"}}
    try:
        reply = runtime.context.language.read_reply(said, visit, state["asked"])
    except Exception as error:
        return {"reply": {"intent": "failed", "error": type(error).__name__}}
    reply = reply.model_dump()
    runtime.context.log.save_extraction(state["run_id"], visit["id"], said, reply)
    update = {"reply": reply}
    for field in ("problem", "landmark"):
        if reply[field]:
            update[field] = reply[field]
    return update


def after_understand(state: CallState) -> str:
    """Danger first, then a wish to stop, then questions, then the details."""
    reply = state["reply"]
    if reply.get("safety_risk"):
        return "urgent"
    if reply["intent"] in ("stop_calls", "not_home", "cancel"):
        # "I will not be home at 9, come at 4" names a new time: that is a reschedule.
        if reply["intent"] == "not_home" and reply.get("slot"):
            return "settle_slot"
        return "withdraw"
    if reply["intent"] == "failed":
        return "give_up"
    if reply["intent"] == "question" and reply.get("question"):
        return "answer_question"
    return "settle_slot"


def urgent(state: CallState, runtime: Runtime[Tools]) -> dict:
    phone, language = runtime.context.phone_for(state["visit"]), state["visit"]["language"]
    reason = f"Possible danger, call at once: \"{last_words(state)}\""
    return {
        "ended": True, "status": "needs_human",
        "transcript": talk(state, runtime, phone, phrase("urgent", language)),
        "cases": [human_case(state, "urgent", reason, urgent=True)],
    }


def withdraw(state: CallState, runtime: Runtime[Tools]) -> dict:
    """The customer takes the confirmation back, or wants no more calls."""
    visit, intent, db = state["visit"], state["reply"]["intent"], runtime.context.db
    phone, language = runtime.context.phone_for(visit), visit["language"]
    if intent == "cancel":
        db.release(visit["id"])
        return {"ended": True, "status": "cancelled",
                "transcript": talk(state, runtime, phone, phrase("cancelled", language))}
    if intent == "not_home":
        db.release(visit["id"])
        case = human_case(state, "new_date", "Not at home tomorrow, needs another day.",
                          slot_is_open=False)
    else:
        db.stop_calling(visit["customer_id"])
        case = human_case(state, "stop_calls",
                          "Wants no more calls. Decide without phoning if the visit stays.")
    return {"ended": True, "status": "needs_human", "cases": [case],
            "transcript": talk(state, runtime, phone, phrase(intent, language))}


def answer_question(state: CallState, runtime: Runtime[Tools]) -> dict:
    """Answer from the FAQ, or say "I do not know" and pass the question on."""
    visit, question = state["visit"], state["reply"]["question"]
    phone, language = runtime.context.phone_for(visit), visit["language"]
    try:
        answer = runtime.context.faq.ask(question, language)
        kind, reason = "question", f"Not in the FAQ: \"{question}\""
    except Exception as error:  # never hide this: it is a fault, not a missing answer
        answer, kind = None, "faq_failed"
        reason = f"FAQ search failed ({type(error).__name__}), open question: \"{question}\""
    if answer and answer.found:
        return {"transcript": talk(state, runtime, phone, answer.answer)}
    return {
        "transcript": talk(state, runtime, phone, phrase("unknown_answer", language)),
        "cases": [human_case(state, kind, reason, slot_is_open=False)],
    }


def settle_slot(state: CallState, runtime: Runtime[Tools]) -> dict:
    """Book the wished slot if it is clear and free. PostgreSQL has the last word."""
    visit, reply = state["visit"], state["reply"]
    if state.get("slot_settled"):
        return {}
    phone, language = runtime.context.phone_for(visit), visit["language"]
    wanted = reply.get("slot")
    if not wanted or wanted == visit["slot"]:
        # Someone who confirmed keeps the slot, unless the reply hints at another time.
        settled = (reply.get("keeps_booked_slot") or wanted == visit["slot"]
                   or (state["choice"] == "confirm" and not reply.get("time_words")))
        if settled:
            return {"slot_settled": True}
        return {"choice": "reschedule"}
    if runtime.context.db.move(visit["id"], date.fromisoformat(visit["day"]), wanted):
        return {"slot_settled": True, "choice": "reschedule", "visit": visit | {"slot": wanted}}
    line = phrase("slot_full", language, wanted=slot_name(wanted, language))
    return {"choice": "reschedule", "transcript": talk(state, runtime, phone, line)}


def next_step(state: CallState) -> str:
    done = state.get("slot_settled") and state.get("problem") and state.get("landmark")
    if done:
        return "finish"
    if state["detail_turns"] >= settings.MAX_DETAIL_TURNS:
        return "give_up"
    if not state.get("slot_settled") and state.get("slot_asks", 0) >= 1 \
            and not state["reply"].get("slot") and state["reply"]["intent"] != "question":
        return "give_up"  # asked for a clear time once already, still vague
    return "ask"


def finish(state: CallState, runtime: Runtime[Tools]) -> dict:
    visit, phone = state["visit"], runtime.context.phone_for(state["visit"])
    status = "rescheduled" if state["choice"] == "reschedule" else "confirmed"
    return {"ended": True, "status": status, "transcript": talk(
        state, runtime, phone, phrase("goodbye", visit["language"], visit))}


def give_up(state: CallState, runtime: Runtime[Tools]) -> dict:
    """Too many open points: a human settles the rest, the old slot stays reserved."""
    visit, phone = state["visit"], runtime.context.phone_for(state["visit"])
    if state["reply"]["intent"] == "failed":
        kind, reason = "model_failed", "The language model did not answer, nothing was guessed."
    elif not state.get("slot_settled"):
        kind = "unclear_slot"
        reason = f"No clear time given, last words: \"{last_words(state)}\""
    else:
        missing = " and ".join(f for f in ("problem", "landmark") if not state.get(f))
        kind, reason = "missing_details", f"Still missing: {missing}."
    return {
        "ended": True, "status": "needs_human", "cases": [human_case(state, kind, reason)],
        "transcript": talk(state, runtime, phone, phrase("to_human", visit["language"])),
    }


def build():
    graph = StateGraph(CallState, context_schema=Tools)
    for node in (ask, understand, urgent, withdraw, answer_question, settle_slot, finish, give_up):
        graph.add_node(node.__name__, node)
    graph.add_edge(START, "ask")
    graph.add_edge("ask", "understand")
    graph.add_conditional_edges("understand", after_understand,
                                ["urgent", "withdraw", "answer_question", "settle_slot", "give_up"])
    # A reply can hold a question and details at once, so both paths meet in settle_slot.
    graph.add_edge("answer_question", "settle_slot")
    graph.add_conditional_edges("settle_slot", next_step, ["ask", "finish", "give_up"])
    for last in ("urgent", "withdraw", "finish", "give_up"):
        graph.add_edge(last, END)
    return graph.compile(name="detail_agent")
