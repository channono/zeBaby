"""
Configuration Agent.

Applies Zenon best-practice configurations for Power Management Systems
(PMS) and Energy Management Systems (EMS) to a Zenon project.  Uses
self-learned heuristics to tune parameters over time.
"""

from __future__ import annotations

import logging
from typing import Any

from zenon.project import ZenonProject, ProjectType, ProjectStatus
from zenon.pms.config import PMSConfig
from zenon.ems.config import EMSConfig
from .base_agent import BaseAgent

logger = logging.getLogger(__name__)


class ConfigurationAgent(BaseAgent):
    """
    Configures a Zenon project according to PMS/EMS best practices.

    After the :class:`~agents.ProjectCreationAgent` has initialised the
    project, this agent:

    1. Builds the appropriate :class:`~zenon.pms.config.PMSConfig` /
       :class:`~zenon.ems.config.EMSConfig` dataclass.
    2. Applies learned parameter adjustments from previous projects.
    3. Stores the final configuration in ``project.metadata``.
    4. Transitions the project to
       :attr:`~zenon.project.ProjectStatus.CONFIGURED`.
    """

    def __init__(self, experience_dir: str | None = None) -> None:
        super().__init__("ConfigurationAgent", experience_dir=experience_dir)

    # -------------------------------------------------------------------
    # Core execution
    # -------------------------------------------------------------------

    def execute(self, project: ZenonProject, **kwargs: Any) -> dict[str, Any]:
        """Configure *project* with best-practice settings."""
        logger.info(
            "[%s] Configuring project '%s' (type=%s)",
            self.name, project.name, project.project_type.value,
        )

        if project.project_type == ProjectType.PMS:
            cfg = self._configure_pms(project, **kwargs)
            config_key = "pms_config"
            config_dict = cfg.to_dict()
        elif project.project_type == ProjectType.EMS:
            cfg = self._configure_ems(project, **kwargs)
            config_key = "ems_config"
            config_dict = cfg.to_dict()
        else:
            raise ValueError(f"Unsupported project type: {project.project_type}")

        project.update_metadata(config_key, config_dict)
        project.update_metadata("configured_by", self.name)

        project.transition_to(
            ProjectStatus.CONFIGURED,
            notes=f"Configuration applied by {self.name}.",
        )

        logger.info("[%s] Project '%s' configured.", self.name, project.name)
        return {
            "success": True,
            "notes": f"Project '{project.name}' configured for {project.project_type.value}.",
            "config_key": config_key,
            "config_summary": self._summarise(config_dict),
        }

    # -------------------------------------------------------------------
    # PMS configuration
    # -------------------------------------------------------------------

    def _configure_pms(
        self, project: ZenonProject, **kwargs: Any
    ) -> PMSConfig:
        cfg = PMSConfig(project_name=project.name)

        # Apply any caller-supplied overrides
        for k, v in kwargs.items():
            if hasattr(cfg, k):
                setattr(cfg, k, v)

        # Apply learned tuning
        cfg = self._tune_pms(cfg)
        return cfg

    def _tune_pms(self, cfg: PMSConfig) -> PMSConfig:
        """Apply learned heuristics to refine PMS configuration."""
        past_pms = [
            e for e in self._experience
            if e.get("project_type") == ProjectType.PMS.value and e.get("success")
        ]
        if not past_pms:
            return cfg

        # If we have many successful PMS projects behind us,
        # we can be bolder — tighten the fast scan cycle.
        if len(past_pms) >= 5:
            cfg.scan_cycle_fast_ms = max(50, cfg.scan_cycle_fast_ms - 10)
            logger.debug(
                "[%s] Learned tuning: fast scan cycle → %dms",
                self.name, cfg.scan_cycle_fast_ms,
            )
        return cfg

    # -------------------------------------------------------------------
    # EMS configuration
    # -------------------------------------------------------------------

    def _configure_ems(
        self, project: ZenonProject, **kwargs: Any
    ) -> EMSConfig:
        cfg = EMSConfig(project_name=project.name)

        # Apply any caller-supplied overrides
        for k, v in kwargs.items():
            if hasattr(cfg, k):
                setattr(cfg, k, v)

        # Apply learned tuning
        cfg = self._tune_ems(cfg)
        return cfg

    def _tune_ems(self, cfg: EMSConfig) -> EMSConfig:
        """Apply learned heuristics to refine EMS configuration."""
        past_ems = [
            e for e in self._experience
            if e.get("project_type") == ProjectType.EMS.value and e.get("success")
        ]
        if not past_ems:
            return cfg

        # After multiple successful EMS projects, tighten the real-time cycle.
        if len(past_ems) >= 3:
            cfg.scan_cycle_realtime_ms = max(200, cfg.scan_cycle_realtime_ms - 50)
            logger.debug(
                "[%s] Learned tuning: real-time scan cycle → %dms",
                self.name, cfg.scan_cycle_realtime_ms,
            )
        return cfg

    # -------------------------------------------------------------------
    # Helpers
    # -------------------------------------------------------------------

    @staticmethod
    def _summarise(config_dict: dict[str, Any]) -> dict[str, Any]:
        """Return a lightweight summary of a full config dict."""
        return {
            k: v
            for k, v in config_dict.items()
            if k in (
                "project_name", "substation_name", "site_name",
                "drivers", "protocols", "screens",
            )
        }
