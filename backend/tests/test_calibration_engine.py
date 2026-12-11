import math
import statistics

import pytest

from app.domain.calibration import (
    AcceptanceCriteria,
    CalculationProfile,
    CalibrationEngine,
    CalibrationInput,
    EccentricityInput,
    IndicationPoint,
    InstrumentSpec,
    ReferenceWeight,
    RepeatabilityInput,
)
from app.domain.calibration.coverage import coverage_factor
from app.domain.calibration.mpe import oiml_r76_mpe

INST = InstrumentSpec(max_capacity=30.0, d=0.001, e=0.001, accuracy_class="III", unit="kg")


def w(nominal, corr=0.0, U=0.0, k=2.0):
    return ReferenceWeight(nominal=nominal, correction=corr, expanded_uncertainty=U, coverage_factor=k)


def test_oiml_mpe_class_iii():
    assert oiml_r76_mpe(0.5, 0.001, "III") == pytest.approx(0.0005)   # 500 e
    assert oiml_r76_mpe(1.0, 0.001, "III") == pytest.approx(0.001)    # 1000 e
    assert oiml_r76_mpe(10.0, 0.001, "III") == pytest.approx(0.0015)  # 10000 e
    assert oiml_r76_mpe(10.0, 0.001, "III", 2) == pytest.approx(0.003)


def test_coverage_factor_table():
    assert coverage_factor(math.inf) == 2.0
    assert coverage_factor(9) == 2.32
    assert coverage_factor(9.7) == 2.32  # arrotonda per difetto
    assert coverage_factor(0.3) == 13.97


def test_repeatability_and_eccentricity():
    eng = CalibrationEngine()
    rep = eng.repeatability(RepeatabilityInput(load=15, indications=[15.000, 15.001, 15.000, 15.001, 15.000]), INST)
    assert rep.std_dev == pytest.approx(0.000547722, rel=1e-5)
    assert rep.range == pytest.approx(0.001)
    assert rep.passed is True  # EMT a 15 kg = 1.5 e
    assert rep.indications == [15.000, 15.001, 15.000, 15.001, 15.000]
    assert rep.mpe_divisions == pytest.approx(1.5) and rep.standard_uncertainty == rep.std_dev
    ecc = eng.eccentricity(EccentricityInput(load=10, center_indication=10.000,
                                             positions={"1": 10.001, "2": 9.999, "3": 10.002, "4": 10.000}), INST)
    assert ecc.max_abs_deviation == pytest.approx(0.002)
    assert ecc.relative_uncertainty == pytest.approx(0.002 / (2 * 10 * math.sqrt(3)))
    # senza lettura al centro: scostamenti rispetto al valore nominale del carico
    ecc_nom = eng.eccentricity(EccentricityInput(load=10, center_indication=None,
                                                 positions={"1": 10.001, "2": 9.997, "3": 10.002}), INST)
    assert ecc_nom.deviations["2"] == pytest.approx(-0.003)
    assert ecc_nom.max_abs_deviation == pytest.approx(0.003)


def test_full_calculation_cg18_formulas():
    profile = CalculationProfile(k_mode="fixed", k_fixed=2.0, fit_uncertainty_function=True)
    data = CalibrationInput(
        instrument=INST,
        points=[
            IndicationPoint(weights=[w(5, 0.00001, 0.00008)], indication=5.001),
            IndicationPoint(weights=[w(10, -0.00002, 0.00016)], indication=10.001),
            IndicationPoint(weights=[w(10, -0.00002, 0.00016), w(10, 0.00001, 0.00016)], indication=20.000),
        ],
        repeatability=[RepeatabilityInput(load=15, indications=[15.000, 15.001, 15.000, 15.001, 15.000])],
        eccentricity=EccentricityInput(load=10, center_indication=10.0, positions={"1": 10.001, "2": 10.0}),
    )
    res = CalibrationEngine(profile).calculate(data)
    p = res.points[1]
    assert p.reference_value == pytest.approx(9.99998)
    assert p.error == pytest.approx(10.001 - 9.99998)
    u_d = 0.001 / (2 * math.sqrt(3))
    s = 0.000547722
    u_ecc = 0.001 / (2 * 10 * math.sqrt(3)) * 10.001
    u_i = math.sqrt(2 * u_d**2 + s**2 + u_ecc**2)
    assert p.u_indication == pytest.approx(u_i, rel=1e-5)
    assert p.u_reference == pytest.approx(0.00008)
    assert p.expanded_uncertainty == pytest.approx(2 * math.sqrt(u_i**2 + 0.00008**2), rel=1e-5)
    # 20 kg con due masse: combinazione lineare delle incertezze
    assert res.points[2].u_reference_cert == pytest.approx(0.00016)
    assert res.linear_fit is not None and res.uncertainty_function is not None
    assert res.uncertainty_function["alpha"] >= 0


def test_welch_satterthwaite_increases_k():
    data = CalibrationInput(
        instrument=InstrumentSpec(max_capacity=1, d=0.0001, accuracy_class="II"),
        points=[IndicationPoint(weights=[w(0.5)], indication=0.5)],
        repeatability=[RepeatabilityInput(load=0.5, indications=[0.5, 0.5003, 0.4997, 0.5002, 0.4998, 0.5])],
    )
    res = CalibrationEngine(CalculationProfile(k_mode="welch_satterthwaite")).calculate(data)
    assert res.points[0].k > 2.0
    assert res.points[0].nu_eff < 100


def test_decision_rules():
    data = CalibrationInput(instrument=INST, points=[IndicationPoint(weights=[w(10, 0, 0.0004)], indication=10.0012)])
    simple = CalibrationEngine(CalculationProfile(k_mode="fixed", acceptance=AcceptanceCriteria(decision_rule="simple"))).calculate(data)
    guard = CalibrationEngine(CalculationProfile(k_mode="fixed", acceptance=AcceptanceCriteria(decision_rule="guard_band"))).calculate(data)
    none = CalibrationEngine(CalculationProfile(acceptance=AcceptanceCriteria(decision_rule="none"))).calculate(data)
    assert simple.overall_passed is True
    assert guard.overall_passed is False
    assert none.overall_passed is None


# ------------------------------------------------------------------ modello SCALEMAN
def test_oiml_r111_mpe_table():
    from app.domain.calibration.oiml_r111 import oiml_r111_mpe

    assert oiml_r111_mpe(10, "kg", "F1")[0] == pytest.approx(50e-6)       # 50 mg
    assert oiml_r111_mpe(10, "kg", "M1")[0] == pytest.approx(500e-6)      # 500 mg
    assert oiml_r111_mpe(1, "mg", "M1")[0] == pytest.approx(0.20)         # 0,20 mg in mg
    assert oiml_r111_mpe(500, "kg", "M12")[0] == pytest.approx(0.050)     # 50 g
    mpe, notes = oiml_r111_mpe(20, "kg", "M12")                          # M1-2 non prevista a 20 kg
    assert mpe == pytest.approx(3000e-6) and notes                         # → M2
    mpe, notes = oiml_r111_mpe(30, "kg", "M1")                           # nominale non standard
    assert mpe == pytest.approx(2500e-6) and notes                         # → 50 kg


def test_scaleman_formula_matches_document():
    inst = InstrumentSpec(max_capacity=30.0, d=0.001, e=0.001, accuracy_class="III", unit="kg")
    prof = CalculationProfile(uncertainty_model="scaleman", k_mode="fixed", k_fixed=2.0,
                              acceptance=AcceptanceCriteria(decision_rule="none"))
    weights = [ReferenceWeight(10.0, 0.00002, 0.00016, 2.0, accuracy_class="F1"),
               ReferenceWeight(5.0, -0.00001, 0.00008, 2.0, accuracy_class="F1")]
    reps = [RepeatabilityInput(10.0, [10.000, 10.001, 10.000, 10.001, 10.000]),
            RepeatabilityInput(20.0, [20.000, 20.002, 20.000, 20.001, 20.000])]
    ecc = EccentricityInput(10.0, 10.000, {"1": 10.001, "2": 10.002, "3": 9.999, "4": 10.000})
    res = CalibrationEngine(prof).calculate(CalibrationInput(inst, [IndicationPoint(weights, 15.001)], reps, ecc))
    pt = res.points[0]

    # formula del documento, calcolata a mano
    u_masses = 0.00016 / 2 + 0.00008 / 2
    u_r = max(statistics.stdev(r.indications) for r in reps)
    d0 = dI = 0.001
    L, ind, ecc_max = 15.0, 15.001, 0.002
    mpe = 50e-6 + 25e-6                     # EMT F1 10 kg + 5 kg
    m_n = 15.0 + 0.00002 - 0.00001
    u_c = math.sqrt(u_masses**2 + u_r**2 + d0**2 / 12 + dI**2 / 12 + ind**2 * ecc_max**2 / (12 * L**2)
                    + mpe**2 / 3 + mpe**2 * L**2 / (48 * m_n**2))
    assert pt.u_combined == pytest.approx(u_c, rel=1e-12)
    assert pt.k == 2.0 and pt.expanded_uncertainty == pytest.approx(2 * u_c, rel=1e-12)


def test_scaleman_multi_range_divisions_and_unclassified_mass():
    inst = InstrumentSpec(max_capacity=6000.0, d=2.0, accuracy_class="III", unit="kg",
                          ranges=((1500.0, 0.5), (3000.0, 1.0), (6000.0, 2.0)))
    assert inst.d_zero == 0.5 and inst.d_at(1000) == 0.5 and inst.d_at(2500) == 1.0 and inst.d_at(5000) == 2.0
    prof = CalculationProfile(uncertainty_model="scaleman", k_mode="fixed",
                              acceptance=AcceptanceCriteria(decision_rule="none"))
    res = CalibrationEngine(prof).calculate(CalibrationInput(
        inst, [IndicationPoint([ReferenceWeight(2000.0, 0.044, 0.066, 2.0)], 2000.0)]))
    pt = res.points[0]
    assert pt.u_digital_zero == pytest.approx(0.5 / math.sqrt(12))
    assert pt.u_digital_load == pytest.approx(1.0 / math.sqrt(12))
    assert any("senza classe OIML" in wmsg for wmsg in res.warnings)
    mpe = 0.044 + 0.066
    assert pt.u_mass_mpe == pytest.approx(math.sqrt(mpe**2 / 3 + mpe**2 * 2000**2 / (48 * 2000.044**2)))
