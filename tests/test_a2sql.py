import sqlite3
import sys
from pathlib import Path

import pytest

from graphem.a2sql import csv2sql, txt2sql, xlsx2sql, xml2sql

DEMO_OUT = Path(__file__).parents[1] / "xdemo" / "01_text_to_sqlite" / "out"


@pytest.fixture
def run(tmp_path, monkeypatch):
    """run a tool's main() with arguments, then query the database it made"""
    monkeypatch.chdir(tmp_path)

    def _run(module, args, query):
        monkeypatch.setattr(sys, "argv", ["tool", "a.sqlite"] + args)
        assert module.main() == 0
        conn = sqlite3.connect("a.sqlite")
        try:
            return conn.execute(query).fetchall()
        finally:
            conn.close()
    return _run


def test_txt2sql_readme_example(run, tmp_path):
    (tmp_path / "exp.log").write_text(
        "./a.out 3\nrunning time: 32.4 sec\n./a.out 6\nrunning time: 27.8 sec\n")
    rows = run(txt2sql,
               ["--table", "a_out_runtime",
                "--exp", "./a.out (?P<x>.*)",
                "--row", "running time: (?P<runtime>.*) sec",
                "--file", "exp.log"],
               "select file, x, runtime from a_out_runtime")
    assert rows == [("exp.log", 3, 32.4), ("exp.log", 6, 27.8)]


def test_txt2sql_demo(run):
    files = sorted(map(str, DEMO_OUT.glob("*.txt")))
    rows = run(txt2sql,
               ["--table", "a",
                "-e", r"M = (?P<M>\d+), N = (?P<N>\d+), K = (?P<K>\d+)",
                "-r", r"(?P<idx>\d+) : T = (?P<T>\d+)"] + files,
               "select count(*), sum(T) from a")
    assert rows == [(1250, 28925083187)]


def test_csv2sql(run, tmp_path):
    (tmp_path / "t.csv").write_text("name,v\nあ,1\nb,2.5\n", encoding="utf-8")
    rows = run(csv2sql, ["--table", "t", "--skip", "1", "x=$1", "y=$2", "t.csv"],
               "select line, x, y from t")
    assert rows == [(2, "あ", 1), (3, "b", 2.5)]


def test_xml2sql(run, tmp_path):
    (tmp_path / "t.xml").write_text(
        "<r><rec><a>1</a><b>x</b></rec><rec><a>2</a><b>y</b></rec></r>")
    rows = run(xml2sql, ["--table", "t", "--record_tag", "rec", "t.xml"],
               "select a, b from t")
    assert rows == [(1, "x"), (2, "y")]


def test_xlsx2sql(run, tmp_path):
    openpyxl = pytest.importorskip("openpyxl")
    book = openpyxl.Workbook()
    book.active.append(["a", 1])
    book.active.append(["b", 2.5])
    book.save(tmp_path / "t.xlsx")
    rows = run(xlsx2sql, ["--table", "t", "x=$1", "y=$2", "t.xlsx"],
               "select x, y from t")
    assert rows == [("a", 1), ("b", 2.5)]
