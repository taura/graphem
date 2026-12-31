"""Alias of graphem.lots_plots, so that `import lots_plots` keeps working."""
import sys

import graphem.lots_plots

sys.modules[__name__] = graphem.lots_plots
