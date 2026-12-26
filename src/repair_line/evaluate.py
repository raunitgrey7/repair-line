"""Measures the two jobs of the model on sentences that are not in any prompt.

30 customer replies and 15 questions, in Hindi, Hinglish and English. Run: repair-line evaluate
"""

import json

from . import settings
from .faq import Faq
from .language_model import LanguageModel
from .phrases import phrase

ASKED = {"all": "ask_all_confirm", "slot": "ask_slot", "landmark": "ask_landmark",
         "problem": "ask_problem"}


def mistakes(want: dict, got: dict) -> list[str]:
    wrong = []
    for field in ("intent", "slot", "language", "safety_risk", "keeps_booked_slot"):
        if field in want and want[field] != got[field]:
            wrong.append(f"{field}: wanted {want[field]}, got {got[field]}")
    for field in want.get("has", []):
        if not got[field]:
            wrong.append(f"{field} is empty")
    if want.get("vague") and not got["time_words"]:
        wrong.append("time_words is empty")
    if not want.get("safety_risk") and got["safety_risk"]:
        wrong.append("false alarm")
    return wrong


def replies() -> list[tuple[str, list[str]]]:
    model, results = LanguageModel(), []
    for line in (settings.ROOT / "data/eval.jsonl").read_text().splitlines():
        row = json.loads(line)
        visit = {"appliance": "washing machine", "slot": row["slot"], "customer": "Test"}
        asked = phrase(ASKED[row["asked"]], "en", visit, free="9 to 11 AM, 2 to 4 PM")
        got = model.read_reply(row["said"], visit, asked).model_dump()
        results.append((row["said"], mistakes(row["want"], got)))
    return results


def questions() -> list[tuple[str, list[str]]]:
    """The right passage has to be used, and none at all if the answer is not there."""
    faq, results = Faq(LanguageModel()), []
    for line in (settings.ROOT / "data/eval_faq.jsonl").read_text().splitlines():
        row = json.loads(line)
        answer = faq.ask(row["q"], row["language"])
        nearest = faq.nearest(row["q"])
        used = nearest[answer.source - 1]["heading"] if answer.found else None
        ok = used == row["passage"]
        results.append((row["q"], [] if ok else [f"wanted {row['passage']}, got {used}"]))
    return results
