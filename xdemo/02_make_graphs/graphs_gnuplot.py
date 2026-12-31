#!/usr/bin/env python3
"""
draw graphs with gnuplot

usage: graphs_gnuplot.py [a.sqlite [output_directory/]]
"""
import os
import sqlite3
import sys
import lots_plots as lp

db = sys.argv[1] if len(sys.argv) > 1 else "a.sqlite"
out_dir = sys.argv[2] if len(sys.argv) > 2 else "graphs/"
con = sqlite3.connect(db)
os.makedirs(out_dir, exist_ok=True)

terminal, ext = 'epslatex color size 11cm,6.5cm font "" 10', "tex"
# terminal, ext = "png", "png"
# terminal, ext = "pdf", "pdf"
# terminal, ext = "svg", "svg"

def output(name):
    return f'"{out_dir}{name}.{ext}"'

def mnk_vs_t_over_mnk():
    """ a simplest example:
          x-axis = M*N*K
          y-axis = T/(M*N*K)
    """
    lp.draw_gnuplot(con, xs=["M*N*K"], ys=["avg((T+0.0)/(M*N*K))"],
                    query="select {x},{y} from {table} where {where} group by M,N,K",
                    chart_attrs={"terminal" : terminal,
                                 "output" : output("mnk_vs_t_over_mnk"),
                                 "title" : '"MNK vs T/(MNK)"',
                                 "xlabel" : '"MNK"',
                                 "ylabel" : '"T/(MNK)"'},
                    plot_attrs={"with" : "points", "title" : '"results"'})

def m_vs_t_with_nk_plots():
    lp.draw_gnuplot(con, xs=["M"], ys=["avg(T)"],
                    chart_attrs={"terminal" : terminal,
                                 "output" : output("m_vs_t_with_nk_plots"),
                                 "title" : '"M vs T"',
                                 "xlabel" : '"M"',
                                 "ylabel" : '"T"'},
                    plot_attrs={"with" : "linespoints", "title" : '"N={N}, K={K}"'},
                    N=lp.distinct(con, "N"),
                    K=lp.distinct(con, "K"))

def m_vs_t_with_n_plots_k_graphs():
    lp.draw_gnuplot(con, xs=["M"], ys=["avg(T)"],
                    chart_vars=["K"],
                    chart_attrs={"terminal" : terminal,
                                 "output" : output("m_vs_t_with_n_plots_k_graphs_{K}"),
                                 "title" : '"M vs T with K={K}"',
                                 "xlabel" : '"M"',
                                 "ylabel" : '"T"'},
                    plot_attrs={"with" : "linespoints", "title" : '"N={N}, K={K}"'},
                    N=lp.distinct(con, "N"),
                    K=lp.distinct(con, "K"))

mnk_vs_t_over_mnk()
m_vs_t_with_nk_plots()
m_vs_t_with_n_plots_k_graphs()
