import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import dedup as d  # noqa: E402


def test_shingles_keep_numbers_and_short_text():
    s = d.shingles("Shares rose 6% today")
    assert "shares rose 6%" in s and "rose 6% today" in s
    assert d.shingles("Hi there") == {"hi there"}
    assert d.shingles("") == set()


def test_jaccard():
    assert d.jaccard({1, 2}, {2, 3}) == 1 / 3
    assert d.jaccard(set(), set()) == 0.0


def test_minhash_estimate_is_close_to_real_jaccard():
    a, b = d.shingles(d.SAMPLE[0]["text"]), d.shingles(d.SAMPLE[2]["text"])
    h = d.make_hashers(256)
    sa, sb = d.signature(a, h), d.signature(b, h)
    estimate = sum(x == y for x, y in zip(sa, sb)) / len(h)
    assert abs(estimate - d.jaccard(a, b)) < 0.15


def test_sample_finds_the_five_true_pairs_and_not_the_opposite_story():
    pairs, n_cand = d.find_pairs(d.SAMPLE)
    found = {(p["a"], p["b"]) for p in pairs}
    assert found == d.true_pairs(d.SAMPLE)
    assert not any("d1" in pair for pair in found)  # "missed" is not "beat"
    assert n_cand < 45  # LSH skipped most pairs


def test_judge_only_sees_borderline_pairs_and_no_keeps_them_apart():
    calls = []

    def judge(a, b):
        calls.append((a, b))
        return False

    pairs, _ = d.find_pairs(d.SAMPLE, judge=judge)
    assert calls and all("missed" in a + b for a, b in calls)
    assert len(pairs) == 5


def test_a_yes_man_judge_would_merge_opposite_news():
    pairs, _ = d.find_pairs(d.SAMPLE, judge=lambda a, b: True)
    assert any(p["by"] == "llm" and "d1" in (p["a"], p["b"]) for p in pairs)


def test_clusters_keep_the_earliest_article():
    pairs, _ = d.find_pairs(d.SAMPLE)
    groups = {g["keep"]: g["drop"] for g in d.clusters(d.SAMPLE, pairs)}
    assert groups["a1"] == ["a2", "a3"]
    assert groups["b1"] == ["b2"]
    assert groups["d1"] == [] and groups["f1"] == []
    assert len(groups) == 6


def test_same_result_every_run():
    assert d.find_pairs(d.SAMPLE) == d.find_pairs(d.SAMPLE)


def test_eval_beats_naive(capsys):
    assert d.main(["--eval"]) == 0
    out = capsys.readouterr().out
    assert "naive exact match  precision=1.00 recall=0.00" in out
    assert "minhash + jaccard  precision=1.00 recall=1.00" in out


def test_file_input_and_json(tmp_path, capsys):
    f = tmp_path / "news.jsonl"
    rows = [{"id": "x", "published": "2026-01-01T09:00", "text": "Big Bank raised its dividend by 5% on Friday morning."},
            {"id": "y", "published": "2026-01-01T08:00", "text": "Big Bank raised its dividend by 5% on Friday morning, sources said."}]
    f.write_text("\n".join(json.dumps(r) for r in rows))
    assert d.main(["--file", str(f), "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["groups"] == [{"keep": "y", "drop": ["x"]}]


def test_duplicate_ids_exit_2(tmp_path):
    f = tmp_path / "bad.jsonl"
    f.write_text('{"id":"x","published":"1","text":"a b c"}\n{"id":"x","published":"2","text":"a b c"}')
    assert d.main(["--file", str(f)]) == 2


def test_ollama_down_fails_closed():
    judge = d.ollama_judge(url="http://127.0.0.1:9/api/generate")
    assert judge("a", "b") is False
