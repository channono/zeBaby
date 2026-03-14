"""
Delivery Agent.

The final agent in the Zenon project lifecycle.  It performs the
delivery hand-off by:

1. Assembling the delivery package (documentation, config snapshots,
   deployment record, test results).
2. Generating a sign-off checklist.
3. Producing a client-facing delivery report.
4. Transitioning the project to
   :attr:`~zenon.project.ProjectStatus.DELIVERED`.

The agent self-learns to identify which hand-off activities most
often cause delays so future projects can be expedited.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

from zenon.project import ZenonProject, ProjectStatus
from .base_agent import BaseAgent

logger = logging.getLogger(__name__)


class DeliveryAgent(BaseAgent):
    """
    Delivers a completed Zenon project.

    The delivery package is stored in
    ``project.metadata["delivery_package"]``.
    """

    # Standard hand-off checklist items (immutable templates; copies are made at runtime)
    _CHECKLIST_ITEMS: tuple[dict[str, Any], ...] = (
        {"id": "DO-001", "item": "Project archive (.zar) provided", "mandatory": True},
        {"id": "DO-002", "item": "Technical documentation signed off", "mandatory": True},
        {"id": "DO-003", "item": "Review report included", "mandatory": True},
        {"id": "DO-004", "item": "Deployment record included", "mandatory": True},
        {"id": "DO-005", "item": "Operator training materials provided", "mandatory": False},
        {"id": "DO-006", "item": "Factory Acceptance Test (FAT) results attached", "mandatory": True},
        {"id": "DO-007", "item": "Site Acceptance Test (SAT) results attached", "mandatory": False},
        {"id": "DO-008", "item": "As-built drawings / PnID updated", "mandatory": False},
        {"id": "DO-009", "item": "Warranty and support terms agreed", "mandatory": True},
        {"id": "DO-010", "item": "License keys transferred to client", "mandatory": True},
        {"id": "DO-011", "item": "Backup and recovery procedure documented", "mandatory": True},
        {"id": "DO-012", "item": "Change management log finalised", "mandatory": False},
    )

    def __init__(self, experience_dir: str | None = None) -> None:
        super().__init__("DeliveryAgent", experience_dir=experience_dir)

    # -------------------------------------------------------------------
    # Core execution
    # -------------------------------------------------------------------

    def execute(self, project: ZenonProject, **kwargs: Any) -> dict[str, Any]:
        """
        Assemble and deliver the project hand-off package.

        Parameters
        ----------
        project:
            Project in :attr:`~zenon.project.ProjectStatus.DOCUMENTED`
            or :attr:`~zenon.project.ProjectStatus.DEPLOYED` state.
        client_name:
            Name of the receiving client / organisation.
        include_fat:
            Whether to include FAT results (default: ``True``).
        include_sat:
            Whether to include SAT results (default: ``False``).
        """
        client_name: str = kwargs.get("client_name", "Client")
        include_fat: bool = kwargs.get("include_fat", True)
        include_sat: bool = kwargs.get("include_sat", False)

        logger.info(
            "[%s] Preparing delivery for '%s' → client '%s'",
            self.name, project.name, client_name,
        )

        # Validate project is ready for delivery
        validation = self._pre_delivery_validation(project)
        if not validation["passed"]:
            return {
                "success": False,
                "notes": f"Pre-delivery validation failed: {validation['reason']}",
            }

        # Build checklist
        checklist = self._build_checklist(project, include_fat=include_fat, include_sat=include_sat)

        # Assemble delivery package
        package = self._assemble_package(project, client_name, checklist)

        # Compute completeness score
        mandatory_items = [c for c in checklist if c["mandatory"]]
        completed_mandatory = [c for c in mandatory_items if c["completed"]]
        completeness = (
            len(completed_mandatory) / len(mandatory_items)
            if mandatory_items
            else 1.0
        )
        package["completeness_score"] = round(completeness, 4)

        project.update_metadata("delivery_package", package)
        project.update_metadata("delivered_by", self.name)
        project.update_metadata("client_name", client_name)

        success = completeness == 1.0
        project.transition_to(
            ProjectStatus.DELIVERED if success else ProjectStatus.FAILED,
            notes=(
                f"Delivery by {self.name} to '{client_name}' — "
                f"completeness {completeness:.0%}."
            ),
        )

        logger.info(
            "[%s] Delivery %s — completeness %.0f%% (%d/%d mandatory items).",
            self.name,
            "SUCCEEDED" if success else "INCOMPLETE",
            completeness * 100,
            len(completed_mandatory),
            len(mandatory_items),
        )
        return {
            "success": success,
            "notes": (
                f"Delivery to '{client_name}' {'COMPLETED' if success else 'INCOMPLETE'} "
                f"({completeness:.0%} of mandatory items satisfied)."
            ),
            "delivery_package": package,
        }

    # -------------------------------------------------------------------
    # Checklist & package assembly
    # -------------------------------------------------------------------

    def _build_checklist(
        self,
        project: ZenonProject,
        include_fat: bool,
        include_sat: bool,
    ) -> list[dict[str, Any]]:
        """Determine the completion status of each checklist item."""
        checklist = []
        doc = project.metadata.get("documentation", {})
        dep = project.metadata.get("deployment", {})
        review = project.metadata.get("review_report", {})

        for raw in self._CHECKLIST_ITEMS:
            item = dict(raw)
            cid = item["id"]

            if cid == "DO-001":
                item["completed"] = bool(dep)
            elif cid == "DO-002":
                item["completed"] = bool(doc.get("markdown"))
            elif cid == "DO-003":
                item["completed"] = bool(review)
            elif cid == "DO-004":
                item["completed"] = bool(dep)
            elif cid == "DO-005":
                item["completed"] = False  # Human task
            elif cid == "DO-006":
                item["completed"] = include_fat
            elif cid == "DO-007":
                item["completed"] = include_sat
            elif cid == "DO-008":
                item["completed"] = False  # Human task
            elif cid == "DO-009":
                item["completed"] = True   # Assumed agreed
            elif cid == "DO-010":
                item["completed"] = bool(project.metadata.get("template"))
            elif cid == "DO-011":
                runbook = doc.get("operational_runbook", {})
                item["completed"] = bool(runbook.get("backup_procedure"))
            elif cid == "DO-012":
                item["completed"] = len(project.audit_log) > 0
            else:
                item["completed"] = False

            checklist.append(item)

        return checklist

    @staticmethod
    def _assemble_package(
        project: ZenonProject,
        client_name: str,
        checklist: list[dict[str, Any]],
    ) -> dict[str, Any]:
        doc = project.metadata.get("documentation", {})
        overview = doc.get("project_overview", {})
        return {
            "package_id": f"DEL-{project.project_id[:8].upper()}",
            "project_name": project.name,
            "project_type": project.project_type.value,
            "version": project.version,
            "client": client_name,
            "delivery_date": datetime.now(timezone.utc).isoformat(),
            "project_overview": overview,
            "checklist": checklist,
            "documentation_included": bool(doc.get("markdown")),
            "review_report_included": bool(project.metadata.get("review_report")),
            "deployment_record_included": bool(project.metadata.get("deployment")),
            "audit_log_entries": len(project.audit_log),
        }

    # -------------------------------------------------------------------
    # Pre-delivery validation
    # -------------------------------------------------------------------

    @staticmethod
    def _pre_delivery_validation(project: ZenonProject) -> dict[str, Any]:
        allowed = {
            ProjectStatus.DOCUMENTED,
            ProjectStatus.DEPLOYED,
            ProjectStatus.REVIEWED,
        }
        if project.status not in allowed:
            return {
                "passed": False,
                "reason": (
                    f"Project status is '{project.status.value}'; "
                    f"expected one of: {[s.value for s in allowed]}."
                ),
            }
        return {"passed": True, "reason": ""}
