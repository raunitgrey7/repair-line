"""RAG over the FAQ and the price list: one passage per heading, searched by meaning."""

from langchain_core.vectorstores import InMemoryVectorStore
from langchain_ollama import OllamaEmbeddings

from . import settings
from .state import FaqAnswer


def load_passages() -> list[dict]:
    passages = []
    for name in ("faq.md", "prices.md"):
        text = (settings.ROOT / "data" / name).read_text()
        for block in text.split("## ")[1:]:
            heading, body = block.split("\n", 1)
            passages.append({"heading": heading.strip(), "text": body.strip(), "file": name})
    return passages


class Faq:
    def __init__(self, language_model):
        self.model = language_model
        embeddings = OllamaEmbeddings(model=settings.EMBED_MODEL, base_url=settings.OLLAMA_URL)
        self.store = InMemoryVectorStore(embeddings)
        passages = load_passages()
        self.store.add_texts([f"{p['heading']}: {p['text']}" for p in passages], passages)

    def nearest(self, question: str) -> list[dict]:
        return [d.metadata for d in self.store.similarity_search(question, k=3)]

    def ask(self, question: str, language: str) -> FaqAnswer:
        return self.model.answer(question, self.nearest(question), language)
