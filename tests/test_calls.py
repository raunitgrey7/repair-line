"""One phone call at a time."""

import pytest

from repair_line.cases import CASES, check
from repair_line.graph import CALL
from repair_line.store_pg import tomorrow


def one_call(tools, visit_id, run_id="test"):
    visit = next(v for v in tools.db.visits(tomorrow()) if v["id"] == visit_id)
    return CALL.invoke({"run_id": run_id, "visit": visit | {"day": tomorrow().isoformat()},
                        "transcript": [], "cases": []}, context=tools)


@pytest.mark.parametrize("case", CASES, ids=lambda c: f"case{c.number}")
def test_the_eight_cases(make_tools, case):
    tools = make_tools(case.script)
    result = one_call(tools, case.visit_id)
    assert check(case, result, tools, "test") == []


def test_second_wrong_key_goes_to_a_human(make_tools):
    tools = make_tools({"keys": ["7", "9"]})
    result = one_call(tools, "V01")
    assert result["cases"][0]["kind"] == "wrong_key"
    assert [r["key_pressed"] for r in tools.db.responses("test")] == ["7", "9"]


def test_cancel_frees_the_slot(make_tools):
    tools = make_tools({"keys": ["2"]})
    before = len(tools.db.free_places(tomorrow()))
    assert one_call(tools, "V09")["status"] == "cancelled"
    assert len(tools.db.free_places(tomorrow())) == before + 1


def test_nobody_is_called_after_asking_for_no_calls(make_tools):
    tools = make_tools({"keys": ["1"], "says": ["Do not call me again"]})
    one_call(tools, "V08", "first")
    result = one_call(tools, "V08", "second")
    assert result["cases"][0]["kind"] == "do_not_call"
    assert tools.db.responses("second") == []


def test_a_broken_model_never_becomes_a_guess(make_tools):
    class Broken:
        def read_reply(self, *_):
            raise TimeoutError

    tools = make_tools({"keys": ["1"], "says": ["anything"]}, model=Broken())
    result = one_call(tools, "V01")
    assert result["status"] == "needs_human"
    assert result["cases"][0]["kind"] == "model_failed"


def test_a_broken_faq_is_reported_as_a_fault(make_tools):
    class Broken:
        def ask(self, *_):
            raise ConnectionError

    tools = make_tools({"keys": ["1"], "says": ["How much will the repair cost?"]})
    tools.faq = Broken()
    assert "faq_failed" in [c["kind"] for c in one_call(tools, "V06")["cases"]]


def test_silence_does_not_loop_forever(make_tools):
    result = one_call(make_tools({"keys": ["1"]}), "V01")
    assert result["cases"][0]["kind"] == "missing_details"


def test_transcript_holds_every_line_once(make_tools):
    result = one_call(make_tools({"keys": ["7", "1"], "says": [
        "The fridge is not cooling, we are behind Axis Bank, the time is fine"]}), "V01")
    keys = [t["text"] for t in result["transcript"] if t["text"].startswith("[pressed")]
    assert keys == ["[pressed 7]", "[pressed 1]"]
