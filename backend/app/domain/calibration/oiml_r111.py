"""Errori massimi permessi (EMT, ±δm) delle masse campione — OIML R111-1:2004, tabella 1.

Valori in mg. ``None`` = classe non prevista per quel valore nominale.
"""
from __future__ import annotations

CLASSES = ("E1", "E2", "F1", "F2", "M1", "M12", "M2", "M23", "M3")

_T = None
# valore nominale [kg]: (E1, E2, F1, F2, M1, M1-2, M2, M2-3, M3) in mg
_TABLE: dict[float, tuple[float | None, ...]] = {
    5000:   (_T, _T, 25000, 80000, 250000, 500000, 800000, 1600000, 2500000),
    2000:   (_T, _T, 10000, 30000, 100000, 200000, 300000, 600000, 1000000),
    1000:   (_T, 1600, 5000, 16000, 50000, 100000, 160000, 300000, 500000),
    500:    (_T, 800, 2500, 8000, 25000, 50000, 80000, 160000, 250000),
    200:    (_T, 300, 1000, 3000, 10000, 20000, 30000, 60000, 100000),
    100:    (_T, 160, 500, 1600, 5000, 10000, 16000, 30000, 50000),
    50:     (25, 80, 250, 800, 2500, 5000, 8000, 16000, 25000),
    20:     (10, 30, 100, 300, 1000, _T, 3000, _T, 10000),
    10:     (5, 16, 50, 160, 500, _T, 1600, _T, 5000),
    5:      (2.5, 8, 25, 80, 250, _T, 800, _T, 2500),
    2:      (1.0, 3.0, 10, 30, 100, _T, 300, _T, 1000),
    1:      (0.5, 1.6, 5, 16, 50, _T, 160, _T, 500),
    0.5:    (0.25, 0.8, 2.5, 8, 25, _T, 80, _T, 250),
    0.2:    (0.10, 0.3, 1.0, 3, 10, _T, 30, _T, 100),
    0.1:    (0.05, 0.16, 0.5, 1.6, 5, _T, 16, _T, 50),
    0.05:   (0.03, 0.10, 0.3, 1.0, 3, _T, 10, _T, 30),
    0.02:   (0.025, 0.08, 0.25, 0.8, 2.5, _T, 8, _T, 25),
    0.01:   (0.020, 0.06, 0.20, 0.6, 2, _T, 6, _T, 20),
    0.005:  (0.016, 0.05, 0.16, 0.5, 1.6, _T, 5, _T, 16),
    0.002:  (0.012, 0.04, 0.12, 0.4, 1.2, _T, 4, _T, 12),
    0.001:  (0.010, 0.03, 0.10, 0.3, 1.0, _T, 3, _T, 10),
    5e-4:   (0.008, 0.025, 0.08, 0.25, 0.8, _T, 2.5, _T, _T),
    2e-4:   (0.006, 0.020, 0.06, 0.20, 0.6, _T, 2.0, _T, _T),
    1e-4:   (0.005, 0.016, 0.05, 0.16, 0.5, _T, 1.6, _T, _T),
    5e-5:   (0.004, 0.012, 0.04, 0.12, 0.4, _T, _T, _T, _T),
    2e-5:   (0.003, 0.010, 0.03, 0.10, 0.3, _T, _T, _T, _T),
    1e-5:   (0.003, 0.008, 0.025, 0.08, 0.25, _T, _T, _T, _T),
    5e-6:   (0.003, 0.006, 0.020, 0.06, 0.20, _T, _T, _T, _T),
    2e-6:   (0.003, 0.006, 0.020, 0.06, 0.20, _T, _T, _T, _T),
    1e-6:   (0.003, 0.006, 0.020, 0.06, 0.20, _T, _T, _T, _T),
}
_NOMINALS = sorted(_TABLE)
UNIT_IN_KG = {"mg": 1e-6, "g": 1e-3, "kg": 1.0, "t": 1000.0}


def oiml_r111_mpe(nominal: float, unit: str, accuracy_class: str) -> tuple[float, list[str]]:
    """EMT della massa nella stessa unità del valore nominale, con eventuali avvisi.

    Scelte cautelative: un nominale non previsto dalla tabella usa il nominale standard
    immediatamente superiore; una classe non prevista per quel nominale usa la prima
    classe meno accurata disponibile.
    """
    if accuracy_class not in CLASSES:
        raise ValueError(f"Classe OIML R111 non valida: {accuracy_class}")
    warnings: list[str] = []
    kg = nominal * UNIT_IN_KG[unit]
    key = next((n for n in _NOMINALS if abs(n - kg) <= n * 1e-9), None)
    if key is None:
        key = next((n for n in _NOMINALS if n >= kg), _NOMINALS[-1])
        warnings.append(f"Nominale {nominal} {unit} non previsto da OIML R111: usato l'EMT del nominale {key} kg")
    row = _TABLE[key]
    idx = CLASSES.index(accuracy_class)
    for i in range(idx, len(CLASSES)):
        if row[i] is not None:
            if i != idx:
                warnings.append(f"Classe {accuracy_class} non prevista per {key} kg: usato l'EMT della classe {CLASSES[i]}")
            mpe_kg = row[i] * 1e-6
            return mpe_kg / UNIT_IN_KG[unit], warnings
    raise ValueError(f"EMT non disponibile per {nominal} {unit} classe {accuracy_class}")
