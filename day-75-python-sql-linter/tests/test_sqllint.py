import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sqllint import lint_text, main, mask  # noqa: E402


def rules(sql):
    return [f.rule for f in lint_text(sql)]


def test_mask_keeps_length_and_lines():
    sql = "select 'a;b' -- x\n/* y\n z */ from t"
    m = mask(sql)
    assert len(m) == len(sql) and m.count("\n") == sql.count("\n")
    assert "x" not in m and "a;b" not in m


def test_select_star_warns_but_not_count_star():
    assert rules("select * from prices;") == ["L001"]
    assert rules("select count(*) from prices;") == []


def test_comments_and_strings_are_ignored():
    sql = "-- select * from t\nselect 'delete from t' as note from t;"
    assert rules(sql) == []


def test_delete_and_update_without_where():
    assert rules("delete from prices;") == ["L002"]
    assert rules("delete from prices where dt < '2020-01-01';") == []
    assert rules("update prices set close = 0;") == ["L003"]


def test_semicolon_in_string_does_not_split_statement():
    assert rules("update t set note = 'a;b' where id = 1;") == []


def test_drop_table_if_exists():
    assert rules("drop table gold.x;") == ["L004"]
    assert rules("drop table if exists gold.x;") == []


def test_secret_detected_not_in_comment():
    assert rules("select 1 where password = 'hunter2';") == ["L005"]
    assert rules("-- password = 'old'\nselect 1;") == []


def test_line_numbers_and_inline_ignore():
    sql = "select 1;\n\ndelete from t;\nselect * from t; -- lint: ignore=L001\n"
    f = lint_text(sql)
    assert [(x.line, x.rule) for x in f] == [(3, "L002")]


def test_cli_exit_codes(tmp_path, capsys):
    good = tmp_path / "good.sql"
    good.write_text("select id from t;")
    assert main([str(tmp_path)]) == 0
    (tmp_path / "bad.sql").write_text("delete from t;")
    assert main([str(tmp_path)]) == 1
    assert "bad.sql:1 L002 error" in capsys.readouterr().out
    assert main([str(tmp_path / "nope")]) == 2
