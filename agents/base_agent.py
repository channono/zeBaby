"""
Base AI Agent for Zenon project automation.

Every specialised agent inherits from :class:`BaseAgent`.  The class
provides:

* A structured ``execute()`` hook for concrete agents to implement.
* A **self-learning / experience store** that records outcomes and
  improves decision-making heuristics over successive runs.
* Structured logging and metric collection.
* A simple rule/heuristic engine driven by learned experience.
"""

from __future__ import annotations

import json
import logging
import os
import time
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from zenon.project import ZenonProject

logger = logging.getLogger(__name__)


class BaseAgent(ABC):
    """
    Abstract base class for all Zenon AI agents.

    Parameters
    ----------
    name:
        Human-readable agent identifier (e.g. ``"ConfigurationAgent"``).
    experience_dir:
        Directory on disk where learned experience is persisted between
        runs.  Defaults to ``~/.zenon_agents/<name>/``.
    """

    def __init__(
        self,
        name: str,
        experience_dir: str | Path | None = None,
    ) -> None:
        self.name = name
        self._experience_dir = Path(
            experience_dir
            or Path.home() / ".zenon_agents" / name
        )
        self._experience_dir.mkdir(parents=True, exist_ok=True)
        self._experience_file = self._experience_dir / "experience.json"

        # In-memory experience store: list[ExperienceRecord]
        self._experience: list[dict[str, Any]] = self._load_experience()

        # Per-run metrics
        self._metrics: dict[str, Any] = {}

        logger.info("[%s] Agent initialised. Experience records: %d",
                    self.name, len(self._experience))

    # -------------------------------------------------------------------
    # Public API
    # -------------------------------------------------------------------

    def run(self, project: ZenonProject, **kwargs: Any) -> dict[str, Any]:
        """
        Execute the agent's task and learn from the outcome.

        Returns a result dict with at minimum::

            {
                "success": bool,
                "agent": str,
                "duration_sec": float,
                "notes": str,
                ...  # agent-specific fields
            }
        """
        start = time.perf_counter()
        logger.info("[%s] Starting on project '%s'", self.name, project.name)

        try:
            result = self.execute(project, **kwargs)
            result.setdefault("success", True)
        except Exception as exc:  # noqa: BLE001
            logger.exception("[%s] Unhandled error: %s", self.name, exc)
            result = {
                "success": False,
                "error": str(exc),
                "notes": f"Agent {self.name} raised an exception.",
            }

        duration = time.perf_counter() - start
        result["agent"] = self.name
        result["duration_sec"] = round(duration, 4)
        result["timestamp"] = datetime.now(timezone.utc).isoformat()

        self._learn(project, result)
        logger.info(
            "[%s] Finished in %.3fs — success=%s",
            self.name, duration, result["success"],
        )
        return result

    @abstractmethod
    def execute(self, project: ZenonProject, **kwargs: Any) -> dict[str, Any]:
        """
        Core logic of the agent.  Must be implemented by sub-classes.

        Parameters
        ----------
        project:
            The :class:`~zenon.project.ZenonProject` being processed.
        kwargs:
            Optional extra parameters passed through from :meth:`run`.

        Returns
        -------
        dict
            Result dictionary.  Must contain at least ``"success"`` (bool)
            and ``"notes"`` (str).
        """

    # -------------------------------------------------------------------
    # Self-learning
    # -------------------------------------------------------------------

    def _learn(self, project: ZenonProject, result: dict[str, Any]) -> None:
        """Record an experience entry and persist it to disk."""
        record: dict[str, Any] = {
            "project_type": project.project_type.value,
            "project_name": project.name,
            "success": result.get("success", False),
            "duration_sec": result.get("duration_sec"),
            "timestamp": result.get("timestamp"),
            "notes": result.get("notes", ""),
        }
        self._experience.append(record)
        self._persist_experience()
        self._update_heuristics(record)

    def _update_heuristics(self, record: dict[str, Any]) -> None:
        """
        Update learned heuristics from a new experience record.

        Sub-classes may override this to implement domain-specific
        learning logic.  The default implementation tracks success
        rates per project type.
        """
        # Compute running success rate
        total = len(self._experience)
        successes = sum(1 for e in self._experience if e.get("success"))
        self._metrics["success_rate"] = round(successes / total, 4) if total else 0.0
        self._metrics["total_runs"] = total

        logger.debug(
            "[%s] Heuristics updated — success_rate=%.2f%% (%d/%d)",
            self.name,
            self._metrics["success_rate"] * 100,
            successes,
            total,
        )

    def get_recommendation(self, key: str, default: Any = None) -> Any:
        """
        Return a learned recommendation for a given key.

        Sub-classes populate ``self._metrics`` during
        :meth:`_update_heuristics`; this method retrieves those values.
        """
        return self._metrics.get(key, default)

    def experience_summary(self) -> dict[str, Any]:
        """Return a summary of accumulated experience."""
        total = len(self._experience)
        successes = sum(1 for e in self._experience if e.get("success"))
        by_type: dict[str, dict[str, int]] = {}
        for rec in self._experience:
            pt = rec.get("project_type", "unknown")
            by_type.setdefault(pt, {"total": 0, "success": 0})
            by_type[pt]["total"] += 1
            if rec.get("success"):
                by_type[pt]["success"] += 1
        return {
            "agent": self.name,
            "total_runs": total,
            "successful_runs": successes,
            "success_rate": round(successes / total, 4) if total else 0.0,
            "by_project_type": by_type,
        }

    # -------------------------------------------------------------------
    # Persistence helpers
    # -------------------------------------------------------------------

    def _load_experience(self) -> list[dict[str, Any]]:
        if self._experience_file.exists():
            try:
                with self._experience_file.open("r", encoding="utf-8") as fh:
                    return json.load(fh)
            except (json.JSONDecodeError, OSError):
                logger.warning(
                    "[%s] Could not load experience file; starting fresh.",
                    self.name,
                )
        return []

    def _persist_experience(self) -> None:
        try:
            with self._experience_file.open("w", encoding="utf-8") as fh:
                json.dump(self._experience, fh, indent=2)
        except OSError as exc:
            logger.warning("[%s] Could not persist experience: %s", self.name, exc)
