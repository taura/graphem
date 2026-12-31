# graphem
a small toolkit to run lots of experiments, graph them, and make a document including them

# Install

```
pip install git+https://github.com/taura/graphem.git
```

or, in a clone of this repository, `pip install .` (`pip install -e .` if you want to modify it).

* This installs commands `txt2sql`, `csv2sql`, `xlsx2sql`, and `xml2sql`, and a python library `graphem.lots_plots`.
* `xlsx2sql` needs openpyxl. Add the `xlsx` extra to install it too (e.g., `pip install '.[xlsx]'`).
* matplotlib is installed together. If you want to draw with gnuplot, install the `gnuplot` command separately (e.g., `apt install gnuplot`).

# Quick start

```
txt2sql a.sqlite --table result --drop \
  --exp 'x=(?P<x>\d+)' \
  --row 'running time: (?P<runtime>.*) sec' \
  logs/*.txt
```

```
import sqlite3
from graphem import lots_plots as lp
con = sqlite3.connect("a.sqlite")
lp.draw(con, xs=["x"], ys=["avg(runtime)"], table="result")
```

`lp.draw_gnuplot` takes the same arguments and draws with gnuplot. `import lots_plots as lp` also works.

# Tools

* a2sql --- tools to convert anything (esp. texts) into sqlite3 database (txt2sql, csv2sql, xlsx2sql, xml2sql)
* lots_plots --- a python library to draw lots of graphs with matplotlib or gnuplot
* make_tex --- a Makefile to do everything to generate a tex file (generate graphs to include, convert images to pdf, etc.)

See README.md in respective directories

# Demos

see xdemo/README.md

# Development

The python sources are under src/graphem/. a2sql/bin/ and lots_plots/lib/ only have symlinks to them, so they can still be used without installing.

```
pip install -e '.[test]'
pytest
```

# License

MIT. See [LICENSE](LICENSE). It does not cover xdemo/03_make_tex/classes/jlisting.sty, which was written by someone else.
