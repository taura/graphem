
# How to use this directory

```
./graphs_simple.py
```

will display lots of graphs on screen with minimum parameters (with matplotlib)

```
./graphs.py
```

will display lots of graphs on screen with a reasonable set of attributes (graph titles, plot titles, xlabels, ...), and save them as svg files under graphs/

```
./graphs_gnuplot.py
```

will generate the same graphs under graphs/ with gnuplot. It generates tex files (epslatex) by default. You can uncomment one of the lines near the beginning of the file

```
# terminal, ext = "png", "png"
# terminal, ext = "pdf", "pdf"
# terminal, ext = "svg", "svg"
```

to generate png, pdf, and svg files.

