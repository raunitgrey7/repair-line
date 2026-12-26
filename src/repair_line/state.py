"""The data that travels through the graphs."""

from dataclasses import dataclass
from typing import Annotated, Any, Literal, TypedDict

from pydantic import BaseModel, Field, computed_field

from .settings import SLOTS

Slot = Literal["09-11", "11-13", "14-16", "16-18"]


def extend(old: list, new: list) -> list:
    """Add new entries to a list in the state.

    An agent is a graph inside a graph and hands back its whole list, old entries included.
    A plain "old + new" would then store those twice, so a list that already begins with the
    old entries replaces them.
    """
    return new if new[:len(old)] == old else old + new


def slot_for(clock_time: str | None) -> Slot | None:
    """09:30 is in the slot 09-11. Lunch time and evenings are in no slot."""
    try:
        hour = int((clock_time or "").split(":")[0])
    except ValueError:
        return None
    return next((s for s in SLOTS if int(s[:2]) <= hour < int(s[3:])), None)


class CustomerReply(BaseModel):
    """What one spoken reply means. This is the JSON the detail agent produces.

    No field has a default, so the model has to fill in every one of them, null included.
    The intent comes last: by then the model has already written down what was said.
    """

    language: Literal["en", "hi"] = Field(description="hi for Hindi, also in Latin letters")
    problem: str | None = Field(description="what is wrong with the appliance, in English")
    landmark: str | None = Field(description="place near the home, in English")
    time_words: str | None = Field(description="the customer's words about the time")
    clock_time: str | None = Field(
        description="wanted start as HH:MM, 24 hours, only if an exact time was said")
    keeps_booked_slot: bool = Field(description="true if the customer says the booked time is fine")
    safety_risk: bool = Field(description="burning smell, smoke, sparks, electric shock, gas")
    question: str | None = Field(description="the question, if one was asked")
    intent: Literal["details", "question", "not_home", "cancel", "stop_calls", "unclear"]

    @computed_field
    @property
    def slot(self) -> Slot | None:
        """Chosen by code from the clock time, never by the model."""
        return slot_for(self.clock_time)


class FaqAnswer(BaseModel):
    """An answer that may only come from the FAQ or the price list."""

    found: bool = Field(description="true only if the passages answer exactly this question")
    source: int | None = Field(description="number of the passage that was used")
    answer: str | None = Field(description="one short sentence, only if found")


class HumanCase(TypedDict):
    visit_id: str
    customer: str
    kind: str  # urgent, no_answer, wrong_key, unclear_slot, new_date, stop_calls, question, ...
    urgent: bool
    slot_is_open: bool  # True if a human has to decide whether the slot is kept
    reason: str


class CallState(TypedDict, total=False):
    """One phone call with one customer."""

    run_id: str
    visit: dict[str, Any]
    attempt: int
    wrong_keys: int
    choice: str | None  # confirm, cancel, reschedule
    ended: bool  # True once nothing more should be said
    asked: str  # what the agent asked last
    detail_turns: int
    slot_asks: int
    reply: dict[str, Any] | None
    problem: str | None
    landmark: str | None
    slot_settled: bool
    status: str
    transcript: Annotated[list[dict], extend]
    cases: Annotated[list[HumanCase], extend]


class DayState(TypedDict, total=False):
    """The whole evening: all calls, then the schedule."""

    run_id: str
    day: str
    visits: list[dict]
    calls: Annotated[list[dict], extend]
    human_cases: list[HumanCase]  # collected from all calls
    human_decisions: dict[str, str]  # visit id -> keep or release
    reviewed: bool
    schedule: list[dict]


@dataclass
class Tools:
    """Everything the nodes need from outside. Passed in as the graph's context."""

    db: Any  # store_pg.Bookings
    log: Any  # store_mongo.CallLog
    language: Any  # language_model.LanguageModel
    faq: Any  # faq.Faq
    phone_for: Any  # function: visit -> phone
