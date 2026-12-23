import json
from pathlib import Path

import pytest

from adftriage.__main__ import main
from adftriage.core import BadInput, classify, load_runs, triage

SAMPLE = Path(__file__).parents[1] / "data" / "failed_run.json"


def run(name, status, minute, kind="Copy", message="", **extra):
    stamp = f"2026-12-22T08:{minute:02d}:00Z"
    return {"activityName": name, "activityType": kind, "status": status,
            "activityRunStart": stamp, "activityRunEnd": stamp,
            "error": {"message": message}, **extra}


def test_sample_finds_the_copy_not_the_wrapper_or_later_alert():
    result = triage(load_runs(json.loads(SAMPLE.read_text())))
    assert (result.root, result.category) == ("CopyPrices", "SCHEMA")
    assert result.echoes == ("SyncEachTable", "NotifyTeam")
    assert result.skipped == ("RefreshGold",)
    assert result.recovered == ("GetWatermark",)


def test_successful_retry_is_ok():
    result = triage([run("Copy", "Succeeded", 2), run("Copy", "Failed", 1)])
    assert result.status == "OK"
    assert result.recovered == ("Copy",)


def test_success_in_another_loop_item_does_not_hide_a_failure():
    result = triage([run("Copy", "Failed", 1, iterationHash="a"),
                     run("Copy", "Succeeded", 2, iterationHash="b")])
    assert result.status == "FAILED"
    assert result.recovered == ()


def test_child_pipeline_gives_the_run_to_open():
    result = triage([run("RunChild", "Failed", 1, "ExecutePipeline",
                         output={"pipelineRunId": "child-123"})])
    assert result.category == "CHILD_PIPELINE"
    assert "child-123" in result.next_step


def test_running_is_not_called_ok():
    assert triage([run("Copy", "InProgress", 1)]).status == "IN_PROGRESS"


@pytest.mark.parametrize("message,expected", [
    ("Login failed for user", "AUTH"),
    ("429 Too Many Requests", "THROTTLED"),
    ("Cannot connect to SQL Database", "NETWORK"),
    ("The path does not exist", "NOT_FOUND"),
    ("Something new", "UNKNOWN"),
])
def test_classify(message, expected):
    assert classify(message)[0] == expected


@pytest.mark.parametrize("payload", [
    {}, [], [1], [{"activityName": "Copy"}],
    [run("Copy", "Failed", 1, activityRunEnd="yesterday")],
    {"value": [run("Copy", "Succeeded", 1)], "continuationToken": "next"},
])
def test_bad_or_partial_input_is_rejected(payload):
    with pytest.raises(BadInput):
        load_runs(payload)


def test_cli_exit_codes(tmp_path, capsys):
    good, bad = tmp_path / "good.json", tmp_path / "bad.json"
    good.write_text(json.dumps([run("Copy", "Succeeded", 1)]))
    bad.write_text("not json")
    assert main([str(good)]) == 0
    assert main([str(SAMPLE)]) == 1
    assert "Start here:   CopyPrices" in capsys.readouterr().out
    assert main([str(bad)]) == 2
