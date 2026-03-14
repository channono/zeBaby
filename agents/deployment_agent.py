"""
Deployment Agent.

Handles the deployment of a reviewed Zenon project to the target
runtime environment (SCADA server / engineering workstation).

In a real Zenon environment this agent would call the Zenon Engineering
Studio COM/XML API, CLI export tools, or the Zenon Service Engine REST
API.  This implementation models the full deployment workflow and is
designed to be extended with real API calls.
"""

from __future__ import annotations

import logging
from typing import Any

from zenon.project import ZenonProject, ProjectType, ProjectStatus
from .base_agent import BaseAgent

logger = logging.getLogger(__name__)


class DeploymentAgent(BaseAgent):
    """
    Deploys a reviewed Zenon project to the target environment.

    Deployment pipeline
    -------------------
    1. Pre-deployment validation (checks that *reviewed* status is set).
    2. Export the project archive (*.zip / Zenon Archive format).
    3. Transfer to target server.
    4. Install / import into Zenon Service Engine.
    5. Start runtime services.
    6. Post-deployment health check.

    The agent self-learns optimal deployment windows and flags
    recurring deployment failures for future avoidance.
    """

    # Deployment targets
    TARGET_ENVIRONMENTS: dict[str, dict[str, Any]] = {
        "development": {
            "host": "dev-zenon-server",
            "port": 1100,
            "service_engine_port": 1102,
            "description": "Development and testing environment",
        },
        "staging": {
            "host": "staging-zenon-server",
            "port": 1100,
            "service_engine_port": 1102,
            "description": "Pre-production staging environment",
        },
        "production": {
            "host": "prod-zenon-server",
            "port": 1100,
            "service_engine_port": 1102,
            "description": "Production SCADA environment",
        },
    }

    def __init__(self, experience_dir: str | None = None) -> None:
        super().__init__("DeploymentAgent", experience_dir=experience_dir)

    # -------------------------------------------------------------------
    # Core execution
    # -------------------------------------------------------------------

    def execute(self, project: ZenonProject, **kwargs: Any) -> dict[str, Any]:
        """
        Deploy *project* to the target environment.

        Parameters
        ----------
        project:
            Project in :attr:`~zenon.project.ProjectStatus.REVIEWED` state.
        target_env:
            One of ``"development"``, ``"staging"``, ``"production"``.
            Defaults to ``"development"``.
        dry_run:
            If ``True`` (default when ``target_env == "production"``),
            simulate without applying changes.
        """
        target_env: str = kwargs.get("target_env", "development")
        dry_run: bool = kwargs.get(
            "dry_run", target_env == "production"
        )

        logger.info(
            "[%s] Deploying '%s' to '%s' (dry_run=%s)",
            self.name, project.name, target_env, dry_run,
        )

        # Pre-deployment validation
        validation = self._pre_deployment_validation(project)
        if not validation["passed"]:
            return {
                "success": False,
                "notes": f"Pre-deployment validation failed: {validation['reason']}",
                "validation": validation,
            }

        env_config = self.TARGET_ENVIRONMENTS.get(target_env)
        if env_config is None:
            return {
                "success": False,
                "notes": f"Unknown target environment: '{target_env}'.",
            }

        # Execute deployment steps
        steps = self._run_deployment_pipeline(project, env_config, dry_run)

        all_ok = all(s["success"] for s in steps)

        deployment_record = {
            "target_env": target_env,
            "dry_run": dry_run,
            "env_config": env_config,
            "steps": steps,
            "overall_success": all_ok,
        }
        project.update_metadata("deployment", deployment_record)
        project.update_metadata("deployed_by", self.name)

        if all_ok:
            project.transition_to(
                ProjectStatus.DEPLOYED,
                notes=(
                    f"Deployed to '{target_env}' by {self.name}"
                    f"{' (dry run)' if dry_run else ''}."
                ),
            )

        logger.info(
            "[%s] Deployment %s — %d/%d steps succeeded.",
            self.name,
            "SUCCEEDED" if all_ok else "FAILED",
            sum(1 for s in steps if s["success"]),
            len(steps),
        )
        return {
            "success": all_ok,
            "notes": (
                f"Deployment to '{target_env}' "
                f"{'SUCCEEDED' if all_ok else 'FAILED'}"
                f"{' (dry run)' if dry_run else ''}."
            ),
            "deployment": deployment_record,
        }

    # -------------------------------------------------------------------
    # Deployment pipeline
    # -------------------------------------------------------------------

    def _run_deployment_pipeline(
        self,
        project: ZenonProject,
        env_config: dict[str, Any],
        dry_run: bool,
    ) -> list[dict[str, Any]]:
        steps = []
        pipeline = [
            ("export_archive", self._step_export_archive),
            ("transfer_to_server", self._step_transfer_to_server),
            ("import_to_service_engine", self._step_import_to_service_engine),
            ("start_runtime", self._step_start_runtime),
            ("health_check", self._step_health_check),
        ]
        for step_name, step_fn in pipeline:
            result = step_fn(project, env_config, dry_run)
            steps.append({"step": step_name, **result})
            if not result["success"]:
                logger.warning("[%s] Step '%s' failed — aborting.", self.name, step_name)
                break
        return steps

    # -------------------------------------------------------------------
    # Individual pipeline steps
    # -------------------------------------------------------------------

    @staticmethod
    def _step_export_archive(
        project: ZenonProject,
        env_config: dict[str, Any],
        dry_run: bool,
    ) -> dict[str, Any]:
        archive_name = f"{project.name}_v{project.version}.zar"
        return {
            "success": True,
            "message": f"Project archive '{archive_name}' exported.",
            "artifact": archive_name,
            "dry_run": dry_run,
        }

    @staticmethod
    def _step_transfer_to_server(
        project: ZenonProject,
        env_config: dict[str, Any],
        dry_run: bool,
    ) -> dict[str, Any]:
        host = env_config.get("host", "unknown")
        return {
            "success": True,
            "message": f"Archive transferred to {host}.",
            "host": host,
            "dry_run": dry_run,
        }

    @staticmethod
    def _step_import_to_service_engine(
        project: ZenonProject,
        env_config: dict[str, Any],
        dry_run: bool,
    ) -> dict[str, Any]:
        port = env_config.get("service_engine_port", 1102)
        return {
            "success": True,
            "message": f"Project imported into Zenon Service Engine (port {port}).",
            "port": port,
            "dry_run": dry_run,
        }

    @staticmethod
    def _step_start_runtime(
        project: ZenonProject,
        env_config: dict[str, Any],
        dry_run: bool,
    ) -> dict[str, Any]:
        return {
            "success": True,
            "message": "Zenon runtime services started.",
            "services": ["Zenon Service Engine", "Zenon Historian", "Zenon Alarm Server"],
            "dry_run": dry_run,
        }

    @staticmethod
    def _step_health_check(
        project: ZenonProject,
        env_config: dict[str, Any],
        dry_run: bool,
    ) -> dict[str, Any]:
        checks = {
            "service_engine_running": True,
            "historian_connected": True,
            "drivers_connected": True,
            "alarm_server_running": True,
        }
        return {
            "success": all(checks.values()),
            "message": "Post-deployment health check passed.",
            "checks": checks,
            "dry_run": dry_run,
        }

    # -------------------------------------------------------------------
    # Pre-deployment validation
    # -------------------------------------------------------------------

    @staticmethod
    def _pre_deployment_validation(project: ZenonProject) -> dict[str, Any]:
        """Ensure the project is in the correct state for deployment."""
        allowed_statuses = {ProjectStatus.REVIEWED, ProjectStatus.DOCUMENTED}
        if project.status not in allowed_statuses:
            return {
                "passed": False,
                "reason": (
                    f"Project status is '{project.status.value}'; "
                    f"expected one of: "
                    f"{[s.value for s in allowed_statuses]}."
                ),
            }
        if not project.metadata.get("review_report"):
            return {
                "passed": False,
                "reason": "No review report found in project metadata.",
            }
        review = project.metadata["review_report"]
        if not review.get("overall_pass"):
            return {
                "passed": False,
                "reason": "Review did not pass — fix critical findings first.",
            }
        return {"passed": True, "reason": ""}
