"""
Energy Management System (EMS) configuration and best-practice templates.

These definitions guide the ConfigurationAgent when it builds
a Zenon EMS project from scratch.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


# ---------------------------------------------------------------------------
# Best-practice constants
# ---------------------------------------------------------------------------

class EMSBestPractices:
    """
    Zenon EMS best-practice defaults.

    References
    ----------
    * COPA-DATA Zenon Energy Edition application note
    * ISO 50001 energy management standard
    * IEC 61968-9 meter reading and control
    * IEC 62056 DLMS/COSEM meter protocol
    """

    # Metering scan cycles (milliseconds)
    SCAN_CYCLE_REALTIME_MS: int = 500
    SCAN_CYCLE_INTERVAL_MS: int = 15 * 60 * 1000   # 15-minute interval data
    SCAN_CYCLE_DAILY_MS: int = 24 * 60 * 60 * 1000  # Daily aggregation

    # Historian
    HISTORIAN_RETENTION_DAYS: int = 365 * 10  # 10-year metering data default

    # ISO 50001 energy performance indicators
    DEFAULT_ENPI_LIST: tuple[str, ...] = (
        "Specific Energy Consumption (SEC)",
        "Energy Intensity",
        "Carbon Intensity",
        "Peak Demand",
        "Load Factor",
        "Power Factor",
        "Renewable Energy Ratio",
    )

    # Alert thresholds (configurable per project)
    DEFAULT_PEAK_DEMAND_THRESHOLD_KW: float = 5_000.0
    DEFAULT_POWER_FACTOR_THRESHOLD: float = 0.92

    # Metering protocols
    RECOMMENDED_PROTOCOLS: tuple[str, ...] = (
        "IEC 62056 DLMS/COSEM",
        "Modbus TCP",
        "IEC 60870-5-104",
        "OPC UA",
        "M-Bus",
    )

    # Standard EMS screens
    STANDARD_SCREENS: tuple[str, ...] = (
        "Energy Dashboard",
        "Consumption Overview",
        "Demand Management",
        "Renewable Sources",
        "Carbon Footprint",
        "Cost Analysis",
        "ISO 50001 KPI Report",
        "Sankey Diagram",
    )

    # Reporting
    REPORT_INTERVALS: tuple[str, ...] = ("15min", "hourly", "daily", "monthly", "annual")

    # Security
    ROLE_BASED_ACCESS: bool = True
    AUDIT_TRAIL_ENABLED: bool = True
    TLS_ENABLED: bool = True

    # Redundancy
    HOT_STANDBY_ENABLED: bool = True


# ---------------------------------------------------------------------------
# EMS configuration dataclass
# ---------------------------------------------------------------------------

@dataclass
class EMSConfig:
    """
    Runtime configuration for a Zenon Energy Management System project.

    The ConfigurationAgent populates this dataclass and stores it in the
    project's metadata under the key ``ems_config``.
    """

    project_name: str
    site_name: str = "Site_01"

    # Energy sources
    energy_sources: list[str] = field(
        default_factory=lambda: [
            "Grid",
            "Solar PV",
            "Wind",
            "Battery Storage",
            "Diesel Generator",
        ]
    )

    # Metering
    scan_cycle_realtime_ms: int = EMSBestPractices.SCAN_CYCLE_REALTIME_MS
    scan_cycle_interval_ms: int = EMSBestPractices.SCAN_CYCLE_INTERVAL_MS

    # Protocols
    protocols: list[str] = field(
        default_factory=lambda: list(EMSBestPractices.RECOMMENDED_PROTOCOLS)
    )

    # Historian
    historian_enabled: bool = True
    historian_retention_days: int = EMSBestPractices.HISTORIAN_RETENTION_DAYS

    # ISO 50001 / KPI
    enpi_list: list[str] = field(
        default_factory=lambda: list(EMSBestPractices.DEFAULT_ENPI_LIST)
    )
    peak_demand_threshold_kw: float = (
        EMSBestPractices.DEFAULT_PEAK_DEMAND_THRESHOLD_KW
    )
    power_factor_threshold: float = EMSBestPractices.DEFAULT_POWER_FACTOR_THRESHOLD

    # Alarms / alerts
    alarm_groups: list[str] = field(
        default_factory=lambda: [
            "Peak Demand Exceeded",
            "Low Power Factor",
            "Meter Communication Failure",
            "Energy Budget Exceeded",
            "Renewable Generation Low",
        ]
    )

    # HMI screens
    screens: list[str] = field(
        default_factory=lambda: list(EMSBestPractices.STANDARD_SCREENS)
    )

    # Reporting
    report_intervals: list[str] = field(
        default_factory=lambda: list(EMSBestPractices.REPORT_INTERVALS)
    )

    # Redundancy / security
    hot_standby_enabled: bool = EMSBestPractices.HOT_STANDBY_ENABLED
    tls_enabled: bool = EMSBestPractices.TLS_ENABLED
    audit_trail_enabled: bool = EMSBestPractices.AUDIT_TRAIL_ENABLED

    # Extra/custom parameters (populated by agents at runtime)
    extra: dict[str, Any] = field(default_factory=dict)

    # -------------------------------------------------------------------
    # Serialisation helpers
    # -------------------------------------------------------------------

    def to_dict(self) -> dict[str, Any]:
        """Return a plain-dict representation."""
        return {
            "project_name": self.project_name,
            "site_name": self.site_name,
            "energy_sources": self.energy_sources,
            "scan_cycles": {
                "realtime_ms": self.scan_cycle_realtime_ms,
                "interval_ms": self.scan_cycle_interval_ms,
            },
            "protocols": self.protocols,
            "historian": {
                "enabled": self.historian_enabled,
                "retention_days": self.historian_retention_days,
            },
            "iso50001": {
                "enpi_list": self.enpi_list,
                "peak_demand_threshold_kw": self.peak_demand_threshold_kw,
                "power_factor_threshold": self.power_factor_threshold,
            },
            "alarm_groups": self.alarm_groups,
            "screens": self.screens,
            "reporting": {
                "intervals": self.report_intervals,
            },
            "redundancy": {
                "hot_standby_enabled": self.hot_standby_enabled,
            },
            "security": {
                "tls_enabled": self.tls_enabled,
                "audit_trail_enabled": self.audit_trail_enabled,
            },
            "extra": self.extra,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "EMSConfig":
        """Reconstruct from a plain-dict (e.g. loaded from YAML/JSON)."""
        cfg = cls(project_name=data["project_name"])
        cfg.site_name = data.get("site_name", cfg.site_name)
        cfg.energy_sources = data.get("energy_sources", cfg.energy_sources)
        scan = data.get("scan_cycles", {})
        cfg.scan_cycle_realtime_ms = scan.get("realtime_ms", cfg.scan_cycle_realtime_ms)
        cfg.scan_cycle_interval_ms = scan.get("interval_ms", cfg.scan_cycle_interval_ms)
        cfg.protocols = data.get("protocols", cfg.protocols)
        hist = data.get("historian", {})
        cfg.historian_enabled = hist.get("enabled", cfg.historian_enabled)
        cfg.historian_retention_days = hist.get(
            "retention_days", cfg.historian_retention_days
        )
        iso = data.get("iso50001", {})
        cfg.enpi_list = iso.get("enpi_list", cfg.enpi_list)
        cfg.peak_demand_threshold_kw = iso.get(
            "peak_demand_threshold_kw", cfg.peak_demand_threshold_kw
        )
        cfg.power_factor_threshold = iso.get(
            "power_factor_threshold", cfg.power_factor_threshold
        )
        cfg.alarm_groups = data.get("alarm_groups", cfg.alarm_groups)
        cfg.screens = data.get("screens", cfg.screens)
        rep = data.get("reporting", {})
        cfg.report_intervals = rep.get("intervals", cfg.report_intervals)
        red = data.get("redundancy", {})
        cfg.hot_standby_enabled = red.get("hot_standby_enabled", cfg.hot_standby_enabled)
        sec = data.get("security", {})
        cfg.tls_enabled = sec.get("tls_enabled", cfg.tls_enabled)
        cfg.audit_trail_enabled = sec.get("audit_trail_enabled", cfg.audit_trail_enabled)
        cfg.extra = data.get("extra", {})
        return cfg
