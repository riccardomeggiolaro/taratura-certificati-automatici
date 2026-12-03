import math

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
    ecc = eng.eccentricity(EccentricityInput(load=10, center_indication=10.000,
                                             positions={"1": 10.001, "2": 9.999, "3": 10.002, "4": 10.000}), INST)
    assert ecc.max_abs_deviation == pytest.approx(0.002)
    assert ecc.relative_uncertainty == pytest.approx(0.002 / (2 * 10 * math.sqrt(3)))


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
