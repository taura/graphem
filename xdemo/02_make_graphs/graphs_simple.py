#!/usr/bin/env python3
import sqlite3
import lots_plots as lp

con = sqlite3.connect("a.sqlite")
Ns = lp.distinct(con, "N")
Ks = lp.distinct(con, "K")

# a simplest example: x-axis = M*N*K, y-axis = T/(M*N*K)
lp.draw(con, xs=["M*N*K"], ys=["avg((T+0.0)/(M*N*K))"])

# a line for each combination of N and K
lp.draw(con, xs=["M"], ys=["avg(T)"], N=Ns, K=Ks)

# a graph for each K, and a line for each N in it
lp.draw(con, xs=["M"], ys=["avg(T)"], chart_vars=["K"], N=Ns, K=Ks)
