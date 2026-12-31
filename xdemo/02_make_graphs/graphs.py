#!/usr/bin/env python3
"""draw graphs with matplotlib. see graphs_gnuplot.py for the same graphs with gnuplot"""
import os
import sqlite3
import lots_plots as lp

con = sqlite3.connect("a.sqlite")
os.makedirs("graphs", exist_ok=True)

def mnk_vs_t_over_mnk():
    """ a simplest example:
          x-axis = M*N*K
          y-axis = T/(M*N*K)
    """
    lp.draw(con, xs=["M*N*K"], ys=["avg((T+0.0)/(M*N*K))"],
            query="select {x},{y} from {table} where {where} group by M,N,K",
            chart_attrs={"title" : "MNK vs T/(MNK)",
                         "xlabel" : "MNK",
                         "ylabel" : "T/(MNK)",
                         "legend" : True,
                         "savefig" : "graphs/mnk_vs_t_over_mnk.svg"},
            plot_attrs={"label" : "results", "marker" : "+", "linestyle" : "none"})

def m_vs_t_with_nk_plots():
    lp.draw(con, xs=["M"], ys=["avg(T)"],
            chart_attrs={"title" : "M vs T",
                         "xlabel" : "M",
                         "ylabel" : "T",
                         "legend" : {"fontsize" : 6, "ncols" : 2},
                         "savefig" : "graphs/m_vs_t_with_nk_plots.svg"},
            plot_attrs={"label" : "N={N}, K={K}", "marker" : "o"},
            N=lp.distinct(con, "N"),
            K=lp.distinct(con, "K"))

def m_vs_t_with_n_plots_k_graphs():
    lp.draw(con, xs=["M"], ys=["avg(T)"],
            chart_vars=["K"],
            chart_attrs={"title" : "M vs T with K={K}",
                         "xlabel" : "M",
                         "ylabel" : "T",
                         "legend" : True,
                         "savefig" : "graphs/m_vs_t_with_n_plots_k_graphs_{K}.svg"},
            plot_attrs={"label" : "N={N}, K={K}", "marker" : "o"},
            N=lp.distinct(con, "N"),
            K=lp.distinct(con, "K"))

mnk_vs_t_over_mnk()
m_vs_t_with_nk_plots()
m_vs_t_with_n_plots_k_graphs()
