"""Fattore di copertura k per p = 95,45 % (GUM, tabella G.2)."""
from __future__ import annotations

import math

# gradi di libertà -> t_p(ν) per p = 95,45 %
_T_TABLE: list[tuple[float, float]] = [
    (1, 13.97), (2, 4.53), (3, 3.31), (4, 2.87), (5, 2.65), (6, 2.52), (7, 2.43),
    (8, 2.37), (9, 2.32), (10, 2.28), (11, 2.25), (12, 2.23), (13, 2.21), (14, 2.20),
    (15, 2.18), (16, 2.17), (17, 2.16), (18, 2.15), (19, 2.14), (20, 2.13),
    (25, 2.11), (30, 2.09), (35, 2.07), (40, 2.06), (45, 2.06), (50, 2.05),
    (100, 2.025),
]


def coverage_factor(nu_eff: float) -> float:
    """Restituisce k per ν_eff, arrotondando ν per difetto (scelta cautelativa)."""
    if math.isinf(nu_eff) or nu_eff > 100:
        return 2.0
    if nu_eff < 1:
        nu_eff = 1
    k = _T_TABLE[0][1]
    for nu, t in _T_TABLE:
        if nu <= nu_eff:
            k = t
        else:
            break
    return k


def welch_satterthwaite(u_combined: float, contributions: list[tuple[float, float]]) -> float:
    """ν_eff = u_c⁴ / Σ(u_i⁴/ν_i). ``contributions`` = [(u_i, ν_i)] con ν_i finiti."""
    denom = sum(u**4 / nu for u, nu in contributions if nu > 0 and u > 0)
    if denom == 0:
        return math.inf
    return u_combined**4 / denom
