"""The only place that talks to a language model. LangChain, with structured output."""

import re

from langchain_core.prompts import ChatPromptTemplate
from langchain_ollama import ChatOllama

from . import settings
from .state import CustomerReply, FaqAnswer

# Words that always count as danger. The model may add cases, it can never remove one.
DANGER = re.compile(
    r"burn(ing|t)|smok(e|ing)|spark|electric shock|gas leak|on fire|caught fire"
    r"|जलने|जल रह|धुआ|धुएँ|चिंगारी|करंट|आग लग|गैस लीक|jalne|jal rah|dhuan|dhua|current lag",
    re.IGNORECASE,
)

READ_REPLY = ChatPromptTemplate.from_messages([
    ("system", """You turn one spoken reply of a customer into JSON for an appliance repair service.
The reply is Hindi, English or a mix of both. Fill in every field. Use null if the reply does
not say it. Never guess.

The visit: {appliance}, tomorrow, booked from {booked}.
The agent just asked: {asked}

problem: what is wrong with the appliance, short, in English.
landmark: any place that helps to find the home, short, in English.
time_words: everything the reply says about the time, in the customer's words.
clock_time: the wanted start as HH:MM in 24 hours. Only if an exact time was said.
  "at 5 in the evening" is 17:00, "11 to 1" is 11:00, "2 baje" is 14:00.
  "after lunch", "in the evening maybe", "whenever" have no clock time: null.
keeps_booked_slot: true only if the customer says that the booked time is fine.
safety_risk: true for a burning smell, smoke, sparks, an electric shock, melting or gas.
question: only if the customer wants to know something from us. "Not sure yet" is no question.
intent, exactly one:
  stop_calls: does not want to be called any more
  not_home: will not be at home tomorrow
  cancel: does not need the repair any more
  question: asks something and wants an answer
  details: says a problem, a place or a time, or agrees
  unclear: none of these

Examples:
"पंखे से आवाज़ आती है, घर गुरुद्वारे के सामने है, शाम पाँच बजे आइए" gives problem "makes a noise",
landmark "opposite the gurdwara", time_words "शाम पाँच बजे", clock_time "17:00", intent "details".
"It leaks, we are near the bus stand, that time works" gives problem "leaks", landmark
"near the bus stand", time_words "that time works", clock_time null, keeps_booked_slot true,
intent "details"."""),
    ("human", "{said}"),
])

ANSWER_QUESTION = ChatPromptTemplate.from_messages([
    ("system", """You answer a customer of an appliance repair service on the phone.
Use only the passages below. Set found to true only if a passage answers exactly what was asked.
A price for something else is not an answer. The total cost of a repair is not in the passages
unless a passage names that same repair. If it is not there, set found to false.
If found: source is the number of that passage, answer is one short sentence in {language}.

Passages:
{passages}"""),
    ("human", "{question}"),
])


class LanguageModel:
    def __init__(self):
        chat = ChatOllama(
            model=settings.CHAT_MODEL, base_url=settings.OLLAMA_URL, temperature=0,
            reasoning=False, num_ctx=4096, client_kwargs={"timeout": 60},
        )
        # Wrong or broken JSON raises an error, and the call is tried once more.
        self._read = (READ_REPLY | chat.with_structured_output(CustomerReply)).with_retry(
            stop_after_attempt=2)
        self._answer = (ANSWER_QUESTION | chat.with_structured_output(FaqAnswer)).with_retry(
            stop_after_attempt=2)

    def read_reply(self, said: str, visit: dict, asked: str) -> CustomerReply:
        reply = self._read.invoke({
            "said": said, "appliance": visit["appliance"], "booked": visit["slot"], "asked": asked,
        })
        if DANGER.search(said):
            reply.safety_risk = True
        return reply

    def answer(self, question: str, passages: list[dict], language: str) -> FaqAnswer:
        text = "\n\n".join(f"Passage {n}: {p['heading']}\n{p['text']}"
                           for n, p in enumerate(passages, start=1))
        result = self._answer.invoke({
            "question": question, "passages": text,
            "language": "Hindi" if language == "hi" else "English",
        })
        # An answer only counts if the model names a passage that it was really given.
        if not (result.found and result.answer and result.source in range(1, len(passages) + 1)):
            return FaqAnswer(found=False, source=None, answer=None)
        return result
