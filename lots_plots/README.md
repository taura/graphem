lots_plots
=====================

* This is a small Python library to draw lots of graphs, each with lots of curves, from data in an sqlite3 database with a single function call.
* You specify the x-axis and the y-axis just by sql expressions (e.g., column names).
* `draw` uses matplotlib and `draw_gnuplot` uses gnuplot.

A minimum example
=====================

```
import sqlite3
from graphem import lots_plots as lp
con = sqlite3.connect("a.sqlite")
lp.draw(con, xs=["M*N*K"], ys=["avg(T)"])
```

This runs `select M*N*K,avg(T) from a where 1 group by M*N*K order by M*N*K` and shows the result. The table name is `a` by default. Give `table="..."` to change it, or `query="..."` to change the entire query.

Drawing many curves within a single graph
=====================

```
lp.draw(con, xs=["M"], ys=["avg(T)"],
        plot_attrs={"label" : "N={N}, K={K}"},
        chart_attrs={"legend" : True},
        N=lp.distinct(con, "N"),
        K=lp.distinct(con, "K"))
```

draws a line for each combination of N and K. xs and ys may have many elements, too.

Drawing many graphs
=====================

Add `chart_vars=["K"]` to the above, and you have a graph for each K, with a line for each N in it. chart_vars may also have `"xs"` and `"ys"`.

Customizing graphs
=====================

chart_attrs and plot_attrs are passed to matplotlib or gnuplot as they are, so you can use whatever they support. They may have `{var}` in them (write `{{` and `}}` for `{` and `}`), or may be functions.

matplotlib: `"k" : v` in chart_attrs is `ax.set_k(v)` (or `ax.k(v)`), and plot_attrs are keyword arguments to `ax.plot`. Give a dictionary to pass keyword arguments.

```
lp.draw(con, xs=["M"], ys=["avg(T)"], chart_vars=["K"],
        chart_attrs={"title" : "K={K}",
                     "xlabel" : {"xlabel" : "M", "fontsize" : 20},
                     "yscale" : "log",
                     "grid" : True,
                     "legend" : {"loc" : "upper left"},
                     "savefig" : "{K}.svg"},
        plot_attrs={"label" : "N={N}", "marker" : "o"},
        N=lp.distinct(con, "N"), K=lp.distinct(con, "K"))
```

gnuplot: `"k" : v` in chart_attrs is `set k v`, and that in plot_attrs is `k v` in the plot command. Strings need quotes for gnuplot.

```
lp.draw_gnuplot(con, xs=["M"], ys=["avg(T)"], chart_vars=["K"],
                chart_attrs={"terminal" : "svg",
                             "output" : '"{K}.svg"',
                             "title" : '"K={K}"',
                             "xlabel" : '"M" font ",20"',
                             "logscale" : "y",
                             "grid" : True},
                plot_attrs={"with" : "linespoints", "title" : '"N={N}"'},
                N=lp.distinct(con, "N"), K=lp.distinct(con, "K"))
```

See `help(lp.draw)` and `help(lp.draw_gnuplot)` for details, and [graphs.py](../xdemo/02_make_graphs/graphs.py) and [graphs_gnuplot.py](../xdemo/02_make_graphs/graphs_gnuplot.py) for examples.

Seeing what is passed to gnuplot
=====================

Give `save_gpl="{K}.gpl"` to draw_gnuplot.

Confidence intervals
=====================

`cimin(x, 0.05)` and `cimax(x, 0.05)` in sql expressions give the lower and upper ends of the 95% confidence interval of the average of x. They are null for a group of a single row. For example,

```
lp.draw(con, xs=["M"], ys=["avg(T)"], chart_vars=["K"], plot_method="errorbar",
        query="""select {x},{y},(cimax(T,0.05)-cimin(T,0.05))/2
                 from {table} where {where} group by {x} order by {x}""",
        plot_attrs={"label" : "N={N}", "capsize" : 3},
        N=lp.distinct(con, "N"), K=lp.distinct(con, "K"))
```

draws error bars. Call `lp.add_aggregates(con)` to use them in queries you run by yourself.
