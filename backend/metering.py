"""Pluggable EV energy metering abstraction (`simulated`, `manual`, `ocpp`)."""
from __future__ import annotations

import os
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, Optional

METER_MODES = ("simulated", "manual", "ocpp")
SIMULATED_METER_LABEL = "Estimated (demo metering)"


@dataclass(frozen=True)
class MeterReading:
    kwh_delta: float
    total_kwh: float
    effective_kw: float
    meter_source: str
    is_estimated: bool
    label: str


def infer_vehicle_max_kw(vehicle_row: Optional[dict[str, Any]], charger_kw: float) -> float:
    """Return realistic peak EV acceptance rate (kW) so simulated power never exceeds vehicle specs."""
    if vehicle_row:
        explicit = float(vehicle_row.get("max_charge_kw") or 0.0)
        if explicit > 0:
            return explicit
        conn_type = str(vehicle_row.get("connector_type") or "CCS2")
        batt = float(vehicle_row.get("battery_kwh") or 40.0)
        if conn_type in ("15A socket", "Bharat AC-001"):
            return 3.3
        if conn_type == "Type2":
            return 3.3 if batt <= 10.0 else 11.0
        # CCS2 / fast DC: scale realistically by pack size (e.g. 40.5 kWh Nexon ~50 kW, 77 kWh EV6 ~150 kW)
        if batt <= 12.0:
            return 3.3
        if batt <= 35.0:
            return 30.0
        if batt <= 55.0:
            return 50.0
        if batt <= 70.0:
            return 80.0
        return 150.0
    return float(charger_kw or 7.4)


class MeterProvider(ABC):
    mode: str = "simulated"
    is_estimated: bool = True
    label: str = SIMULATED_METER_LABEL

    @abstractmethod
    def read_delta(
        self,
        *,
        charger_kw: float,
        vehicle_max_kw: float,
        elapsed_seconds: float,
        previously_metered_kwh: float,
    ) -> MeterReading:
        """Return authoritative energy delta & cumulative reading for the elapsed interval."""


class SimulatedMeterProvider(MeterProvider):
    """Server-side simulated energy curve: min(charger_kw, vehicle_max_kw) * elapsed_hours."""

    mode = "simulated"
    is_estimated = True
    label = SIMULATED_METER_LABEL

    def read_delta(
        self,
        *,
        charger_kw: float,
        vehicle_max_kw: float,
        elapsed_seconds: float,
        previously_metered_kwh: float,
    ) -> MeterReading:
        c_kw = max(0.5, float(charger_kw or 3.3))
        v_kw = float(vehicle_max_kw or 0.0)
        eff_kw = min(c_kw, v_kw) if v_kw > 0 else c_kw
        dt = max(0.0, float(elapsed_seconds))
        delta = round(eff_kw * (dt / 3600.0), 6)
        total = round(float(previously_metered_kwh) + delta, 6)
        return MeterReading(
            kwh_delta=delta,
            total_kwh=total,
            effective_kw=round(eff_kw, 2),
            meter_source="simulated",
            is_estimated=True,
            label=SIMULATED_METER_LABEL,
        )


class ManualMeterProvider(SimulatedMeterProvider):
    """Live cost estimated via simulated rate until host enters verified final kWh at completion."""

    mode = "manual"
    is_estimated = True
    label = SIMULATED_METER_LABEL


class OcppMeterProvider(MeterProvider):
    """Placeholder interface for real hardware telemetry via OCPP 1.6J/2.0.1 or smart meters."""

    mode = "ocpp"
    is_estimated = False
    label = "Live OCPP hardware meter (not connected)"

    def read_delta(
        self,
        *,
        charger_kw: float,
        vehicle_max_kw: float,
        elapsed_seconds: float,
        previously_metered_kwh: float,
    ) -> MeterReading:
        # TODO: Connect OCPP WebSocket CSMS / smart meter telemetry when EVSE hardware is provisioned.
        raise NotImplementedError(
            "Real charger readings require OCPP or a smart meter/plug, which is not connected yet."
        )


def resolve_meter_mode(settings: Optional[dict[str, Any]] = None) -> str:
    if settings and str(settings.get("meter_mode", "")).strip().lower() in METER_MODES:
        return str(settings["meter_mode"]).strip().lower()
    env_mode = os.environ.get("METER_MODE", "").strip().lower()
    if env_mode in METER_MODES:
        return env_mode
    return "simulated"


def get_meter_provider(mode: str) -> MeterProvider:
    norm = str(mode or "simulated").strip().lower()
    if norm == "manual":
        return ManualMeterProvider()
    if norm == "ocpp":
        return OcppMeterProvider()
    return SimulatedMeterProvider()
