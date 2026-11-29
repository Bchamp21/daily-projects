from baseline import Baseline, LABELS
from fewshot import FewShotSelector, build_prompt
from classifier import SentimentClassifier, parse_label, gate, NEEDS_REVIEW
from metrics import coverage_table, pick_threshold, per_class, confusion, accuracy
from demo import load, report

TRAIN, TEST = load()


def test_dataset_split_and_labels():
    assert len(TRAIN) + len(TEST) >= 40
    assert {l for _, l in TRAIN + TEST} == set(LABELS)
    assert not {t for t, _ in TRAIN} & {t for t, _ in TEST}      # no leakage


def test_baseline_obvious_cases_and_confidence_range():
    b = Baseline(TRAIN)
    assert b.predict("Company beats estimates, shares surge")[0] == "positive"
    assert b.predict("Company misses estimates, shares plunge")[0] == "negative"
    lab, conf = b.predict("Company schedules earnings call")
    assert lab == "neutral" and 0 <= conf <= 1


def test_fewshot_picks_most_similar_examples():
    ex = FewShotSelector(TRAIN).select("Shares plunge after FDA rejects drug", k=3)
    assert ex[0] == ("Globex shares plunge after FDA rejects lead drug", "negative")
    prompt = build_prompt("X beats", ex)
    assert prompt.count("Headline:") == 4 and prompt.rstrip().endswith("Answer:")


CASES = [
    ('{"label": "Positive", "confidence": 0.9}', ("positive", 0.9)),
    ('Sure! {"label":"neutral"}', ("neutral", None)),
    ("negative", ("negative", None)),
    ('{"label": "bullish"}', None),
    ("positive or negative", None),
    ('{"label": "negative", "confidence": 7}', ("negative", None)),
]


def test_parse_label_validates():
    for raw, expected in CASES:
        assert parse_label(raw) == expected, raw


def test_llm_retry_once_on_bad_output():
    calls = []
    def fake(prompt):
        calls.append(prompt)
        return "I think it's bullish" if len(calls) == 1 else '{"label": "negative", "confidence": 0.8}'
    p = SentimentClassifier(TRAIN, llm=fake).classify("Acme misses estimates")
    assert len(calls) == 2 and "invalid" in calls[1]
    assert p["label"] == "negative" and p["source"] == "llm"


def test_two_bad_outputs_fall_back_to_baseline():
    p = SentimentClassifier(TRAIN, llm=lambda _: "no idea").classify("Acme misses estimates")
    assert p["source"] == "baseline(bad_llm_output)" and p["label"] == "negative"


def test_unreachable_ollama_falls_back_and_stops_calling():
    calls = []
    def down(prompt):
        calls.append(1)
        raise ConnectionRefusedError("no ollama")
    clf = SentimentClassifier(TRAIN, llm=down)
    assert clf.classify("Acme beats estimates")["source"] == "baseline"
    assert clf.classify("Acme misses estimates")["source"] == "baseline"
    assert len(calls) == 1


def test_confidence_blends_llm_votes_and_baseline():
    clf = SentimentClassifier(TRAIN, llm=lambda _: '{"label": "positive", "confidence": 1.0}')
    agree = clf.classify("Stock surges after earnings beat")       # examples + baseline agree
    odd = clf.classify("Company schedules earnings call")           # LLM says positive, others neutral
    assert agree["confidence"] > odd["confidence"]
    assert gate(odd, 0.7) == NEEDS_REVIEW and gate(agree, 0.7) == "positive"


def test_metrics_and_threshold_pick():
    gold = ["positive", "negative", "neutral", "neutral"]
    preds = [{"label": "positive", "confidence": .9}, {"label": "negative", "confidence": .8},
             {"label": "positive", "confidence": .4}, {"label": "neutral", "confidence": .6}]
    labs = [p["label"] for p in preds]
    assert accuracy(gold, labs) == 0.75
    assert confusion(gold, labs)["neutral"]["positive"] == 1
    assert per_class(gold, labs)["positive"] == (0.5, 1.0)
    rows = coverage_table(gold, preds, [0.0, 0.5, 0.85, 0.95])
    assert rows[1] == (0.5, 0.75, 1.0, 3) and rows[3][2] is None
    assert pick_threshold(rows, 0.95)[0] == 0.5          # lowest threshold that meets target
    assert pick_threshold(rows, 1.01) is None


def test_demo_report_offline():
    out = report(TRAIN, TEST, llm=None)
    assert "Accuracy (no gate)" in out and "Chosen threshold" in out and "| 0.70 |" in out
