"""Pure-Python FPS sensitivity, FOV, and ADS/Scope mathematical engine."""

from __future__ import annotations

import math
from typing import Optional

from .models import (
    AdsResult,
    ConversionMethod,
    ConversionRequest,
    ConversionResult,
    FovMetrics,
    FovType,
    GameProfile,
    SensFormulaType,
)

CM_PER_INCH = 2.54
MIN_FOV_DEG = 1.0
MAX_FOV_DEG = 179.0


def _clamp_fov(fov_deg: float) -> float:
    return max(MIN_FOV_DEG, min(MAX_FOV_DEG, fov_deg))


def compute_fov_metrics(
    setting_value: float,
    fov_type: FovType,
    aspect_ratio: float,
) -> FovMetrics:
    """Convert a game's FOV setting into actual screen HFOV and VFOV (degrees)."""
    val = _clamp_fov(setting_value)
    ar = max(0.25, aspect_ratio)
    half_rad = math.radians(val) / 2.0
    tan_half = math.tan(half_rad)

    if fov_type == FovType.VFOV:
        vfov = val
        hfov = math.degrees(2.0 * math.atan(ar * tan_half))
    elif fov_type == FovType.HFOV_4_3:
        tan_v = (3.0 / 4.0) * tan_half
        vfov = math.degrees(2.0 * math.atan(tan_v))
        hfov = math.degrees(2.0 * math.atan(ar * tan_v))
    elif fov_type == FovType.HFOV_16_9:
        tan_v = (9.0 / 16.0) * tan_half
        vfov = math.degrees(2.0 * math.atan(tan_v))
        hfov = math.degrees(2.0 * math.atan(ar * tan_v))
    elif fov_type == FovType.HFOV_RES:
        hfov = val
        vfov = math.degrees(2.0 * math.atan(tan_half / ar))
    else:
        raise ValueError(f"Unsupported FOV type: {fov_type}")

    return FovMetrics(
        setting_value=val,
        fov_type=fov_type,
        aspect_ratio=ar,
        actual_hfov=hfov,
        actual_vfov=vfov,
    )


def setting_from_actual_vfov(
    actual_vfov: float,
    target_fov_type: FovType,
    target_aspect: float,
) -> float:
    """Compute the FOV slider value in target_fov_type that yields actual_vfov."""
    vfov = _clamp_fov(actual_vfov)
    ar = max(0.25, target_aspect)
    tan_v = math.tan(math.radians(vfov) / 2.0)

    if target_fov_type == FovType.VFOV:
        return vfov
    if target_fov_type == FovType.HFOV_4_3:
        return math.degrees(2.0 * math.atan((4.0 / 3.0) * tan_v))
    if target_fov_type == FovType.HFOV_16_9:
        return math.degrees(2.0 * math.atan((16.0 / 9.0) * tan_v))
    if target_fov_type == FovType.HFOV_RES:
        return math.degrees(2.0 * math.atan(ar * tan_v))
    raise ValueError(f"Unsupported FOV type: {target_fov_type}")


def deg_per_count(
    game: GameProfile,
    sens: float,
    fov_setting: float,
    multiplier: Optional[float] = None,
) -> float:
    """Calculate degrees of horizontal camera rotation per single mouse count."""
    if game.formula == SensFormulaType.LINEAR:
        if sens <= 0.0:
            raise ValueError("Sensitivity must be greater than zero.")
        scale = 1.0
        if game.multiplier_name and multiplier is not None and game.multiplier_default > 0:
            scale = multiplier / game.multiplier_default
        return game.yaw * sens * scale

    if game.formula == SensFormulaType.AFFINE:
        dpc = game.yaw * max(0.0, sens) + game.yaw_offset
        if dpc <= 0.0:
            raise ValueError("Effective degrees per count must be positive.")
        return dpc

    if game.formula == SensFormulaType.MINECRAFT:
        # Java Edition: options.sensitivity s in [0, 1] maps to UI 0%..200%
        s = max(0.0, sens) / 200.0
        coeff = 0.6 * s + 0.2
        return 1.2 * (coeff ** 3)

    if game.formula == SensFormulaType.PUBG_EXP:
        # PUBG FPP: LastConvertedMouseSensitivity = 0.002 * 10^(s/50), scaled by FOV/36
        fov = _clamp_fov(fov_setting)
        return 0.002 * (10.0 ** (sens / 50.0)) * (fov / 36.0)

    raise ValueError(f"Unsupported sensitivity formula: {game.formula}")


def sens_from_deg_per_count(
    game: GameProfile,
    dpc: float,
    fov_setting: float,
    multiplier: Optional[float] = None,
) -> float:
    """Inverse of deg_per_count: return in-game sensitivity for desired degrees/count."""
    if dpc <= 0.0:
        raise ValueError("Degrees per count must be positive.")

    if game.formula == SensFormulaType.LINEAR:
        scale = 1.0
        if game.multiplier_name and multiplier is not None and game.multiplier_default > 0:
            scale = multiplier / game.multiplier_default
        denom = game.yaw * scale
        if denom <= 0.0:
            raise ValueError("Game yaw/multiplier must be positive.")
        return dpc / denom

    if game.formula == SensFormulaType.AFFINE:
        if game.yaw <= 0.0:
            raise ValueError("Game yaw must be positive.")
        return (dpc - game.yaw_offset) / game.yaw

    if game.formula == SensFormulaType.MINECRAFT:
        # dpc = 1.2 * (0.6 * (sens/200) + 0.2)^3
        cube_root = (dpc / 1.2) ** (1.0 / 3.0)
        s = (cube_root - 0.2) / 0.6
        return s * 200.0

    if game.formula == SensFormulaType.PUBG_EXP:
        fov = _clamp_fov(fov_setting)
        base = dpc / (0.002 * (fov / 36.0))
        if base <= 0.0:
            raise ValueError("Invalid PUBG sensitivity scale.")
        return 50.0 * math.log10(base)

    raise ValueError(f"Unsupported sensitivity formula: {game.formula}")


def compute_fov_scale_factor(
    source_fov: FovMetrics,
    target_fov: FovMetrics,
    method: ConversionMethod,
    match_percent: float = 0.0,
) -> float:
    """Return multiplier for degrees-per-cm when going from source_fov to target_fov.

    target_deg_per_cm = source_deg_per_cm * factor
    Therefore:
    target_cm_360 = source_cm_360 / factor
    """
    if method == ConversionMethod.DISTANCE_360:
        return 1.0

    if method == ConversionMethod.FOCAL_LENGTH:
        # 0% Monitor Match (vertical axis matches Hor+ projection cleanly)
        t1 = math.tan(math.radians(source_fov.actual_vfov) / 2.0)
        t2 = math.tan(math.radians(target_fov.actual_vfov) / 2.0)
        return t2 / t1

    m = max(0.0, match_percent) / 100.0

    if method == ConversionMethod.MDH:
        t1 = math.tan(math.radians(source_fov.actual_hfov) / 2.0)
        t2 = math.tan(math.radians(target_fov.actual_hfov) / 2.0)
        if m <= 1e-9:
            return t2 / t1
        return math.atan(m * t2) / math.atan(m * t1)

    if method == ConversionMethod.MDV:
        t1 = math.tan(math.radians(source_fov.actual_vfov) / 2.0)
        t2 = math.tan(math.radians(target_fov.actual_vfov) / 2.0)
        if m <= 1e-9:
            return t2 / t1
        return math.atan(m * t2) / math.atan(m * t1)

    raise ValueError(f"Unsupported conversion method: {method}")


def cm_per_360_from_dpc(dpc: float, dpi: int) -> float:
    """Calculate physical centimeters required for a 360-degree turn."""
    if dpc <= 0.0 or dpi <= 0:
        raise ValueError("Degrees/count and DPI must be positive.")
    inches = 360.0 / (dpc * dpi)
    return inches * CM_PER_INCH


def dpc_from_cm_per_360(cm_360: float, dpi: int) -> float:
    """Calculate required degrees/count for a target cm/360 and DPI."""
    if cm_360 <= 0.0 or dpi <= 0:
        raise ValueError("cm/360 and DPI must be positive.")
    inches = cm_360 / CM_PER_INCH
    return 360.0 / (inches * dpi)


def convert_sensitivity(req: ConversionRequest) -> ConversionResult:
    """Run a complete game-to-game sensitivity & FOV conversion."""
    if req.source_dpi <= 0 or req.target_dpi <= 0:
        raise ValueError("DPI must be a positive integer.")

    src_fov_metrics = compute_fov_metrics(
        req.source_fov, req.source_game.fov_type, req.source_aspect
    )
    tgt_fov_metrics = compute_fov_metrics(
        req.target_fov, req.target_game.fov_type, req.target_aspect
    )

    src_dpc = deg_per_count(
        req.source_game, req.source_sens, req.source_fov, req.source_multiplier
    )
    fov_factor = compute_fov_scale_factor(
        src_fov_metrics, tgt_fov_metrics, req.method, req.match_percent
    )

    # dpc2 * dpi2 = dpc1 * dpi1 * fov_factor
    tgt_dpc = src_dpc * (req.source_dpi / req.target_dpi) * fov_factor

    tgt_sens = sens_from_deg_per_count(
        req.target_game, tgt_dpc, req.target_fov, req.target_multiplier
    )

    src_in_360 = 360.0 / (src_dpc * req.source_dpi)
    tgt_in_360 = 360.0 / (tgt_dpc * req.target_dpi)
    src_cm_360 = src_in_360 * CM_PER_INCH
    tgt_cm_360 = tgt_in_360 * CM_PER_INCH

    matched_fov = setting_from_actual_vfov(
        src_fov_metrics.actual_vfov, req.target_game.fov_type, req.target_aspect
    )

    warnings: list[str] = []
    if tgt_sens < req.target_game.min_sens:
        warnings.append(
            f"Calculated sensitivity ({tgt_sens:.4g}) is below {req.target_game.name}'s "
            f"in-game minimum ({req.target_game.min_sens:g}). Consider lowering Target DPI."
        )
    elif tgt_sens > req.target_game.max_sens:
        warnings.append(
            f"Calculated sensitivity ({tgt_sens:.4g}) exceeds {req.target_game.name}'s "
            f"in-game maximum ({req.target_game.max_sens:g}). Consider raising Target DPI."
        )

    if req.target_game.id == "r6siege":
        rounded = round(tgt_sens)
        if abs(tgt_sens - rounded) > 0.08:
            warnings.append(
                f"R6 Siege's in-game slider uses integers (nearest: {rounded}). "
                f"Set MouseSensitivityMultiplierUnit = 0.002 in GameSettings.ini for 10× precision "
                f"(use {tgt_sens * 10:.0f} with 0.002)."
            )

    if req.target_game.formula == SensFormulaType.MINECRAFT and tgt_sens < 0.0:
        warnings.append(
            "Target sensitivity is below Minecraft's 0% slider floor (0.0096°/count). "
            "Lower your DPI to match this cm/360° in Minecraft."
        )

    if req.target_game.formula == SensFormulaType.AFFINE and tgt_sens < req.target_game.min_sens:
        warnings.append(
            f"Target cm/360° requires a lower turn rate than {req.target_game.name}'s "
            f"minimum slider floor at {req.target_dpi} DPI. Lower your DPI to match exactly."
        )

    if not req.target_game.fov_locked:
        if matched_fov < req.target_game.min_fov or matched_fov > req.target_game.max_fov:
            warnings.append(
                f"Matched FOV ({matched_fov:.1f}°) is outside {req.target_game.name}'s "
                f"range ({req.target_game.min_fov:g}°–{req.target_game.max_fov:g}°)."
            )

    return ConversionResult(
        target_sens=tgt_sens,
        source_cm_360=src_cm_360,
        target_cm_360=tgt_cm_360,
        source_in_360=src_in_360,
        target_in_360=tgt_in_360,
        source_edpi=req.source_sens * req.source_dpi,
        target_edpi=tgt_sens * req.target_dpi,
        source_deg_per_cm=360.0 / src_cm_360,
        target_deg_per_cm=360.0 / tgt_cm_360,
        source_counts_360=360.0 / src_dpc,
        target_counts_360=360.0 / tgt_dpc,
        source_fov_metrics=src_fov_metrics,
        target_fov_metrics=tgt_fov_metrics,
        matched_target_fov_setting=matched_fov,
        fov_scale_factor=fov_factor,
        warnings=warnings,
    )


def convert_from_cm360(
    target_game: GameProfile,
    target_cm_360: float,
    dpi: int,
    target_fov: Optional[float] = None,
    multiplier: Optional[float] = None,
) -> float:
    """Calculate a game's sensitivity directly from a desired cm/360° and DPI."""
    dpc = dpc_from_cm_per_360(target_cm_360, dpi)
    fov = target_fov if target_fov is not None else target_game.default_fov
    return sens_from_deg_per_count(target_game, dpc, fov, multiplier)


def compute_ads_multipliers(
    hip_fov_setting: float,
    hip_fov_type: FovType,
    ads_fov_setting: float,
    ads_fov_type: FovType,
    aspect_ratio: float,
    hip_cm_360: float,
    custom_axis: str = "horizontal",
    custom_percent: float = 75.0,
) -> AdsResult:
    """Compute ADS/Scope relative sensitivity multipliers across standard methods."""
    hip = compute_fov_metrics(hip_fov_setting, hip_fov_type, aspect_ratio)
    ads = compute_fov_metrics(ads_fov_setting, ads_fov_type, aspect_ratio)

    t_hip_v = math.tan(math.radians(hip.actual_vfov) / 2.0)
    t_ads_v = math.tan(math.radians(ads.actual_vfov) / 2.0)
    zoom_ratio = t_hip_v / t_ads_v if t_ads_v > 0 else 1.0

    focal = compute_fov_scale_factor(hip, ads, ConversionMethod.FOCAL_LENGTH, 0.0)
    mdh_50 = compute_fov_scale_factor(hip, ads, ConversionMethod.MDH, 50.0)
    mdh_75 = compute_fov_scale_factor(hip, ads, ConversionMethod.MDH, 75.0)
    mdh_100 = compute_fov_scale_factor(hip, ads, ConversionMethod.MDH, 100.0)
    mdv_100 = compute_fov_scale_factor(hip, ads, ConversionMethod.MDV, 100.0)
    mdv_133 = compute_fov_scale_factor(hip, ads, ConversionMethod.MDV, 133.3333)

    method = ConversionMethod.MDH if custom_axis == "horizontal" else ConversionMethod.MDV
    custom_mult = compute_fov_scale_factor(hip, ads, method, custom_percent)

    return AdsResult(
        hip_hfov=hip.actual_hfov,
        hip_vfov=hip.actual_vfov,
        ads_hfov=ads.actual_hfov,
        ads_vfov=ads.actual_vfov,
        zoom_ratio=zoom_ratio,
        focal_length_mult=focal,
        mdh_50_mult=mdh_50,
        mdh_75_mult=mdh_75,
        mdh_100_mult=mdh_100,
        mdv_100_mult=mdv_100,
        mdv_133_mult=mdv_133,
        custom_md_mult=custom_mult,
        hip_cm_360=hip_cm_360,
        ads_cm_360_focal=hip_cm_360 / focal if focal > 0 else hip_cm_360,
        ads_cm_360_custom=hip_cm_360 / custom_mult if custom_mult > 0 else hip_cm_360,
    )


def format_sens(value: float, game: GameProfile) -> str:
    """Format a sensitivity value neatly with appropriate decimals and optional unit."""
    fmt = f"{value:.{game.sens_decimals}f}"
    # Trim excess trailing zeros only if decimals > 2, keeping at least 2 decimals
    if "." in fmt and game.sens_decimals > 2:
        int_part, dec_part = fmt.split(".")
        trimmed = dec_part.rstrip("0")
        if len(trimmed) < 2:
            trimmed = dec_part[:2]
        fmt = f"{int_part}.{trimmed}"
    if game.sens_unit:
        return f"{fmt}{game.sens_unit}"
    return fmt
