"""Profilo di calcolo configurabile.

Ogni taratura salva uno *snapshot* del profilo usato, così il risultato
resta riproducibile anche se il profilo viene modificato in seguito.
"""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class AcceptanceCriteria(BaseModel):
    """Criteri di accettazione (regola decisionale ILAC-G8 configurabile)."""

    decision_rule: Literal["none", "simple", "guard_band"] = Field(
        "guard_band",
        description=(
            "none: nessuna dichiarazione di conformità; "
            "simple: |E| <= EMT; guard_band: |E| + U <= EMT"
        ),
    )
    mpe_source: Literal["oiml_r76", "custom_absolute", "custom_relative"] = "oiml_r76"
    mpe_multiplier: float = Field(
        1.0, gt=0, description="1 = verifica prima, 2 = verifica in servizio (OIML R76)"
    )
    custom_mpe_value: float | None = Field(
        None, description="EMT assoluto (unità strumento) o relativo (frazione del carico)"
    )
    check_repeatability: bool = True
    check_eccentricity: bool = True


class CalculationProfile(BaseModel):
    """Parametri del metodo. Default: EURAMET cg-18 v4.0 (2015)."""

    code: str = "CG18-DEFAULT"
    method: str = "EURAMET cg-18 v4.0"

    # --- Modello di incertezza -------------------------------------------------
    uncertainty_model: Literal["euramet_cg18", "scaleman"] = Field(
        "euramet_cg18",
        description=(
            "euramet_cg18: cg-18 §7 (eccentricità relativa al carico di prova di eccentricità); "
            "scaleman: u_C² = (Σu_i)² + u_r² + d0²/12 + dI²/12 + I²·ΔEcc_max²/(12·L²) + mpe²/3 "
            "+ mpe²·L²/(48·m_N²), con mpe = Σ EMT OIML R111 delle masse e L = nominale del carico"
        ),
    )

    # --- Fattore di copertura -------------------------------------------------
    k_mode: Literal["fixed", "welch_satterthwaite"] = "welch_satterthwaite"
    k_fixed: float = Field(2.0, gt=0)
    confidence_level: float = 0.9545

    # --- Contributi dell'indicazione -----------------------------------------
    include_zero_rounding: bool = True
    repeatability_model: Literal["absolute", "relative"] = "absolute"

    # --- Contributi del riferimento ------------------------------------------
    mass_uncertainty_combination: Literal["linear", "rss"] = Field(
        "linear",
        description="linear: masse tarate dallo stesso laboratorio (correlate, cg-18 7.1.2.1)",
    )
    apply_mass_corrections: bool = Field(
        True, description="True: usa valore convenzionale (nominale + correzione)"
    )
    buoyancy_relative_uncertainty: float = Field(
        0.0, ge=0, description="u_rel(δm_B), es. 1e-6 per strumento regolato in loco"
    )
    drift_factor: float = Field(
        0.0, ge=0, description="D = drift_factor · U_cert; u(δm_D) = D/√3"
    )

    # --- Approssimazione dell'incertezza sul campo di misura -----------------
    fit_uncertainty_function: bool = True

    acceptance: AcceptanceCriteria = AcceptanceCriteria()
    decimals: int = Field(6, ge=0, le=12)
