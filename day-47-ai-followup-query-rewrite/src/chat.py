"""Conversational RAG: rewrite -> retrieve -> extractive answer with a citation."""
from rewriter import RuleRewriter


class ChatRAG:
    def __init__(self, retriever, rewriter=None, k=3):
        self.retriever = retriever
        self.rewriter = rewriter or RuleRewriter()
        self.k = k

    def ask(self, question):
        query = self.rewriter.rewrite(question)
        hits = self.retriever.search(query, self.k)
        score, top = hits[0]
        if score < 0.05:
            return {"query": query, "answer": "I don't know from the news I have.", "source": None, "hits": hits}
        return {"query": query, "answer": top["text"], "source": top["id"], "hits": hits}
