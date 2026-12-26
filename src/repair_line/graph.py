"""Connects the three agents: one graph for a phone call, one graph for the whole evening."""

from datetime import date

from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime
from langgraph.types import Send

from .agents import calling, decision, detail
from .state import CallState, DayState, Tools


def after_calling(state: CallState) -> str:
    """Only customers who confirm or reschedule are asked for details."""
    return "save_call" if state.get("ended") else "detail_agent"


def save_call(state: CallState, runtime: Runtime[Tools]) -> dict:
    runtime.context.log.save_transcript(
        state["run_id"], state["visit"], state["transcript"], state["status"])
    return {}


def build_call():
    graph = StateGraph(CallState, context_schema=Tools)
    graph.add_node("calling_agent", calling.build())
    graph.add_node("detail_agent", detail.build())
    graph.add_node("save_call", save_call)
    graph.add_edge(START, "calling_agent")
    graph.add_conditional_edges("calling_agent", after_calling, ["detail_agent", "save_call"])
    graph.add_edge("detail_agent", "save_call")
    graph.add_edge("save_call", END)
    return graph.compile(name="customer_call")


CALL = build_call()


def load_visits(state: DayState, runtime: Runtime[Tools]) -> dict:
    visits = runtime.context.db.visits(date.fromisoformat(state["day"]))
    return {"visits": [v | {"day": state["day"]} for v in visits]}


def one_call_each(state: DayState) -> list[Send]:
    return [Send("customer_call", {"run_id": state["run_id"], "visit": v,
                                   "transcript": [], "cases": []})
            for v in state["visits"]]


def customer_call(state: CallState, runtime: Runtime[Tools]) -> dict:
    result = CALL.invoke(state, context=runtime.context)
    keep = ("visit", "status", "problem", "landmark", "cases")
    return {"calls": [{k: result.get(k) for k in keep}]}


def build_day(checkpointer=None):
    graph = StateGraph(DayState, context_schema=Tools)
    graph.add_node("load_visits", load_visits)
    graph.add_node("customer_call", customer_call)
    graph.add_node("decision_agent", decision.build())
    graph.add_edge(START, "load_visits")
    graph.add_conditional_edges("load_visits", one_call_each, ["customer_call"])
    graph.add_edge("customer_call", "decision_agent")
    graph.add_edge("decision_agent", END)
    return graph.compile(checkpointer=checkpointer, name="evening_run")
