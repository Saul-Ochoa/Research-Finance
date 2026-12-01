"""One namespace for the notebook, the scripts and the tests (G-01, v3.8): everything the former lib cell
defined, plus its imports. The code lives in the modules; this file only re-exports it.

    from src.lib import *          # notebook
    import src.lib as lib          # scripts and tests: vars(lib)["walk_forward"]
"""
import warnings  # noqa: F401

import numpy as np  # noqa: F401
import pandas as pd  # noqa: F401
from arch import arch_model  # noqa: F401
from arch.univariate import ARX, EGARCH, ConstantMean, Normal, StudentsT, ZeroMean  # noqa: F401
from scipy import stats  # noqa: F401
from scipy.optimize import least_squares  # noqa: F401
from scipy.stats import chi2, norm  # noqa: F401
from statsmodels.stats.multitest import multipletests  # noqa: F401

from .data import *  # noqa: F401,F403
from .models import *  # noqa: F401,F403
from .simulate import *  # noqa: F401,F403
from .evaluate import *  # noqa: F401,F403
from .synthetic import *  # noqa: F401,F403
from .walkforward import *  # noqa: F401,F403
from .gate import *  # noqa: F401,F403
from .synthetic import _chequear_calendario_sintetico  # noqa: F401
from .models import _abs_ret_por_minuto, _ajustar_decaimiento, _arch_kw, _spec  # noqa: F401
from .evaluate import _fila_tests, _frac_dias_rechazo  # noqa: F401
