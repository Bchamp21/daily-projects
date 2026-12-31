import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import linker as L


def test_cue_links_ambiguous_name():
    assert L.tickers("Apple shares rose 3% after earnings.") == {"AAPL"}


def test_lowercase_fruit_not_linked():
    assert L.tickers("I ate an apple and a banana.") == set()


def test_negative_cue_beats_everything():
    always_yes = lambda *a: True
    assert L.tickers("The Amazon rainforest lost trees.", always_yes) == set()
    assert L.tickers("Nikola Tesla invented the motor.", always_yes) == set()


def test_longest_name_wins_and_possessive():
    links = L.link("Apple Inc said Nvidia's chips sold out.")
    assert [(l.ticker, l.surface, l.reason) for l in links] == [
        ("AAPL", "Apple Inc", "name"), ("NVDA", "Nvidia's", "name")]


def test_cashtag_and_symbol():
    assert L.tickers("$tsla and MSFT moved; msft is lowercase noise") == {"TSLA", "MSFT"}


def test_llm_only_asked_when_unclear():
    calls = []
    def judge(text, surface, ticker):
        calls.append(surface); return True
    assert L.tickers("Apple shares rose.", judge) == {"AAPL"}   # cue decides
    assert calls == []
    assert L.tickers("Apple opened a new office in Denver.", judge) == {"AAPL"}
    assert calls == ["Apple"]


def test_llm_error_fails_closed():
    def boom(*a): raise TimeoutError
    assert L.tickers("Apple opened a new office.", boom) == set()


def test_no_judge_means_no_guess():
    assert L.tickers("Apple opened a new office.") == set()


def test_eval_beats_naive():
    naive, ours = L.score(L.naive_tickers), L.score(L.tickers)
    assert ours["precision"] == 1.0 and ours["recall"] == 1.0
    assert naive["false_links"] >= 4


def test_cli_exit_codes(capsys):
    assert L.main(["--eval"]) == 0
    assert L.main(["Meta Platforms beat estimates", "--json"]) == 0
    assert '"META"' in capsys.readouterr().out
