from chat import ChatRAG
from evaluate import compare, load
from retriever import Retriever
from rewriter import OllamaRewriter, RuleRewriter, valid_rewrite

DOCS, CONVS = load()


def test_carries_company_into_follow_up():
    rw = RuleRewriter()
    rw.rewrite("How did Apple do on earnings?")
    q = rw.rewrite("Did it raise the dividend?")
    assert "Apple" in q and "dividend" in q


def test_what_about_carries_topic_and_switches_company():
    rw = RuleRewriter()
    rw.rewrite("Did Apple raise the dividend?")
    q = rw.rewrite("What about Microsoft?")
    assert "dividend" in q and "Apple" not in q


def test_standalone_question_unchanged():
    assert RuleRewriter().rewrite("Tesla lawsuit news") == "Tesla lawsuit news"


def test_rewrite_beats_raw_on_eval_set():
    res = compare(DOCS, CONVS)
    assert res["rewritten"]["hit@1"] == 1.0
    assert res["raw"]["hit@1"] < 0.7
    assert res["rewritten"]["mrr"] > res["raw"]["mrr"]


def test_chat_cites_right_doc_across_turns():
    bot = ChatRAG(Retriever(DOCS))
    assert bot.ask("Any news on Nvidia's CEO?")["source"] == "n11"
    assert bot.ask("Is the company in a lawsuit?")["source"] == "n12"


def test_unknown_question_abstains():
    out = ChatRAG(Retriever(DOCS)).ask("best pizza recipe tonight")
    assert out["source"] is None


def test_validator_rejects_bad_llm_output():
    assert valid_rewrite("Did Apple raise its dividend?", "AAPL")
    assert not valid_rewrite("", "AAPL")
    assert not valid_rewrite("Did Microsoft raise its dividend?", "AAPL")   # wrong company
    assert not valid_rewrite("Sure! Here is\nthe rewrite", None)


def test_llm_good_output_used_and_bad_output_falls_back():
    good = OllamaRewriter(call=lambda p: "Did Apple raise its dividend?")
    good.rewrite("How did Apple do on earnings?")
    assert good.rewrite("Did it raise the dividend?") == "Did Apple raise its dividend?"

    bad = OllamaRewriter(call=lambda p: "Tesla dividend")         # hallucinated company
    bad.rewrite("How did Apple do on earnings?")
    assert "Apple" in bad.rewrite("Did it raise the dividend?") and bad.used_fallback >= 1


def test_ollama_down_falls_back_to_rules():
    def boom(p):
        raise ConnectionError("no ollama")
    rw = OllamaRewriter(call=boom)
    rw.rewrite("Nvidia earnings?")
    assert "Nvidia" in rw.rewrite("any lawsuit?") and rw.used_fallback == 2
