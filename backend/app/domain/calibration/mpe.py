"""Errori massimi tollerati (EMT / MPE) secondo OIML R76-1, tabella 6 (verifica prima)."""
from __future__ import annotations

from .model import AccuracyClass

# Per ogni classe: limiti superiori del carico espresso in n = m/e e relativo EMT in e.
_OIML_R76_TABLE: dict[str, list[tuple[float, float]]] = {
    "I": [(50_000, 0.5), (200_000, 1.0), (float("inf"), 1.5)],
    "II": [(5_000, 0.5), (20_000, 1.0), (float("inf"), 1.5)],
    "III": [(500, 0.5), (2_000, 1.0), (float("inf"), 1.5)],
    "IIII": [(50, 0.5), (200, 1.0), (float("inf"), 1.5)],
}


def oiml_r76_mpe(load: float, e: float, accuracy_class: AccuracyClass, multiplier: float = 1.0) -> float:
    """EMT assoluto per il carico ``load``. ``multiplier=2`` per strumenti in servizio."""
    if e <= 0:
        raise ValueError("e deve essere > 0")
    table = _OIML_R76_TABLE.get(accuracy_class)
    if table is None:
        raise ValueError(f"Classe di precisione non supportata: {accuracy_class}")
    n = abs(load) / e
    for upper, mpe_in_e in table:
        if n <= upper:
            return mpe_in_e * e * multiplier
    raise AssertionError("unreachable")
