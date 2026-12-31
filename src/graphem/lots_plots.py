"""lots_plots --- draw lots of graphs from an sqlite3 database

draw()         : draw with matplotlib
draw_gnuplot() : draw with gnuplot

Both take the same arguments to say what to draw.

    con = sqlite3.connect("a.sqlite")
    draw(con, xs=["n"], ys=["avg(t)"],
         chart_vars=["host"],
         host=distinct(con, "host"),
         lang=distinct(con, "lang"))

makes a chart for each host, and a line for each lang in it.  They differ
in chart_attrs and plot_attrs, which say how to draw it.  They are not
translated between the two; they are passed as they are to matplotlib or
gnuplot.  See each function for details.

sql aggregates cimin(x, 0.05) and cimax(x, 0.05) give the 95% confidence
interval of the average of x (see add_aggregates).
"""
import itertools
import math
import sqlite3
import subprocess
import sys
import traceback

def _Es(s):
    sys.stderr.write(s)
    sys.stderr.flush()

# ---------------- common part (what to draw) ----------------

def sql(con, q, *vals):
    """list of rows"""
    return list(con.execute(q, vals))

def sql1(con, q, *vals):
    """list of values, for a query of a single column"""
    return [x for x, in con.execute(q, vals)]

def distinct(con, x, table="a"):
    """list of distinct values of a column (or an expression)"""
    return sql1(con, f"select distinct {x} from {table} order by {x}")

def fill_placeholder(src, dic, data):
    """
    string   -> replace {var} in it (write {{ and }} for { and })
    function -> call it with (dic, data)
    dict     -> do the above for each value
    others   -> as they are
    """
    if type(src) is type(""):
        return src.format(**dic)
    elif type(src) is type(lambda x: x):
        return src(dic, data)
    elif type(src) is type({}):
        return {k : fill_placeholder(v, dic, data) for k, v in src.items()}
    else:
        return src

def add_aggregates(con):
    """
    make cimin(x, sl), cimax(x, sl), and ciavg(x, sl) available in con.
    [cimin, cimax] is the confidence interval of the average of x with
    significance level sl (e.g., 0.05), and ciavg is the average.
    cimin and cimax are null for a group of a single row.
    draw and draw_gnuplot call this, so you need this only when you use
    them in your own queries
    """
    for name, cls in [("cimin", cimin), ("cimax", cimax), ("ciavg", ciavg)]:
        try:
            con.execute(f"select {name}(1, 0.05) where 0").close()
        except sqlite3.OperationalError: # not there yet
            con.create_aggregate(name, 2, cls)

def _bindings(kvs):
    """all combinations of values; {"a" : [1,2], "b" : [3]} -> {a:1,b:3}, {a:2,b:3}"""
    for vals in itertools.product(*kvs.values()):
        yield dict(zip(kvs.keys(), vals))

def _get_columns(con, query, table, x, y, conditions):
    """run a query for a single plot. return (dic, columns)"""
    # "is" is the same as "=", except that it also works for null
    where = " and ".join(f"{var} is :v{i}" for i, var in enumerate(conditions))
    dic = dict(conditions)
    dic.update({"x" : x, "y" : y, "table" : table, "where" : where or "1"})
    vals = {f"v{i}" : val for i, val in enumerate(conditions.values())}
    rows = list(con.execute(fill_placeholder(query, dic, []), vals))
    columns = [list(col) for col in zip(*rows)] if rows else [[], []]
    return dic, columns

def _gen_charts(con, xs, ys, chart_vars, query, table, variables):
    """
    generate (dic, plots) for each chart, where plots is a list of
    (dic, columns), one for each plot in the chart
    """
    add_aggregates(con)
    chart_vars = chart_vars or []
    for var in chart_vars:
        if var not in variables and var not in ["xs", "ys"]:
            raise ValueError(f"{var} in chart_vars is not given its values")
    chart_kvs = {k : v for k, v in variables.items() if k in chart_vars}
    plot_kvs = {k : v for k, v in variables.items() if k not in chart_vars}
    xss = [[x] for x in xs] if "xs" in chart_vars else [xs]
    yss = [[y] for y in ys] if "ys" in chart_vars else [ys]
    for chart_binding in _bindings(chart_kvs):
        for c_xs, c_ys in itertools.product(xss, yss):
            plots = [_get_columns(con, query, table, x, y,
                                  {**chart_binding, **plot_binding})
                     for plot_binding in _bindings(plot_kvs)
                     for x in c_xs
                     for y in c_ys]
            yield {**chart_binding, "xs" : c_xs, "ys" : c_ys}, plots

DEFAULT_QUERY = "select {x},{y} from {table} where {where} group by {x} order by {x}"

# ---------------- matplotlib ----------------

def _call(obj, name, val):
    """
    apply an attribute to a matplotlib Axes, by obj.set_name or obj.name
    """
    if val is None:
        return
    setter = getattr(obj, "set_" + name, None)
    if type(val) is type({}):
        (setter or getattr(obj, name))(**val)
    elif setter:
        setter(val)
    elif val is True or (name == "legend" and val):
        getattr(obj, name)()
    elif val:
        getattr(obj, name)(val)

def _none_to_nan(column):
    """make null in a column of numbers nan, as some methods do not accept None"""
    if any(type(val) is type("") for val in column):
        return column
    return [math.nan if val is None else val for val in column]

def draw(con, xs, ys,
         chart_vars=None,
         chart_attrs=None,
         plot_attrs=None,
         query=DEFAULT_QUERY,
         table="a",
         plot_method="plot",
         **variables):
    """
    draw charts with matplotlib

    con         : sqlite3 connection
    xs, ys      : lists of sql expressions for x-axis and y-axis
    variables   : var=[val, val, ...]. there will be a plot for each
                  combination of values, and it shows rows satisfying
                  var = val.  var is a column of the table
    chart_vars  : list of variables for which separate charts are made.
                  it may have "xs" and "ys", too
    query       : sql query, in which {x}, {y}, {table}, and {where} are
                  replaced
    table       : table name
    chart_attrs : dictionary of attributes of a chart (see below)
    plot_attrs  : dictionary of keyword arguments passed to ax.plot
                  (e.g., label, color, marker, linestyle)
    plot_method : a method of ax used instead of "plot" (e.g., "scatter",
                  "bar"). columns of the query are its positional
                  arguments, so "errorbar" works with a query of three columns

    Each k : v in chart_attrs is a call to ax.set_k (or ax.k if there is
    no such method).  v is a dictionary of keyword arguments or a single
    argument.  True means no arguments. None (and False when it is ax.k)
    means not to call it. They are called in the order in the dictionary.

        "xlabel" : "n"                    ax.set_xlabel("n")
        "xlabel" : {"xlabel" : "n", "fontsize" : 20}
                                          ax.set_xlabel(xlabel="n", fontsize=20)
        "xscale" : "log"                  ax.set_xscale("log")
        "ylim" : {"bottom" : 0}           ax.set_ylim(bottom=0)
        "legend" : True                   ax.legend()
        "axhline" : {"y" : 1, "ls" : ":"} ax.axhline(y=1, ls=":")

    The following are exceptions.

        "subplots" : arguments to plt.subplots (e.g., {"figsize" : (8,4)})
        "savefig"  : filename or keyword arguments of fig.savefig
        "show"     : whether plt.show() is called (default : True)

    A value in chart_attrs and plot_attrs may be a string having {var}, or
    a function taking (dic, data), where dic is a dictionary of variables.
    dic has xs and ys (lists) for chart_attrs, and x and y for plot_attrs.
    data is a list of (xvals, yvals, label) of plots in the chart
    (an empty list for plot_attrs).
    """
    import matplotlib.pyplot as plt
    for dic, plots in _gen_charts(con, xs, ys, chart_vars, query, table, variables):
        attrs = dict(chart_attrs or {})
        plots = [([_none_to_nan(col) for col in columns],
                  fill_placeholder(plot_attrs or {}, plot_dic, []))
                 for plot_dic, columns in plots]
        data = [(*columns, kw.get("label", "")) for columns, kw in plots]
        fig, ax = plt.subplots(**fill_placeholder(attrs.pop("subplots", {}), dic, data))
        savefig = fill_placeholder(attrs.pop("savefig", None), dic, data)
        show = attrs.pop("show", True)
        # default looks. chart_attrs can override them
        ax.xaxis.label.set_fontsize(16)
        ax.yaxis.label.set_fontsize(16)
        ax.tick_params(axis="both", labelsize=12)
        for columns, kw in plots:
            getattr(ax, plot_method)(*columns, **kw)
        for name, val in attrs.items():
            _call(ax, name, fill_placeholder(val, dic, data))
        if type(savefig) is type({}):
            fig.savefig(**savefig)
        elif savefig:
            fig.savefig(savefig)
        if show:
            plt.show()
        elif savefig:
            plt.close(fig)

def calc_ylim(dic, data):
    """for "ylim" of draw. from zero to slightly above the maximum"""
    M = max([y for row in data for y in row[1] if y == y], default=0) # skip nan
    return {"bottom" : 0, "top" : M * 1.1}

# ---------------- gnuplot ----------------

def _gnuplot_value(val):
    """a value in gnuplot's data"""
    if val is None:
        return "NaN"
    elif type(val) is type(""):
        return '"%s"' % val.replace('"', "'").replace("\n", " ")
    else:
        return str(val)

def _gnuplot_options(name, val, dic, data):
    """
    list of options, each of which is either "name val" or "name"
    """
    if type(val) is type([]):
        return [o for v in val for o in _gnuplot_options(name, v, dic, data)]
    val = fill_placeholder(val, dic, data)
    if val is None or val is False:
        return []
    elif val is True:
        return [name]
    else:
        return [f"{name} {val}"]

def draw_gnuplot(con, xs, ys,
                 chart_vars=None,
                 chart_attrs=None,
                 plot_attrs=None,
                 query=DEFAULT_QUERY,
                 table="a",
                 plot_method="plot",
                 save_gpl=None,
                 **variables):
    """
    draw charts with gnuplot

    Arguments are the same as draw, except for the following.

    chart_attrs : each k : v becomes a line "set k v"
    plot_attrs  : each k : v becomes "k v" following the data in the plot
                  command
    plot_method : "plot" or "splot"
    save_gpl    : filename to save what is passed to gnuplot
                  (may have {var} in it)

    v is written as it is, so strings in gnuplot need quotes in v.

        chart_attrs={"terminal" : "png",
                     "output"   : '"{host}.png"',
                     "xlabel"   : '"n" font ",20"',
                     "logscale" : "x",
                     "yrange"   : "[0:]"}
        plot_attrs={"with"  : "linespoints",
                    "title" : '"{lang}"'}

    v may be True ("set k" or "k"), None or False (nothing), or a list to
    write it many times (e.g., "arrow" : ["from 0,0 to 1,1", ...]).
    Without "terminal", gnuplot shows the chart in a window.
    """
    for dic, plots in _gen_charts(con, xs, ys, chart_vars, query, table, variables):
        blocks = []
        items = []
        data = []
        for plot_dic, columns in plots:
            if len(columns[0]) == 0:
                _Es(f"warning: no data for {plot_dic} (skipped)\n")
                continue
            name = f"$data{len(items)}"
            rows = [" ".join(map(_gnuplot_value, row)) for row in zip(*columns)]
            blocks.extend([f"{name} << END_OF_DATA", *rows, "END_OF_DATA"])
            options = [o for k, v in (plot_attrs or {}).items()
                       for o in _gnuplot_options(k, v, plot_dic, [])]
            items.append(" ".join([name] + options))
            data.append((*columns, ""))
        if len(items) == 0:
            _Es(f"warning: no data for chart {dic} (skipped)\n")
            continue
        settings = ["set " + o for k, v in (chart_attrs or {}).items()
                    for o in _gnuplot_options(k, v, dic, data)]
        script = "\n".join(blocks + settings
                           + [f"{plot_method} " + ", ".join(items)]) + "\n"
        if save_gpl is not None:
            with open(fill_placeholder(save_gpl, dic, data), "w") as wp:
                wp.write(script)
        subprocess.run(["gnuplot", "-persist", "-"], input=script,
                       universal_newlines=True, check=True)

# ---------------- confidence intervals (sql aggregates) ----------------

class confidence_interval:
    """
    this class is a base to extend sqlite3 with cimin/cimax aggregates
    """
    def _f(self, t, nu):
        # use lgamma, as gamma overflows for large nu
        A = math.exp(math.lgamma((nu + 1) * 0.5) - math.lgamma(nu * 0.5))
        B = math.sqrt(nu * math.pi)
        C = math.pow(1 + t * t / nu, -(nu + 1) * 0.5)
        return (A * C) / B 

    def _rk_step(self, f, t, dt):
        k1 = f(t)
        k2 = f(t + dt * 0.5)
        k3 = f(t + dt * 0.5)
        k4 = f(t + dt)
        dy = dt / 6.0 * (k1 + 2.0*k2 + 2.0*k3 + k4)
        return dy

    def _find_x(self, f, a, dt, J):
        """
        return x s.t. int_a^x f(t)dt = J
        
        """
        # print "find_x(f, %f, %f, %f)" % (a, dt, J)
        t = a
        I = 0.0
        while 1:
            dI = self._rk_step(f, t, dt)
            if I + dI < J:
                I += dI
                t += dt
            elif dt < 1.0E-6:
                return t
            else:
                return self._find_x(f, t, dt * 0.1, J - I)

    def _t_table(self, freedom, significance_level):
        """
        freedom : int 
        significance_level : float : 0.05, 0.01, etc.

        find a such that 
        int_{-a}^a f(t, freedom) dt = 1 - significance_level
        """
        g = lambda t: self._f(t, freedom)
        return self._find_x(g, 0.0, 0.01, (1 - significance_level) * 0.5)

    def _confidence_interval(self, X, significance_level):
        """
        return (mu, dm) s.t.  m +/- dm is the confidence interval
        of the average of probability density from which X was drawn,
        with the specified significance level 
        """
        n = len(X)
        # nan becomes null in sqlite
        if n == 0:
            return (math.nan, math.nan)
        # empirical average
        mu = sum(X) / float(n)
        if n == 1:
            # the interval is not defined
            return (mu, math.nan)
        # unbiased variance
        U = math.sqrt(sum([ (x - mu) * (x - mu) for x in X ]) / float(n - 1))
        t = self._t_table(n - 1, significance_level)
        dm = t * U / math.sqrt(n)
        return (mu, dm)

    def __init__(self):
        self.X = []
        self.significance_level = 0.05

    def step(self, value, sl):
        self.significance_level = sl
        self.X.append(value)

    def finalize(self):
        try:
            return self._finalize_()
        except Exception:
            #sys.stderr.write("Exception %s\n" % (e.args,))
            traceback.print_exc()
            raise

def remove_outliner(X):
    return X
    n = len(X)
    Y = X[:]
    while len(Y) > 0.5 * n:
        try:
            s = sum(Y)
        except TypeError:
            print(Y)
            raise
        m = sum(Y) / float(len(Y))
        Z = [ y for y in Y if abs((y - m) / m) < 1.0 ]
        if len(Z) == len(Y):
            break
        Y = Z
    else:
        print("warning: too many outliers %s -> %s" % (X, Y))
    return Y
        
class cimax(confidence_interval):
    def _finalize_(self):
        X = remove_outliner(self.X)
        mu,dm = self._confidence_interval(X, self.significance_level)
        return mu + dm

class cimin(confidence_interval):
    def _finalize_(self):
        X = remove_outliner(self.X)
        mu,dm = self._confidence_interval(X, self.significance_level)
        return mu - dm

class ciavg(confidence_interval):
    def _finalize_(self):
        X = remove_outliner(self.X)
        mu,dm = self._confidence_interval(X, self.significance_level)
        return mu
