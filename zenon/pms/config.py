"""
Power Management System (PMS) configuration and best-practice templates.

These definitions guide the ConfigurationAgent when it builds
a Zenon PMS project from scratch.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


# ---------------------------------------------------------------------------
# Best-practice constants
# ---------------------------------------------------------------------------

class PMSBestPractices:
    """
    Zenon PMS best-practice defaults.

    References
    ----------
    * COPA-DATA Zenon Power Management application note
    * IEC 61850 / IEC 61968 / IEC 61970 CIM integration guide
    * ISO 50001 energy efficiency guidelines (power layer)
    """

    # Scan cycles (milliseconds)
    SCAN_CYCLE_FAST_MS: int = 100       # Protection signals
    SCAN_CYCLE_NORMAL_MS: int = 1_000   # Analogue measurements
    SCAN_CYCLE_SLOW_MS: int = 10_000    # Status / KPI values

    # Historian retention
    HISTORIAN_RETENTION_DAYS: int = 365 * 5  # 5-year default

    # Alarm priorities  (0 = highest)
    ALARM_PRIORITY_CRITICAL: int = 0
    ALARM_PRIORITY_HIGH: int = 1
    ALARM_PRIORITY_MEDIUM: int = 2
    ALARM_PRIORITY_LOW: int = 3

    # IEC 61850 protocol defaults
    IEC61850_DEFAULT_PORT: int = 102
    GOOSE_PUBLISHER_ENABLED: bool = True
    SAMPLED_VALUES_ENABLED: bool = True

    # Redundancy
    HOT_STANDBY_ENABLED: bool = True
    FAILOVER_TIMEOUT_SEC: int = 5

    # Security
    ROLE_BASED_ACCESS: bool = True
    AUDIT_TRAIL_ENABLED: bool = True
    TLS_ENABLED: bool = True

    # Recommended drivers
    RECOMMENDED_DRIVERS: tuple[str, ...] = (
        "IEC 61850",
        "IEC 60870-5-104",
        "DNP3",
        "Modbus TCP",
        "OPC UA",
    )

    # Zenon PMS standard screens
    STANDARD_SCREENS: tuple[str, ...] = (
        "Single Line Diagram",
        "Substation Overview",
        "Fault Recorder",
        "Load Flow",
        "Alarm Overview",
        "Historical Trend",
        "Report Generator",
    )


# ---------------------------------------------------------------------------
# PMS configuration dataclass
# ---------------------------------------------------------------------------

@dataclass
class PMSConfig:
    """
    Runtime configuration for a Zenon Power Management System project.

    The ConfigurationAgent populates this dataclass and stores it in the
    project's metadata under the key ``pms_config``.
    """

    project_name: str
    substation_name: str = "Substation_01"
    voltage_levels_kv: list[float] = field(
        default_factory=lambda: [400.0, 220.0, 110.0, 33.0, 11.0]
    )

    # Scan cycles (ms)
    scan_cycle_fast_ms: int = PMSBestPractices.SCAN_CYCLE_FAST_MS
    scan_cycle_normal_ms: int = PMSBestPractices.SCAN_CYCLE_NORMAL_MS
    scan_cycle_slow_ms: int = PMSBestPractices.SCAN_CYCLE_SLOW_MS

    # Communication drivers
    drivers: list[str] = field(
        default_factory=lambda: list(PMSBestPractices.RECOMMENDED_DRIVERS)
    )

    # Historian
    historian_enabled: bool = True
    historian_retention_days: int = PMSBestPractices.HISTORIAN_RETENTION_DAYS

    # Alarms
    alarm_groups: list[str] = field(
        default_factory=lambda: [
            "Protection Trip",
            "Equipment Fault",
            "Communication Failure",
            "Process Alarm",
            "System Alarm",
        ]
    )

    # Screens / HMI
    screens: list[str] = field(
        default_factory=lambda: list(PMSBestPractices.STANDARD_SCREENS)
    )

    # Redundancy / security
    hot_standby_enabled: bool = PMSBestPractices.HOT_STANDBY_ENABLED
    failover_timeout_sec: int = PMSBestPractices.FAILOVER_TIMEOUT_SEC
    tls_enabled: bool = PMSBestPractices.TLS_ENABLED
    audit_trail_enabled: bool = PMSBestPractices.AUDIT_TRAIL_ENABLED

    # IEC 61850 specific
    iec61850_port: int = PMSBestPractices.IEC61850_DEFAULT_PORT
    goose_publisher_enabled: bool = PMSBestPractices.GOOSE_PUBLISHER_ENABLED

    # Extra/custom parameters (populated by agents at runtime)
    extra: dict[str, Any] = field(default_factory=dict)

    # -------------------------------------------------------------------
    # Serialisation helpers
    # -------------------------------------------------------------------

    def to_dict(self) -> dict[str, Any]:
        """Return a plain-dict representation."""
        return {
            "project_name": self.project_name,
            "substation_name": self.substation_name,
            "voltage_levels_kv": self.voltage_levels_kv,
            "scan_cycles": {
                "fast_ms": self.scan_cycle_fast_ms,
                "normal_ms": self.scan_cycle_normal_ms,
                "slow_ms": self.scan_cycle_slow_ms,
            },
            "drivers": self.drivers,
            "historian": {
                "enabled": self.historian_enabled,
                "retention_days": self.historian_retention_days,
            },
            "alarm_groups": self.alarm_groups,
            "screens": self.screens,
            "redundancy": {
                "hot_standby_enabled": self.hot_standby_enabled,
                "failover_timeout_sec": self.failover_timeout_sec,
            },
            "security": {
                "tls_enabled": self.tls_enabled,
                "audit_trail_enabled": self.audit_trail_enabled,
            },
            "iec61850": {
                "port": self.iec61850_port,
                "goose_publisher_enabled": self.goose_publisher_enabled,
            },
            "extra": self.extra,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "PMSConfig":
        """Reconstruct from a plain-dict (e.g. loaded from YAML/JSON)."""
        cfg = cls(project_name=data["project_name"])
        cfg.substation_name = data.get("substation_name", cfg.substation_name)
        cfg.voltage_levels_kv = data.get("voltage_levels_kv", cfg.voltage_levels_kv)
        scan = data.get("scan_cycles", {})
        cfg.scan_cycle_fast_ms = scan.get("fast_ms", cfg.scan_cycle_fast_ms)
        cfg.scan_cycle_normal_ms = scan.get("normal_ms", cfg.scan_cycle_normal_ms)
        cfg.scan_cycle_slow_ms = scan.get("slow_ms", cfg.scan_cycle_slow_ms)
        cfg.drivers = data.get("drivers", cfg.drivers)
        hist = data.get("historian", {})
        cfg.historian_enabled = hist.get("enabled", cfg.historian_enabled)
        cfg.historian_retention_days = hist.get(
            "retention_days", cfg.historian_retention_days
        )
        cfg.alarm_groups = data.get("alarm_groups", cfg.alarm_groups)
        cfg.screens = data.get("screens", cfg.screens)
        red = data.get("redundancy", {})
        cfg.hot_standby_enabled = red.get("hot_standby_enabled", cfg.hot_standby_enabled)
        cfg.failover_timeout_sec = red.get("failover_timeout_sec", cfg.failover_timeout_sec)
        sec = data.get("security", {})
        cfg.tls_enabled = sec.get("tls_enabled", cfg.tls_enabled)
        cfg.audit_trail_enabled = sec.get("audit_trail_enabled", cfg.audit_trail_enabled)
        iec = data.get("iec61850", {})
        cfg.iec61850_port = iec.get("port", cfg.iec61850_port)
        cfg.goose_publisher_enabled = iec.get(
            "goose_publisher_enabled", cfg.goose_publisher_enabled
        )
        cfg.extra = data.get("extra", {})
        return cfg
