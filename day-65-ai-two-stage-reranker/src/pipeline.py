"""End-to-end two-stage search pipeline: fast Stage 1 -> precision Stage 2."""

from __future__ import annotations

import json
from pathlib import Path

from .reranker import RerankedResult, rerank
from .retriever import Candidate, Document, FastRetriever

DEFAULT_DATA_PATH = Path(__file__).resolve().parent.parent / "data" / "news.json"


def load_documents(path: Path = DEFAULT_DATA_PATH) -> list[Document]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    return [
        Document(
            id=row["id"],
            ticker=row["ticker"],
            title=row["title"],
            text=row["text"],
        )
        for row in raw
    ]


class TwoStageSearch:
    def __init__(self, docs: list[Document] | None = None) -> None:
        self.docs = docs if docs is not None else load_documents()
        self.retriever = FastRetriever(self.docs)

    def search(
        self,
        query: str,
        stage1_k: int = 6,
        top_k: int = 3,
        use_llm: bool = True,
    ) -> tuple[list[Candidate], list[RerankedResult]]:
        candidates = self.retriever.retrieve(query, top_n=stage1_k)
        reranked = rerank(query, candidates, top_k=top_k, use_llm=use_llm)
        return candidates, reranked
