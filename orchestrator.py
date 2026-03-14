"""
Zenon AI Agent Orchestrator.

Coordinates the six specialised agents through the full Zenon project
lifecycle:

    ProjectCreation → Configuration → Review → Deployment
                   → Documentation → Delivery

The orchestrator supports:
* Sequential and configurable pipeline execution.
* Automatic retry for failed stages (configurable).
* Aggregated reporting across all agent runs.
* Experience persistence so each agent improves over time.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from zenon.project import ZenonProject, ProjectType, ProjectStatus
from agents import (
    ProjectCreationAgent,
    ConfigurationAgent,
    ReviewAgent,
    DeploymentAgent,
    DocumentationAgent,
    DeliveryAgent,
)

logger = logging.getLogger(__name__)


@dataclass
class PipelineStageResult:
    """Result of a single pipeline stage."""
    stage: str
    success: bool
    duration_sec: float
    notes: str
    details: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "stage": self.stage,
            "success": self.success,
            "duration_sec": self.duration_sec,
            "notes": self.notes,
        }


class ZenonOrchestrator:
    """
    Orchestrates the full Zenon project lifecycle using specialised AI agents.

    Parameters
    ----------
    experience_dir:
        Root directory for agent experience persistence.
        Each agent stores its experience in a subdirectory.
    max_retries:
        Maximum number of retries for a failed pipeline stage.
        Default: 1.

    Usage
    -----
    .. code-block:: python

        from orchestrator import ZenonOrchestrator
        from zenon.project import ZenonProject, ProjectType

        orch = ZenonOrchestrator()
        project = ZenonProject(name="SubstationAlpha", project_type=ProjectType.PMS)
        report = orch.run(project, target_env="staging", client_name="GridCo")
        print(report["final_status"])
    """

    def __init__(
        self,
        experience_dir: str | None = None,
        max_retries: int = 1,
    ) -> None:
        self._max_retries = max_retries
        self._agents = self._init_agents(experience_dir)

    # -------------------------------------------------------------------
    # Public API
    # -------------------------------------------------------------------

    def run(
        self,
        project: ZenonProject,
        **kwargs: Any,
    ) -> dict[str, Any]:
        """
        Execute the complete project lifecycle pipeline.

        Parameters
        ----------
        project:
            The :class:`~zenon.project.ZenonProject` to process.
        kwargs:
            Forwarded to individual agents:
            * ``target_env`` — deployment environment (default: "development")
            * ``dry_run`` — simulate deployment (default: True for production)
            * ``client_name`` — delivery client name
            * ``include_fat`` — include FAT in delivery checklist
            * ``include_sat`` — include SAT in delivery checklist
        """
        logger.info(
            "[Orchestrator] Starting pipeline for project '%s' (type=%s)",
            project.name, project.project_type.value,
        )
        start = datetime.now(timezone.utc)

        pipeline: list[tuple[str, Any, dict[str, Any]]] = [
            ("project_creation", self._agents["creation"], {}),
            ("configuration",    self._agents["configuration"], {}),
            ("review",           self._agents["review"], {}),
            ("documentation",    self._agents["documentation"], {}),
            ("deployment",       self._agents["deployment"], {
                "target_env": kwargs.get("target_env", "development"),
                "dry_run": kwargs.get("dry_run", True),
            }),
            ("delivery",         self._agents["delivery"], {
                "client_name": kwargs.get("client_name", "Client"),
                "include_fat": kwargs.get("include_fat", True),
                "include_sat": kwargs.get("include_sat", False),
            }),
        ]

        stage_results: list[PipelineStageResult] = []
        abort = False

        for stage_name, agent, stage_kwargs in pipeline:
            if abort:
                stage_results.append(PipelineStageResult(
                    stage=stage_name,
                    success=False,
                    duration_sec=0.0,
                    notes="Skipped — previous stage failed.",
                ))
                continue

            result = self._run_stage_with_retry(
                stage_name, agent, project, stage_kwargs
            )
            stage_results.append(result)

            if not result.success:
                logger.warning(
                    "[Orchestrator] Stage '%s' failed — stopping pipeline.",
                    stage_name,
                )
                abort = True

        end = datetime.now(timezone.utc)
        total_sec = (end - start).total_seconds()

        report = self._build_report(project, stage_results, total_sec)
        logger.info(
            "[Orchestrator] Pipeline complete in %.1fs — final status: %s",
            total_sec, report["final_status"],
        )
        return report

    def agent_experience_summaries(self) -> dict[str, Any]:
        """Return experience summaries for all agents."""
        return {
            name: agent.experience_summary()
            for name, agent in self._agents.items()
        }

    # -------------------------------------------------------------------
    # Internal helpers
    # -------------------------------------------------------------------

    def _run_stage_with_retry(
        self,
        stage_name: str,
        agent: Any,
        project: ZenonProject,
        stage_kwargs: dict[str, Any],
    ) -> PipelineStageResult:
        for attempt in range(1, self._max_retries + 2):
            logger.info(
                "[Orchestrator] Stage '%s' — attempt %d/%d",
                stage_name, attempt, self._max_retries + 1,
            )
            raw = agent.run(project, **stage_kwargs)
            success: bool = raw.get("success", False)
            if success or attempt > self._max_retries:
                return PipelineStageResult(
                    stage=stage_name,
                    success=success,
                    duration_sec=raw.get("duration_sec", 0.0),
                    notes=raw.get("notes", ""),
                    details=raw,
                )
            logger.warning(
                "[Orchestrator] Stage '%s' failed on attempt %d; retrying.",
                stage_name, attempt,
            )
        # Should not reach here
        return PipelineStageResult(  # pragma: no cover
            stage=stage_name,
            success=False,
            duration_sec=0.0,
            notes="Max retries exceeded.",
        )

    @staticmethod
    def _build_report(
        project: ZenonProject,
        stage_results: list[PipelineStageResult],
        total_sec: float,
    ) -> dict[str, Any]:
        all_succeeded = all(r.success for r in stage_results)
        return {
            "project": project.summary(),
            "final_status": project.status.value,
            "pipeline_succeeded": all_succeeded,
            "total_duration_sec": round(total_sec, 3),
            "stages": [r.to_dict() for r in stage_results],
            "audit_log": project.audit_log,
        }

    @staticmethod
    def _init_agents(experience_dir: str | None) -> dict[str, Any]:
        import os

        def agent_dir(agent_name: str) -> str | None:
            if experience_dir:
                path = os.path.join(experience_dir, agent_name)
                os.makedirs(path, exist_ok=True)
                return path
            return None

        return {
            "creation":      ProjectCreationAgent(experience_dir=agent_dir("creation")),
            "configuration": ConfigurationAgent(experience_dir=agent_dir("configuration")),
            "review":        ReviewAgent(experience_dir=agent_dir("review")),
            "documentation": DocumentationAgent(experience_dir=agent_dir("documentation")),
            "deployment":    DeploymentAgent(experience_dir=agent_dir("deployment")),
            "delivery":      DeliveryAgent(experience_dir=agent_dir("delivery")),
        }
