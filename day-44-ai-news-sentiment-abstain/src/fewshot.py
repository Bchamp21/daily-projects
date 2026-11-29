"""Dynamic few-shot: pick the k most similar labelled train headlines for each query."""
from textsim import Tfidf, cosine


class FewShotSelector:
    def __init__(self, train):
        self.train = train
        self.tfidf = Tfidf([t for t, _ in train])
        self.vecs = [self.tfidf.vec(t) for t, _ in train]

    def select(self, text, k=4):
        q = self.tfidf.vec(text)
        ranked = sorted(range(len(self.train)), key=lambda i: (-cosine(q, self.vecs[i]), i))
        return [self.train[i] for i in ranked[:k]]


def build_prompt(text, examples):
    lines = ["Classify the sentiment of a stock-news headline for the company's shareholders.",
             'Answer ONLY with JSON: {"label": "positive|negative|neutral", "confidence": 0.0-1.0}', ""]
    for t, lab in examples:
        lines += [f"Headline: {t}", f'Answer: {{"label": "{lab}"}}', ""]
    lines += [f"Headline: {text}", "Answer:"]
    return "\n".join(lines)
