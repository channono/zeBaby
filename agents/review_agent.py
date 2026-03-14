"""
Review Agent.

Validates a configured Zenon project against PMS/EMS best practices
and compliance rules.  Produces a structured review report with
pass/fail findings, severity ratings, and remediation suggestions.

The agent self-learns by tracking which findings were most common
across past projects so it can highlight the most impactful checks.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any

from zenon.project import ZenonProject, ProjectType, ProjectStatus
from zenon.pms.config import PMSBestPractices
from zenon.ems.config import EMSBestPractices
from .base_agent import BaseAgent

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Review finding data model
# ---------------------------------------------------------------------------

@dataclass
class ReviewFinding:
    """A single review finding (pass or fail)."""
    check_id: str
    category: str
    description: str
    severity: str          # "critical" | "high" | "medium" | "low" | "info"
    passed: bool
    remediation: str = ""
    details: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "check_id": self.check_id,
            "category": self.category,
            "description": self.description,
            "severity": self.severity,
            "passed": self.passed,
            "remediation": self.remediation,
            "details": self.details,
        }


# ---------------------------------------------------------------------------
# Review Agent
# ---------------------------------------------------------------------------

class ReviewAgent(BaseAgent):
    """
    Reviews a configured Zenon project.

    Checks
    ------
    * Security — TLS, RBAC, audit trail
    * Redundancy — hot-standby settings
    * Historian — retention policy
    * Communication drivers — required protocols present
    * Scan cycles — within recommended bounds
    * HMI screens — mandatory screens present
    * PMS-specific: IEC 61850 port, GOOSE publisher
    * EMS-specific: ISO 50001 KPI list, power-factor threshold
    """

    def __init__(self, experience_dir: str | None = None) -> None:
        super().__init__("ReviewAgent", experience_dir=experience_dir)
        # Track finding frequencies for self-learning
        self._finding_counts: dict[str, int] = {}

    # -------------------------------------------------------------------
    # Core execution
    # -------------------------------------------------------------------

    def execute(self, project: ZenonProject, **kwargs: Any) -> dict[str, Any]:
        logger.info("[%s] Reviewing project '%s'", self.name, project.name)

        if project.project_type == ProjectType.PMS:
            config_dict = project.metadata.get("pms_config", {})
            findings = self._review_pms(config_dict)
        elif project.project_type == ProjectType.EMS:
            config_dict = project.metadata.get("ems_config", {})
            findings = self._review_ems(config_dict)
        else:
            raise ValueError(f"Unsupported project type: {project.project_type}")

        # Common checks for both types
        findings += self._review_common(config_dict, project.project_type)

        passed = [f for f in findings if f.passed]
        failed = [f for f in findings if not f.passed]
        critical_failures = [f for f in failed if f.severity == "critical"]

        overall_pass = len(critical_failures) == 0

        # Update experience-based finding frequency
        for f in failed:
            self._finding_counts[f.check_id] = (
                self._finding_counts.get(f.check_id, 0) + 1
            )

        report = {
            "overall_pass": overall_pass,
            "total_checks": len(findings),
            "passed_checks": len(passed),
            "failed_checks": len(failed),
            "critical_failures": len(critical_failures),
            "findings": [f.to_dict() for f in findings],
            "top_recurring_issues": self._top_recurring_issues(3),
        }

        project.update_metadata("review_report", report)
        project.update_metadata("reviewed_by", self.name)

        status = (
            ProjectStatus.REVIEWED if overall_pass else ProjectStatus.FAILED
        )
        project.transition_to(
            status,
            notes=(
                f"Review by {self.name}: "
                f"{len(passed)}/{len(findings)} checks passed."
            ),
        )

        logger.info(
            "[%s] Review complete — overall_pass=%s (%d/%d checks passed, %d critical)",
            self.name, overall_pass, len(passed), len(findings), len(critical_failures),
        )
        return {
            "success": overall_pass,
            "notes": (
                f"Review {'PASSED' if overall_pass else 'FAILED'}: "
                f"{len(passed)}/{len(findings)} checks passed."
            ),
            "report": report,
        }

    # -------------------------------------------------------------------
    # Common checks
    # -------------------------------------------------------------------

    def _review_common(
        self, cfg: dict[str, Any], project_type: ProjectType
    ) -> list[ReviewFinding]:
        findings: list[ReviewFinding] = []
        sec = cfg.get("security", {})

        findings.append(ReviewFinding(
            check_id="SEC-001",
            category="Security",
            description="TLS encryption enabled",
            severity="critical",
            passed=bool(sec.get("tls_enabled", False)),
            remediation="Enable TLS in the security configuration.",
        ))
        findings.append(ReviewFinding(
            check_id="SEC-002",
            category="Security",
            description="Audit trail enabled",
            severity="high",
            passed=bool(sec.get("audit_trail_enabled", False)),
            remediation="Enable the audit trail for compliance.",
        ))

        red = cfg.get("redundancy", {})
        findings.append(ReviewFinding(
            check_id="RED-001",
            category="Redundancy",
            description="Hot-standby redundancy configured",
            severity="high",
            passed=bool(red.get("hot_standby_enabled", False)),
            remediation="Configure hot-standby redundancy for production.",
        ))

        hist = cfg.get("historian", {})
        findings.append(ReviewFinding(
            check_id="HIST-001",
            category="Historian",
            description="Historian enabled",
            severity="high",
            passed=bool(hist.get("enabled", False)),
            remediation="Enable the historian to store process data.",
        ))

        screens: list[str] = cfg.get("screens", [])
        findings.append(ReviewFinding(
            check_id="HMI-001",
            category="HMI",
            description="At least one screen configured",
            severity="medium",
            passed=len(screens) > 0,
            remediation="Add HMI screens to the project.",
        ))

        return findings

    # -------------------------------------------------------------------
    # PMS-specific checks
    # -------------------------------------------------------------------

    def _review_pms(self, cfg: dict[str, Any]) -> list[ReviewFinding]:
        findings: list[ReviewFinding] = []

        # Drivers
        drivers: list[str] = cfg.get("drivers", [])
        has_iec61850 = any("61850" in d for d in drivers)
        findings.append(ReviewFinding(
            check_id="PMS-DRV-001",
            category="Communication",
            description="IEC 61850 driver configured",
            severity="critical",
            passed=has_iec61850,
            remediation="Add the IEC 61850 driver for substation communication.",
        ))
        has_opcua = any("OPC UA" in d or "OPC" in d for d in drivers)
        findings.append(ReviewFinding(
            check_id="PMS-DRV-002",
            category="Communication",
            description="OPC UA driver configured",
            severity="medium",
            passed=has_opcua,
            remediation="Add the OPC UA driver for northbound integration.",
        ))

        # Scan cycles
        scan = cfg.get("scan_cycles", {})
        fast_ms = scan.get("fast_ms", 9999)
        findings.append(ReviewFinding(
            check_id="PMS-SCAN-001",
            category="Performance",
            description=(
                f"Fast scan cycle ≤ {PMSBestPractices.SCAN_CYCLE_FAST_MS * 2}ms"
            ),
            severity="high",
            passed=fast_ms <= PMSBestPractices.SCAN_CYCLE_FAST_MS * 2,
            remediation=(
                f"Reduce fast scan cycle to ≤"
                f"{PMSBestPractices.SCAN_CYCLE_FAST_MS * 2}ms."
            ),
        ))

        # IEC 61850 settings
        iec = cfg.get("iec61850", {})
        findings.append(ReviewFinding(
            check_id="PMS-IEC-001",
            category="Protocol",
            description="IEC 61850 GOOSE publisher enabled",
            severity="medium",
            passed=bool(iec.get("goose_publisher_enabled", False)),
            remediation="Enable GOOSE publisher for protection signalling.",
        ))

        # Historian retention
        hist = cfg.get("historian", {})
        retention = hist.get("retention_days", 0)
        findings.append(ReviewFinding(
            check_id="PMS-HIST-001",
            category="Historian",
            description=(
                f"Historian retention ≥ {PMSBestPractices.HISTORIAN_RETENTION_DAYS} days"
            ),
            severity="medium",
            passed=retention >= PMSBestPractices.HISTORIAN_RETENTION_DAYS,
            remediation=(
                f"Set historian retention to ≥ "
                f"{PMSBestPractices.HISTORIAN_RETENTION_DAYS} days."
            ),
        ))

        return findings

    # -------------------------------------------------------------------
    # EMS-specific checks
    # -------------------------------------------------------------------

    def _review_ems(self, cfg: dict[str, Any]) -> list[ReviewFinding]:
        findings: list[ReviewFinding] = []

        # Protocols
        protocols: list[str] = cfg.get("protocols", [])
        has_dlms = any("DLMS" in p or "62056" in p for p in protocols)
        findings.append(ReviewFinding(
            check_id="EMS-PROTO-001",
            category="Communication",
            description="IEC 62056 DLMS/COSEM metering protocol configured",
            severity="high",
            passed=has_dlms,
            remediation="Add IEC 62056 DLMS/COSEM for smart-meter communication.",
        ))

        # ISO 50001 KPIs
        iso = cfg.get("iso50001", {})
        enpi_list: list[str] = iso.get("enpi_list", [])
        findings.append(ReviewFinding(
            check_id="EMS-ISO-001",
            category="ISO 50001",
            description="At least 5 EnPI KPIs configured",
            severity="high",
            passed=len(enpi_list) >= 5,
            remediation="Configure at least 5 Energy Performance Indicators.",
        ))

        pf_threshold = iso.get("power_factor_threshold", 0.0)
        findings.append(ReviewFinding(
            check_id="EMS-ISO-002",
            category="ISO 50001",
            description=(
                f"Power-factor threshold ≥ "
                f"{EMSBestPractices.DEFAULT_POWER_FACTOR_THRESHOLD}"
            ),
            severity="medium",
            passed=pf_threshold >= EMSBestPractices.DEFAULT_POWER_FACTOR_THRESHOLD,
            remediation=(
                f"Set power-factor threshold to ≥ "
                f"{EMSBestPractices.DEFAULT_POWER_FACTOR_THRESHOLD}."
            ),
        ))

        # Historian retention
        hist = cfg.get("historian", {})
        retention = hist.get("retention_days", 0)
        findings.append(ReviewFinding(
            check_id="EMS-HIST-001",
            category="Historian",
            description=(
                f"Historian retention ≥ {EMSBestPractices.HISTORIAN_RETENTION_DAYS} days"
            ),
            severity="medium",
            passed=retention >= EMSBestPractices.HISTORIAN_RETENTION_DAYS,
            remediation=(
                f"Set historian retention to ≥ "
                f"{EMSBestPractices.HISTORIAN_RETENTION_DAYS} days."
            ),
        ))

        # Reporting intervals
        rep = cfg.get("reporting", {})
        intervals: list[str] = rep.get("intervals", [])
        findings.append(ReviewFinding(
            check_id="EMS-REP-001",
            category="Reporting",
            description="15-minute interval reporting configured",
            severity="medium",
            passed="15min" in intervals,
            remediation="Add '15min' interval to the reporting configuration.",
        ))

        return findings

    # -------------------------------------------------------------------
    # Self-learning helpers
    # -------------------------------------------------------------------

    def _top_recurring_issues(self, n: int) -> list[dict[str, Any]]:
        """Return the *n* most frequently failing checks across all runs."""
        sorted_issues = sorted(
            self._finding_counts.items(), key=lambda x: x[1], reverse=True
        )
        return [{"check_id": cid, "occurrences": cnt} for cid, cnt in sorted_issues[:n]]

    def _update_heuristics(self, record: dict[str, Any]) -> None:
        """Extend base heuristics with review-specific metrics."""
        super()._update_heuristics(record)
        self._metrics["top_recurring_issues"] = self._top_recurring_issues(3)
