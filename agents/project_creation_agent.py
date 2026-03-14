"""
Project Creation Agent.

Responsible for initialising a new Zenon project with the correct
metadata, folder structure, and baseline settings for either a
Power Management System (PMS) or Energy Management System (EMS).
"""

from __future__ import annotations

import logging
from typing import Any

from zenon.project import ZenonProject, ProjectType, ProjectStatus
from .base_agent import BaseAgent

logger = logging.getLogger(__name__)


class ProjectCreationAgent(BaseAgent):
    """
    Creates and initialises a Zenon project.

    The agent applies self-learned heuristics to select the best
    baseline template for the given project type.  On the first run
    it uses hard-coded best-practice defaults; subsequent runs refine
    the choices based on accumulated experience.

    Supported project types
    -----------------------
    * :attr:`~zenon.project.ProjectType.PMS` — Power Management System
    * :attr:`~zenon.project.ProjectType.EMS` — Energy Management System
    """

    # Template metadata applied during project creation
    _PMS_TEMPLATE: dict[str, Any] = {
        "zenon_application": "Zenon Supervisor",
        "zenon_edition": "Power Solutions Edition",
        "base_version": "8.20",
        "target_platform": "Windows Server 2022",
        "redundancy_mode": "Hot Standby",
        "networking": "IEC 61850 + OPC UA",
        "default_screen_resolution": "1920x1080",
        "max_variables": 500_000,
        "max_alarms": 50_000,
        "recommended_hardware": {
            "cpu_cores": 8,
            "ram_gb": 32,
            "storage_gb": 500,
        },
    }

    _EMS_TEMPLATE: dict[str, Any] = {
        "zenon_application": "Zenon Supervisor",
        "zenon_edition": "Energy Edition",
        "base_version": "8.20",
        "target_platform": "Windows Server 2022",
        "redundancy_mode": "Hot Standby",
        "networking": "Modbus TCP + IEC 62056 DLMS/COSEM + OPC UA",
        "default_screen_resolution": "1920x1080",
        "max_variables": 250_000,
        "max_alarms": 25_000,
        "iso_standards": ["ISO 50001", "IEC 61968"],
        "recommended_hardware": {
            "cpu_cores": 4,
            "ram_gb": 16,
            "storage_gb": 1_000,
        },
    }

    def __init__(self, experience_dir: str | None = None) -> None:
        super().__init__("ProjectCreationAgent", experience_dir=experience_dir)

    # -------------------------------------------------------------------
    # Core execution
    # -------------------------------------------------------------------

    def execute(self, project: ZenonProject, **kwargs: Any) -> dict[str, Any]:
        """
        Initialise *project* with baseline templates and metadata.

        The agent chooses the appropriate template for the project type,
        applies learned refinements from previous runs, and transitions
        the project to :attr:`~zenon.project.ProjectStatus.CREATED`.
        """
        logger.info(
            "[%s] Creating project '%s' (type=%s)",
            self.name, project.name, project.project_type.value,
        )

        template = self._select_template(project.project_type)

        # Apply learned adjustments (e.g. hardware sizing from past projects)
        template = self._apply_learned_adjustments(template, project.project_type)

        # Populate project metadata
        project.update_metadata("template", template)
        project.update_metadata("created_by", self.name)
        project.update_metadata(
            "project_structure",
            self._build_project_structure(project),
        )

        # Record transition
        project.transition_to(
            ProjectStatus.CREATED,
            notes=f"Initialised by {self.name} using "
                  f"{template['zenon_edition']} template.",
        )

        logger.info("[%s] Project '%s' created.", self.name, project.name)
        return {
            "success": True,
            "notes": (
                f"Project '{project.name}' created with "
                f"{template['zenon_edition']} template."
            ),
            "template_applied": template["zenon_edition"],
        }

    # -------------------------------------------------------------------
    # Helpers
    # -------------------------------------------------------------------

    def _select_template(self, project_type: ProjectType) -> dict[str, Any]:
        """Return a deep copy of the best-fit template for *project_type*."""
        import copy

        if project_type == ProjectType.PMS:
            return copy.deepcopy(self._PMS_TEMPLATE)
        if project_type == ProjectType.EMS:
            return copy.deepcopy(self._EMS_TEMPLATE)
        raise ValueError(f"Unsupported project type: {project_type}")

    def _apply_learned_adjustments(
        self,
        template: dict[str, Any],
        project_type: ProjectType,
    ) -> dict[str, Any]:
        """
        Apply heuristics learned from past projects to refine the template.

        Currently adjusts hardware sizing recommendations based on the
        average variable counts observed in past successful projects.
        """
        # Look for past successful projects of the same type
        past = [
            e for e in self._experience
            if e.get("success") and e.get("project_type") == project_type.value
        ]
        if not past:
            return template

        # Example: if we had failures, be more conservative
        failure_rate = 1.0 - self._metrics.get("success_rate", 1.0)
        if failure_rate > 0.2:
            logger.info(
                "[%s] High failure rate (%.0f%%) — applying conservative sizing.",
                self.name, failure_rate * 100,
            )
            hw = template.setdefault("recommended_hardware", {})
            hw["ram_gb"] = int(hw.get("ram_gb", 16) * 1.5)
            hw["storage_gb"] = int(hw.get("storage_gb", 500) * 1.5)

        return template

    @staticmethod
    def _build_project_structure(project: ZenonProject) -> dict[str, list[str]]:
        """Return the logical folder structure for the Zenon project."""
        base = [
            "Variables/",
            "Screens/",
            "Alarms/",
            "Recipes/",
            "Reports/",
            "Archives/",
            "Functions/",
            "Drivers/",
            "Security/",
        ]
        if project.project_type == ProjectType.PMS:
            base += [
                "OneLineDiagram/",
                "ProtectionRelays/",
                "FaultRecorder/",
                "LoadFlow/",
            ]
        elif project.project_type == ProjectType.EMS:
            base += [
                "EnergyDashboard/",
                "MeteringData/",
                "ISO50001/",
                "Reporting/",
                "CarbonTracking/",
            ]
        return {"folders": base}
