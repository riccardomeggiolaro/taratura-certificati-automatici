"""Motore di calcolo taratura NAWI secondo EURAMET cg-18 (parametrizzabile).

Riferimenti principali (cg-18 v4.0):
  * §5.2  errore di indicazione   E = I - m_ref
  * §7.1.1 incertezza dell'indicazione
        u²(I) = d0²/12 + dI²/12 + s² + u²(δI_ecc)
  * §7.1.1.4 eccentricità  u_rel(δI_ecc) = |ΔI_ecc,i|max / (2 · L_ecc · √3)
  * §7.1.2 incertezza del valore di riferimento
        u²(m_ref) = u²(δm_c) + u²(δm_B) + u²(δm_D)
  * §7.1.3 incertezza dell'errore  u²(E) = u²(I) + u²(m_ref)
  * §7.3  fattore di copertura (Welch-Satterthwaite, ν dalla sola ripetibilità)
  * §7.4.3 approssimazione  u²(E) ≈ α + β·I²

Il modulo è *puro*: nessun I/O, nessuna dipendenza da DB o framework.
"""
from __future__ import annotations

import math
import statistics

from .coverage import coverage_factor, welch_satterthwaite
from .model import (
    CalibrationInput,
    CalibrationResult,
    EccentricityInput,
    EccentricityResult,
    InstrumentSpec,
    PointResult,
    RepeatabilityInput,
    RepeatabilityResult,
)
from .mpe import oiml_r76_mpe
from .profile import CalculationProfile

ENGINE_VERSION = "1.0.0"
SQRT3 = math.sqrt(3)


class CalibrationCalculationError(ValueError):
    pass


class CalibrationEngine:
    def __init__(self, profile: CalculationProfile | None = None) -> None:
        self.profile = profile or CalculationProfile()

    # ------------------------------------------------------------------ EMT
    def mpe(self, load: float, instrument: InstrumentSpec) -> float | None:
        acc = self.profile.acceptance
        if acc.decision_rule == "none":
            return None
        if acc.mpe_source == "oiml_r76":
            if not instrument.accuracy_class:
                return None
            return oiml_r76_mpe(
                load, instrument.verification_interval, instrument.accuracy_class, acc.mpe_multiplier
            )
        if acc.custom_mpe_value is None:
            raise CalibrationCalculationError("custom_mpe_value richiesto per EMT personalizzato")
        if acc.mpe_source == "custom_absolute":
            return acc.custom_mpe_value * acc.mpe_multiplier
        return abs(load) * acc.custom_mpe_value * acc.mpe_multiplier

    def _conforms(self, error: float, expanded_u: float, mpe: float | None) -> bool | None:
        if mpe is None:
            return None
        if self.profile.acceptance.decision_rule == "simple":
            return abs(error) <= mpe
        return abs(error) + expanded_u <= mpe

    # ------------------------------------------------------------- singole prove
    def repeatability(self, data: RepeatabilityInput, instrument: InstrumentSpec) -> RepeatabilityResult:
        if len(data.indications) < 2:
            raise CalibrationCalculationError("La ripetibilità richiede almeno 2 indicazioni")
        s = statistics.stdev(data.indications)
        rng = max(data.indications) - min(data.indications)
        mpe = self.mpe(data.load, instrument)
        passed = None
        if mpe is not None and self.profile.acceptance.check_repeatability:
            # OIML R76 §3.6.1: la differenza tra i risultati non deve superare |EMT|
            passed = rng <= mpe
        return RepeatabilityResult(
            load=data.load, n=len(data.indications), mean=statistics.fmean(data.indications),
            std_dev=s, range=rng, mpe=mpe, passed=passed,
        )

    def eccentricity(self, data: EccentricityInput, instrument: InstrumentSpec) -> EccentricityResult:
        if not data.positions:
            raise CalibrationCalculationError("Eccentricità senza posizioni")
        if data.load <= 0:
            raise CalibrationCalculationError("Carico di eccentricità non valido")
        dev = {pos: ind - data.center_indication for pos, ind in data.positions.items()}
        max_dev = max(abs(v) for v in dev.values())
        u_rel = max_dev / (2 * data.load * SQRT3)
        mpe = self.mpe(data.load, instrument)
        passed = None
        if mpe is not None and self.profile.acceptance.check_eccentricity:
            passed = max_dev <= mpe
        return EccentricityResult(
            load=data.load, deviations=dev, max_abs_deviation=max_dev,
            relative_uncertainty=u_rel, mpe=mpe, passed=passed,
        )

    # ------------------------------------------------------------- calcolo completo
    def calculate(self, data: CalibrationInput) -> CalibrationResult:
        p = self.profile
        inst = data.instrument
        warnings: list[str] = []
        if not data.points:
            raise CalibrationCalculationError("Nessun punto di prova per l'errore di indicazione")

        rep_results = [self.repeatability(r, inst) for r in data.repeatability]
        ecc_result = self.eccentricity(data.eccentricity, inst) if data.eccentricity else None
        if not rep_results:
            warnings.append("Prova di ripetibilità assente: s considerato nullo")
        if ecc_result is None:
            warnings.append("Prova di eccentricità assente: contributo non considerato")

        # Ripetibilità: si usa la prova con s massimo (cautelativo) — cg-18 §7.1.1.5
        if rep_results:
            worst = max(rep_results, key=lambda r: r.std_dev / (r.load if p.repeatability_model == "relative" and r.load else 1))
            s_ref, n_ref, load_ref = worst.std_dev, worst.n, worst.load
        else:
            s_ref, n_ref, load_ref = 0.0, 0, 0.0

        u_d0 = inst.d / (2 * SQRT3) if p.include_zero_rounding else 0.0
        u_dl = inst.d / (2 * SQRT3)

        points: list[PointResult] = []
        for pt in data.points:
            if not pt.weights:
                raise CalibrationCalculationError("Punto di prova senza masse campione")
            ref = sum(w.conventional_value if p.apply_mass_corrections else w.nominal for w in pt.weights)
            indication = pt.indication - pt.zero_indication
            error = indication - ref

            if p.repeatability_model == "relative" and load_ref:
                u_rep = s_ref * indication / load_ref
            else:
                u_rep = s_ref
            u_ecc = ecc_result.relative_uncertainty * abs(indication) if ecc_result else 0.0
            u_ind = math.sqrt(u_d0**2 + u_dl**2 + u_rep**2 + u_ecc**2)

            certs = [w.standard_uncertainty for w in pt.weights]
            if p.mass_uncertainty_combination == "linear":
                u_cert = sum(certs)
            else:
                u_cert = math.sqrt(sum(u**2 for u in certs))
            if not p.apply_mass_corrections:
                # Masse usate al valore nominale: la correzione diventa contributo rettangolare
                u_cert = math.sqrt(u_cert**2 + sum((w.correction / SQRT3) ** 2 for w in pt.weights))
            u_buoy = p.buoyancy_relative_uncertainty * ref
            u_drift = p.drift_factor * sum(w.expanded_uncertainty for w in pt.weights) / SQRT3
            u_ref = math.sqrt(u_cert**2 + u_buoy**2 + u_drift**2)

            u_c = math.sqrt(u_ind**2 + u_ref**2)
            if p.k_mode == "fixed":
                nu, k = math.inf, p.k_fixed
            else:
                nu = welch_satterthwaite(u_c, [(u_rep, n_ref - 1)] if n_ref > 1 else [])
                k = coverage_factor(nu)
            U = k * u_c
            mpe = self.mpe(ref, inst)
            points.append(PointResult(
                reference_value=ref, indication=indication, error=error,
                u_digital_zero=u_d0, u_digital_load=u_dl, u_repeatability=u_rep,
                u_eccentricity=u_ecc, u_indication=u_ind, u_reference_cert=u_cert,
                u_reference_buoyancy=u_buoy, u_reference_drift=u_drift, u_reference=u_ref,
                u_combined=u_c, nu_eff=nu, k=k, expanded_uncertainty=U, mpe=mpe,
                passed=self._conforms(error, U, mpe),
            ))
            if ref > inst.max_capacity * 1.0001:
                warnings.append(f"Carico {ref} oltre la portata massima {inst.max_capacity}")

        lin_fit, lin_dev = self._linear_fit(points)
        u_func = self._uncertainty_function(points) if p.fit_uncertainty_function else None

        verdicts = [pt.passed for pt in points]
        verdicts += [r.passed for r in rep_results]
        if ecc_result:
            verdicts.append(ecc_result.passed)
        decided = [v for v in verdicts if v is not None]
        overall = None if not decided else all(decided)

        return CalibrationResult(
            engine_version=ENGINE_VERSION, method=p.method, points=points,
            repeatability=rep_results, eccentricity=ecc_result,
            linearity_max_deviation=lin_dev, linear_fit=lin_fit,
            uncertainty_function=u_func, overall_passed=overall, warnings=warnings,
        )

    # ------------------------------------------------------------- linearità
    @staticmethod
    def _linear_fit(points: list[PointResult]) -> tuple[dict[str, float] | None, float | None]:
        """Retta ai minimi quadrati E = a + b·L e massimo scostamento (non linearità)."""
        if len(points) < 2:
            return None, None
        xs = [pt.reference_value for pt in points]
        ys = [pt.error for pt in points]
        mx, my = statistics.fmean(xs), statistics.fmean(ys)
        sxx = sum((x - mx) ** 2 for x in xs)
        if sxx == 0:
            return None, None
        b = sum((x - mx) * (y - my) for x, y in zip(xs, ys, strict=True)) / sxx
        a = my - b * mx
        dev = max(abs(y - (a + b * x)) for x, y in zip(xs, ys, strict=True))
        return {"a": a, "b": b}, dev

    @staticmethod
    def _uncertainty_function(points: list[PointResult]) -> dict[str, float] | None:
        """u²(E) ≈ α + β·I² ai minimi quadrati (cg-18 §7.4.3), con α, β ≥ 0."""
        if len(points) < 2:
            return None
        xs = [pt.indication**2 for pt in points]
        ys = [pt.u_combined**2 for pt in points]
        mx, my = statistics.fmean(xs), statistics.fmean(ys)
        sxx = sum((x - mx) ** 2 for x in xs)
        if sxx == 0:
            return None
        beta = max(sum((x - mx) * (y - my) for x, y in zip(xs, ys, strict=True)) / sxx, 0.0)
        alpha = max(my - beta * mx, 0.0)
        return {"alpha": alpha, "beta": beta}
