"""All ten calls, the schedule and the human in between."""

from collections import Counter
from concurrent.futures import ThreadPoolExecutor

import psycopg
import pytest
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

from repair_line.graph import build_day
from repair_line.store_pg import tomorrow


def evening(tools, decisions, parallel=1):
    config = {"configurable": {"thread_id": "t"}, "max_concurrency": parallel}
    graph = build_day(InMemorySaver())
    first = graph.invoke({"run_id": "t", "day": tomorrow().isoformat(), "calls": []},
                         config, context=tools)
    last = graph.invoke(Command(resume=decisions), config, context=tools)
    return first, last


@pytest.mark.parametrize("parallel", [1, 5])
def test_whole_evening(make_tools, parallel):
    tools = make_tools()
    first, last = evening(tools, {"V05": "keep"}, parallel)
    asked = {c["visit_id"] for c in first["__interrupt__"][0].value}
    assert asked == {"V02", "V04", "V05", "V08"}

    places = Counter((r["technician"], r["slot"]) for r in last["schedule"])
    assert max(places.values()) == 1
    status = {v["id"]: v["status"] for v in tools.db.visits(tomorrow())}
    assert status["V01"] == status["V05"] == "confirmed"
    assert status["V07"] == "rescheduled"
    assert status["V02"] == status["V04"] == status["V08"] == status["V09"] == "cancelled"
    assert all(status[f"V-W0{n}"] == "offered" for n in range(1, 5))
    assert all(r["reason"] for r in last["schedule"])


def test_every_visit_has_exactly_one_first_decision(make_tools):
    tools = make_tools()
    evening(tools, {})
    first_ones = {}
    for d in tools.log.db.decisions.find().sort("at"):
        first_ones.setdefault(d["visit_id"], d["reason"])
    assert {f"V{n:02}" for n in range(1, 11)} <= set(first_ones)


def test_urgent_cases_come_first(make_tools):
    tools = make_tools()
    evening(tools, {})
    assert tools.log.cases_for_humans("t")[0]["kind"] == "urgent"


def test_twenty_visits_fight_for_one_slot(make_tools):
    """Only as many visits get a slot as there are technicians free in it."""
    db, day = make_tools().db, tomorrow()
    free = [p for p in db.free_places(day) if p["slot"] == "16-18"]
    movable = [v["id"] for v in db.visits(day) if v["slot"] != "16-18"]
    with ThreadPoolExecutor(20) as pool:
        won = list(pool.map(lambda v: db.move(v, day, "16-18"), movable))
    assert sum(won) == len(free) == 1


def test_database_refuses_a_double_booking(make_tools):
    db, day = make_tools().db, tomorrow()
    with pytest.raises(psycopg.errors.UniqueViolation):
        db._run("UPDATE schedule SET technician_id = 'T1', slot = '09-11'"
                " WHERE visit_id = 'V02' AND visit_date = %s", (day,))
