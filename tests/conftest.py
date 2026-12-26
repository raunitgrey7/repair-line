"""Tests run against real PostgreSQL and MongoDB, but with a stand-in for the language model."""

import json

import pytest

from repair_line import settings
from repair_line.phone import ScriptedPhone
from repair_line.state import CustomerReply, FaqAnswer, Tools
from repair_line.store_mongo import CallLog
from repair_line.store_pg import Bookings


def R(intent="details", **said):
    nothing = {"problem": None, "landmark": None, "time_words": None, "clock_time": None,
               "keeps_booked_slot": False, "safety_risk": False, "question": None}
    return CustomerReply(language="en", intent=intent, **(nothing | said))


REPLIES = {
    "The fridge is not cooling, we are behind Axis Bank, the time is fine":
        R(problem="not cooling", landmark="behind Axis Bank", keeps_booked_slot=True),
    "The fridge is not cooling at all. We are behind Axis Bank in Sector 18, and the time is fine.":
        R(problem="not cooling", landmark="behind Axis Bank", keeps_booked_slot=True),
    "Actually, I will not be home": R("not_home"),
    "Come sometime after lunch, maybe": R(time_words="after lunch, maybe"),
    "Whenever, I am not sure": R("unclear", time_words="whenever"),
    "Water leaks from the door. The house is opposite City Park. Come sometime after lunch, maybe":
        R(problem="door leaks", landmark="opposite City Park", time_words="after lunch, maybe"),
    "Not sure yet, whenever you can": R("unclear", time_words="whenever"),
    "The fridge leaks water, near Shiv Mandir, come at 11 AM":
        R(problem="leaks water", landmark="near Shiv Mandir", clock_time="11:00"),
    "Then 4 to 6 PM please": R(clock_time="16:00"),
    "फ्रिज से पानी टपक रहा है, घर शिव मंदिर के पास है, सुबह ग्यारह से एक के बीच आइए":
        R(problem="leaks water", landmark="near Shiv Mandir", clock_time="11:00"),
    "ठीक है, चार से छह बजे आ जाइए": R(clock_time="16:00"),
    "There is a burning smell from the microwave": R(problem="burning smell", safety_risk=True),
    "There is a burning smell coming from the microwave":
        R(problem="burning smell", safety_risk=True),
    "How much will the repair cost?": R("question", question="How much will the repair cost?"),
    "It makes a loud noise, next to metro gate 2, the time is ok":
        R(problem="loud noise", landmark="next to metro gate 2", keeps_booked_slot=True),
    "The purifier makes a loud noise, we live next to the metro station gate 2, same time is ok":
        R(problem="loud noise", landmark="next to metro gate 2", keeps_booked_slot=True),
    "Do not call me again": R("stop_calls"),
    "क्या मैं यूपीआई से पैसे दे सकता हूँ?": R("question", question="Can I pay by UPI?"),
    "एसी ठंडा नहीं कर रहा, घर डीएवी स्कूल के सामने है, समय ठीक है":
        R(problem="not cooling", landmark="opposite DAV School", keeps_booked_slot=True),
}


class FakeModel:
    def read_reply(self, said, visit, asked):
        return REPLIES[said].model_copy()


class FakeFaq:
    def ask(self, question, language):
        if "UPI" in question:
            return FaqAnswer(found=True, source=1, answer="Yes, UPI is fine.")
        return FaqAnswer(found=False, source=None, answer=None)


@pytest.fixture
def make_tools():
    db, log = Bookings(), CallLog(name="repair_test")
    db.seed()
    log.clear()

    def build(script=None, model=None):
        mock = json.loads((settings.ROOT / "data/mock.json").read_text())
        scripts = {v["id"]: v["script"] for v in mock["visits"]}
        phones = {}

        def phone_for(visit):
            return phones.setdefault(
                visit["id"], ScriptedPhone(script or scripts[visit["id"]]))

        return Tools(db=db, log=log, language=model or FakeModel(), faq=FakeFaq(),
                     phone_for=phone_for)

    return build
