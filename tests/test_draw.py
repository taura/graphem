import shutil
import sqlite3
import subprocess

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pytest

from graphem import lots_plots as lp


@pytest.fixture
def con():
    con = sqlite3.connect(":memory:")
    con.execute("create table a (x, y, k, l)")
    con.executemany("insert into a values (?, ?, ?, ?)",
                    [(x, 10 * x + k, k, l)
                     for x in [2, 1] for k in [0, 1] for l in ["p", None]])
    yield con
    con.close()


@pytest.fixture
def axes(monkeypatch):
    """axes of the charts that have been shown"""
    shown = []
    monkeypatch.setattr(plt, "show", lambda: shown.append(plt.gca()))
    yield shown
    plt.close("all")


def test_draw_without_variables(con, axes):
    lp.draw(con, ["x"], ["max(y)"])
    [ax] = axes
    [line] = ax.lines
    assert line.get_xydata().tolist() == [[1, 11], [2, 21]]


def test_draw_charts_and_plots(con, axes):
    lp.draw(con, ["x"], ["y", "y*2"], chart_vars=["k", "ys"],
            chart_attrs={"title": "k={k} {ys[0]}"},
            plot_attrs={"label": "{l}", "color": lambda dic, _: "r" if dic["l"] else "b"},
            k=[0, 1], l=["p", None])
    assert [ax.get_title() for ax in axes] == ["k=0 y", "k=0 y*2", "k=1 y", "k=1 y*2"]
    assert [(ln.get_label(), ln.get_color()) for ln in axes[0].lines] == [("p", "r"), ("None", "b")]
    # null is also matched
    assert axes[3].lines[1].get_xydata().tolist() == [[1, 22], [2, 42]]


def test_draw_passes_attrs(con, axes, tmp_path):
    lp.draw(con, ["x"], ["y"],
            chart_attrs={"subplots": {"figsize": (3, 2)},
                         "xlabel": {"xlabel": "X", "fontsize": 9},
                         "ylabel": "Y",
                         "xscale": "log",
                         "ylim": lp.calc_ylim,
                         "axhline": {"y": 5, "label": "five"},
                         "legend": True,
                         "savefig": lambda dic, data: str(tmp_path / "a.png")},
            plot_attrs={"label": "a"})
    [ax] = axes
    assert ax.figure.get_size_inches().tolist() == [3, 2]
    assert (ax.get_xlabel(), ax.xaxis.label.get_fontsize()) == ("X", 9)
    assert (ax.get_ylabel(), ax.yaxis.label.get_fontsize()) == ("Y", 16)
    assert ax.get_xscale() == "log"
    assert ax.get_ylim()[0] == 0
    assert [t.get_text() for t in ax.get_legend().get_texts()] == ["a", "five"]
    assert (tmp_path / "a.png").exists()


def test_draw_other_method_and_table(con, axes):
    con.execute("create table b as select * from a")
    lp.draw(con, ["x"], ["avg(y)"], table="b", plot_method="errorbar",
            query="select {x},{y},1 from {table} group by {x}", k=[0])
    assert len(axes[0].containers) == 1


def test_unknown_chart_var(con):
    with pytest.raises(ValueError):
        lp.draw(con, ["x"], ["y"], chart_vars=["typo"], k=[0])


def draw_gnuplot(con, tmp_path):
    lp.draw_gnuplot(con, ["x"], ["y"], chart_vars=["k"],
                    chart_attrs={"terminal": "svg",
                                 "output": '"%s/{k}.svg"' % tmp_path,
                                 "title": '"k={k}"',
                                 "grid": True,
                                 "key": None,
                                 "arrow": ["from 1,1 to 2,2", "from 1,2 to 2,1"]},
                    plot_attrs={"with": "linespoints", "title": '"{l}"'},
                    save_gpl=str(tmp_path / "{k}.gpl"),
                    k=[0, 1], l=["p", "nothing", None])


def test_draw_gnuplot_script(con, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(subprocess, "run", lambda *args, **kw: None)
    draw_gnuplot(con, tmp_path)
    assert (tmp_path / "1.gpl").read_text() == f"""\
$data0 << END_OF_DATA
1 11
2 21
END_OF_DATA
$data1 << END_OF_DATA
1 11
2 21
END_OF_DATA
set terminal svg
set output "{tmp_path}/1.svg"
set title "k=1"
set grid
set arrow from 1,1 to 2,2
set arrow from 1,2 to 2,1
plot $data0 with linespoints title "p", $data1 with linespoints title "None"
"""
    assert "no data" in capsys.readouterr().err


@pytest.mark.skipif(shutil.which("gnuplot") is None, reason="gnuplot is not installed")
def test_draw_gnuplot_run(con, tmp_path):
    draw_gnuplot(con, tmp_path)
    for k in [0, 1]:
        assert "</svg>" in (tmp_path / f"{k}.svg").read_text()


def test_old_import_is_same_module():
    import lots_plots
    assert lots_plots is lp


def test_confidence_interval(con, axes):
    # 95% interval of 1,2,3,4,5 is 3 +- 2.776 * sqrt(2.5 / 5)
    con.execute("create table c as select 0 as x, value as v from json_each('[1,2,3,4,5]')")
    lp.draw(con, ["x"], ["cimin(v,0.05)", "ciavg(v,0.05)", "cimax(v,0.05)"], table="c")
    vals = [ln.get_ydata()[0] for ln in axes[0].lines]
    assert vals == pytest.approx([3 - 1.9632, 3, 3 + 1.9632], abs=1e-3)


def test_draw_while_reading_the_same_connection(con, axes):
    """aggregates must not be registered again while a query is active"""
    for k, in con.execute("select distinct k from a"):
        lp.draw(con, ["x"], ["cimax(y,0.05)"], k=[k])
    assert len(axes) == 2


def test_confidence_interval_of_small_and_large_groups(con):
    lp.add_aggregates(con)
    q = "select cimin(value,0.05), ciavg(value,0.05), cimax(value,0.05) from json_each(?)"
    assert lp.sql(con, q, "[]") == [(None, None, None)]
    assert lp.sql(con, q, "[7]") == [(None, 7, None)]
    # t = 1.96234 for 999 degrees of freedom; the standard error is 1/sqrt(999)
    [vals] = lp.sql(con, q, str([-1, 1] * 500))
    dm = 1.96234 / 999 ** 0.5
    assert vals == pytest.approx((-dm, 0, dm), abs=1e-5)


def test_errorbar_with_null(con, axes):
    con.execute("create table d as select 1 as x, 5 as v union all select 2, 7 union all select 2, 9")
    lp.draw(con, ["x"], ["avg(v)"], table="d", plot_method="errorbar",
            query="select {x},{y},cimax(v,0.05)-avg(v) from {table} group by {x}",
            chart_attrs={"ylim": lp.calc_ylim})
    assert axes[0].get_ylim()[1] == pytest.approx(8.8)
