"""Value object di input/output del motore di calcolo (dominio puro)."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Literal

AccuracyClass = Literal["I", "II", "III", "IIII"]


@dataclass(frozen=True)
class InstrumentSpec:
    max_capacity: float
    d: float  # divisione reale
    e: float | None = None  # divisione di verifica (default = d)
    min_capacity: float = 0.0
    accuracy_class: AccuracyClass | None = None
    unit: str = "kg"

    @property
    def verification_interval(self) -> float:
        return self.e if self.e else self.d


@dataclass(frozen=True)
class ReferenceWeight:
    """Massa campione con i dati del certificato valido alla data di taratura."""

    nominal: float  # stessa unità dello strumento
    correction: float = 0.0  # δm_c = m_c - m_N
    expanded_uncertainty: float = 0.0  # U del certificato
    coverage_factor: float = 2.0
    mass_id: str | None = None
    certificate_number: str | None = None

    @property
    def conventional_value(self) -> float:
        return self.nominal + self.correction

    @property
    def standard_uncertainty(self) -> float:
        return self.expanded_uncertainty / self.coverage_factor


@dataclass(frozen=True)
class RepeatabilityInput:
    load: float
    indications: list[float]


@dataclass(frozen=True)
class EccentricityInput:
    load: float
    center_indication: float
    positions: dict[str, float]  # nome posizione -> indicazione


@dataclass(frozen=True)
class IndicationPoint:
    weights: list[ReferenceWeight]
    indication: float  # media delle indicazioni al carico
    zero_indication: float = 0.0  # indicazione a vuoto prima del carico


@dataclass(frozen=True)
class CalibrationInput:
    instrument: InstrumentSpec
    points: list[IndicationPoint]
    repeatability: list[RepeatabilityInput] = field(default_factory=list)
    eccentricity: EccentricityInput | None = None


# ----------------------------------------------------------------------------- output
@dataclass
class RepeatabilityResult:
    load: float
    n: int
    mean: float
    std_dev: float
    range: float
    mpe: float | None
    passed: bool | None


@dataclass
class EccentricityResult:
    load: float
    deviations: dict[str, float]
    max_abs_deviation: float
    relative_uncertainty: float  # u_rel(δI_ecc)
    mpe: float | None
    passed: bool | None


@dataclass
class PointResult:
    reference_value: float
    indication: float
    error: float
    u_digital_zero: float
    u_digital_load: float
    u_repeatability: float
    u_eccentricity: float
    u_indication: float
    u_reference_cert: float
    u_reference_buoyancy: float
    u_reference_drift: float
    u_reference: float
    u_combined: float
    nu_eff: float
    k: float
    expanded_uncertainty: float
    mpe: float | None
    passed: bool | None


@dataclass
class CalibrationResult:
    engine_version: str
    method: str
    points: list[PointResult]
    repeatability: list[RepeatabilityResult]
    eccentricity: EccentricityResult | None
    linearity_max_deviation: float | None
    linear_fit: dict[str, float] | None  # E = a + b·L
    uncertainty_function: dict[str, float] | None  # u²(E) = alpha + beta·L²
    overall_passed: bool | None
    warnings: list[str]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
