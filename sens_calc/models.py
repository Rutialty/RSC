"""Data models for SensCalc sensitivity, FOV, and game definitions."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Optional


class FovType(str, Enum):
    """How a game defines and scales its FOV setting."""

    HFOV_4_3 = "hfov_4_3"      # Horizontal FOV at 4:3 base (Hor+ scaling, e.g. CS2, Apex, TF2)
    HFOV_16_9 = "hfov_16_9"    # Horizontal FOV at 16:9 base (Hor+ scaling, e.g. OW2, CoD, Fortnite)
    VFOV = "vfov"              # True Vertical FOV (Hor+ scaling, e.g. R6 Siege, The Finals, Valorant)
    HFOV_RES = "hfov_res"      # Native resolution Horizontal FOV (Vert- scaling, e.g. PUBG FPP)

    @property
    def label(self) -> str:
        return {
            FovType.HFOV_4_3: "Horizontal (4:3 base, Hor+)",
            FovType.HFOV_16_9: "Horizontal (16:9 base, Hor+)",
            FovType.VFOV: "Vertical FOV (VFOV)",
            FovType.HFOV_RES: "Horizontal (Native Resolution)",
        }[self]

    @property
    def short_label(self) -> str:
        return {
            FovType.HFOV_4_3: "4:3 HFOV",
            FovType.HFOV_16_9: "16:9 HFOV",
            FovType.VFOV: "VFOV",
            FovType.HFOV_RES: "Res HFOV",
        }[self]


class ConversionMethod(str, Enum):
    """Method used to convert sensitivity across games and FOVs."""

    DISTANCE_360 = "360_distance"
    FOCAL_LENGTH = "focal_length"
    MDH = "mdh"
    MDV = "mdv"

    @property
    def label(self) -> str:
        return {
            ConversionMethod.DISTANCE_360: "360° Distance",
            ConversionMethod.FOCAL_LENGTH: "Focal Length (0% MD)",
            ConversionMethod.MDH: "Monitor Distance Horizontal",
            ConversionMethod.MDV: "Monitor Distance Vertical",
        }[self]

    @property
    def short_label(self) -> str:
        return {
            ConversionMethod.DISTANCE_360: "360° Match",
            ConversionMethod.FOCAL_LENGTH: "Focal Length",
            ConversionMethod.MDH: "MDH %",
            ConversionMethod.MDV: "MDV %",
        }[self]

    @property
    def description(self) -> str:
        return {
            ConversionMethod.DISTANCE_360: (
                "Matches exact physical mousepad distance for a full 360° turn, "
                "independent of FOV differences. Standard for hipfire."
            ),
            ConversionMethod.FOCAL_LENGTH: (
                "Matches crosshair tracking and micro-adjustment feel across different FOVs "
                "using tan(FOV₂/2) / tan(FOV₁/2). Mathematically equal to 0% Monitor Distance."
            ),
            ConversionMethod.MDH: (
                "Matches physical mouse travel to a chosen horizontal percentage (0–100%) "
                "from screen center to left/right edge."
            ),
            ConversionMethod.MDV: (
                "Matches physical mouse travel to a chosen vertical percentage (0–200%) "
                "from screen center to top/bottom edge (133.33% = CoD/BF Uniform Soldier Aiming)."
            ),
        }[self]


class SensFormulaType(str, Enum):
    """Sensitivity-to-degrees-per-count formula class."""

    LINEAR = "linear"          # dpc = yaw * sens * (multiplier / multiplier_default)
    AFFINE = "affine"          # dpc = yaw * sens + yaw_offset (e.g. Warframe)
    MINECRAFT = "minecraft"    # Java Edition 0–200% cubic curve
    PUBG_EXP = "pubg_exp"      # PUBG 1–100 exponential slider with FOV scaling


@dataclass(frozen=True)
class AspectRatioPreset:
    """Common monitor aspect ratio preset."""

    id: str
    label: str
    width: int
    height: int

    @property
    def ratio(self) -> float:
        return self.width / self.height


ASPECT_RATIO_PRESETS: list[AspectRatioPreset] = [
    AspectRatioPreset("16:9", "16:9 (Standard / 1080p, 1440p, 4K)", 16, 9),
    AspectRatioPreset("16:10", "16:10 (Steam Deck / Widescreen)", 16, 10),
    AspectRatioPreset("4:3", "4:3 (Classic / Stretched)", 4, 3),
    AspectRatioPreset("5:4", "5:4 (1280×1024)", 5, 4),
    AspectRatioPreset("21:9_3440", "21:9 Ultrawide (3440×1440)", 3440, 1440),
    AspectRatioPreset("21:9_2560", "21:9 Ultrawide (2560×1080)", 2560, 1080),
    AspectRatioPreset("32:9", "32:9 Super Ultrawide", 32, 9),
    AspectRatioPreset("custom", "Custom Resolution…", 1920, 1080),
]

COMMON_DPIS: list[int] = [400, 800, 1200, 1600, 2400, 3200]


@dataclass
class GameProfile:
    """Metadata and math constants for a game."""

    id: str
    name: str
    category: str
    engine: str
    yaw: float
    fov_type: FovType
    default_fov: float
    min_fov: float
    max_fov: float
    fov_locked: bool = False
    default_sens: float = 1.0
    min_sens: float = 0.01
    max_sens: float = 100.0
    sens_decimals: int = 3
    sens_unit: str = ""
    formula: SensFormulaType = SensFormulaType.LINEAR
    yaw_offset: float = 0.0
    year: int = 2020
    multiplier_name: Optional[str] = None
    multiplier_default: float = 1.0
    multiplier_min: float = 0.0001
    multiplier_max: float = 1.0
    multiplier_decimals: int = 5
    notes: str = ""
    is_custom: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "category": self.category,
            "engine": self.engine,
            "yaw": self.yaw,
            "fov_type": self.fov_type.value,
            "default_fov": self.default_fov,
            "min_fov": self.min_fov,
            "max_fov": self.max_fov,
            "fov_locked": self.fov_locked,
            "default_sens": self.default_sens,
            "min_sens": self.min_sens,
            "max_sens": self.max_sens,
            "sens_decimals": self.sens_decimals,
            "sens_unit": self.sens_unit,
            "formula": self.formula.value,
            "yaw_offset": self.yaw_offset,
            "year": self.year,
            "multiplier_name": self.multiplier_name,
            "multiplier_default": self.multiplier_default,
            "multiplier_min": self.multiplier_min,
            "multiplier_max": self.multiplier_max,
            "multiplier_decimals": self.multiplier_decimals,
            "notes": self.notes,
            "is_custom": self.is_custom,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "GameProfile":
        return cls(
            id=str(data["id"]),
            name=str(data["name"]),
            category=str(data.get("category", "Custom")),
            engine=str(data.get("engine", "Custom")),
            yaw=float(data["yaw"]),
            fov_type=FovType(data.get("fov_type", FovType.HFOV_16_9.value)),
            default_fov=float(data.get("default_fov", 90.0)),
            min_fov=float(data.get("min_fov", 50.0)),
            max_fov=float(data.get("max_fov", 130.0)),
            fov_locked=bool(data.get("fov_locked", False)),
            default_sens=float(data.get("default_sens", 1.0)),
            min_sens=float(data.get("min_sens", 0.001)),
            max_sens=float(data.get("max_sens", 100.0)),
            sens_decimals=int(data.get("sens_decimals", 3)),
            sens_unit=str(data.get("sens_unit", "")),
            formula=SensFormulaType(data.get("formula", SensFormulaType.LINEAR.value)),
            yaw_offset=float(data.get("yaw_offset", 0.0)),
            year=int(data.get("year", 2020)),
            multiplier_name=data.get("multiplier_name"),
            multiplier_default=float(data.get("multiplier_default", 1.0)),
            multiplier_min=float(data.get("multiplier_min", 0.0001)),
            multiplier_max=float(data.get("multiplier_max", 1.0)),
            multiplier_decimals=int(data.get("multiplier_decimals", 5)),
            notes=str(data.get("notes", "")),
            is_custom=bool(data.get("is_custom", True)),
        )


@dataclass
class FovMetrics:
    """Actual projected Horizontal and Vertical FOV angles in degrees."""

    setting_value: float
    fov_type: FovType
    aspect_ratio: float
    actual_hfov: float
    actual_vfov: float


@dataclass
class ConversionRequest:
    """Complete specification for a sensitivity conversion."""

    source_game: GameProfile
    target_game: GameProfile
    source_sens: float
    source_dpi: int
    target_dpi: int
    source_fov: float
    target_fov: float
    source_aspect: float = 16.0 / 9.0
    target_aspect: float = 16.0 / 9.0
    source_multiplier: Optional[float] = None
    target_multiplier: Optional[float] = None
    method: ConversionMethod = ConversionMethod.DISTANCE_360
    match_percent: float = 0.0  # Used for MDH / MDV (0.0 to 200.0)


@dataclass
class ConversionResult:
    """Calculated conversion outputs and diagnostics."""

    target_sens: float
    source_cm_360: float
    target_cm_360: float
    source_in_360: float
    target_in_360: float
    source_edpi: float
    target_edpi: float
    source_deg_per_cm: float
    target_deg_per_cm: float
    source_counts_360: float
    target_counts_360: float
    source_fov_metrics: FovMetrics
    target_fov_metrics: FovMetrics
    matched_target_fov_setting: float
    fov_scale_factor: float
    warnings: list[str] = field(default_factory=list)


@dataclass
class AdsResult:
    """ADS / Scope zoom sensitivity multiplier calculations."""

    hip_hfov: float
    hip_vfov: float
    ads_hfov: float
    ads_vfov: float
    zoom_ratio: float
    focal_length_mult: float
    mdh_50_mult: float
    mdh_75_mult: float
    mdh_100_mult: float
    mdv_100_mult: float
    mdv_133_mult: float
    custom_md_mult: float
    hip_cm_360: float
    ads_cm_360_focal: float
    ads_cm_360_custom: float


@dataclass
class SavedProfile:
    """User-saved sensitivity preset."""

    id: str
    name: str
    game_id: str
    sens: float
    dpi: int
    fov: float
    aspect_id: str = "16:9"
    custom_w: int = 1920
    custom_h: int = 1080
    multiplier: Optional[float] = None
    notes: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "game_id": self.game_id,
            "sens": self.sens,
            "dpi": self.dpi,
            "fov": self.fov,
            "aspect_id": self.aspect_id,
            "custom_w": self.custom_w,
            "custom_h": self.custom_h,
            "multiplier": self.multiplier,
            "notes": self.notes,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "SavedProfile":
        return cls(
            id=str(data["id"]),
            name=str(data["name"]),
            game_id=str(data["game_id"]),
            sens=float(data["sens"]),
            dpi=int(data["dpi"]),
            fov=float(data["fov"]),
            aspect_id=str(data.get("aspect_id", "16:9")),
            custom_w=int(data.get("custom_w", 1920)),
            custom_h=int(data.get("custom_h", 1080)),
            multiplier=float(data["multiplier"]) if data.get("multiplier") is not None else None,
            notes=str(data.get("notes", "")),
        )
