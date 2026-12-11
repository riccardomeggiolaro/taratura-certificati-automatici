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
    # campi multipli: ((portata massima, divisione), ...) nella stessa unità; vuoto = campo unico
    ranges: tuple[tuple[float, float], ...] = ()

    @property
    def verification_interval(self) -> float:
        return self.e if self.e else self.d

    @property
    def d_zero(self) -> float:
        """Divisione a carico nullo (campo più piccolo)."""
        return min(self.ranges)[1] if self.ranges else self.d

    def d_at(self, load: float) -> float:
        """Divisione al carico: quella del primo campo la cui portata contiene il carico."""
        for max_cap, div in sorted(self.ranges):
            if abs(load) <= max_cap * (1 + 1e-9):
                return div
        return max(self.ranges)[1] if self.ranges else self.d


@dataclass(frozen=True)
class ReferenceWeight:
    """Massa campione con i dati del certificato valido alla data di taratura."""

    nominal: float  # stessa unità dello strumento
    correction: float = 0.0  # δm_c = m_c - m_N
    expanded_uncertainty: float = 0.0  # U del certificato
    coverage_factor: float = 2.0
    mass_id: str | None = None
    certificate_number: str | None = None
    accuracy_class: str | None = None  # classe OIML R111 (per l'EMT della massa)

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
    center_indication: float | None  # None: scostamenti rispetto al valore nominale del carico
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
    range: float  # prova massima − prova minima
    mpe: float | None
    passed: bool | None
    indications: list[float] = field(default_factory=list)
    standard_uncertainty: float = 0.0  # u(δI_rep) = s (cg-18 §7.1.1.5)
    mpe_divisions: float | None = None  # EMP espresso in numero di divisioni e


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
    u_mass_mpe: float = 0.0  # modello SCALEMAN: √(mpe²/3 + mpe²·L²/(48·m_N²))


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
