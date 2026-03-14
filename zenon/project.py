"""
Zenon Project domain model.

Represents the lifecycle state of a Zenon SCADA project
(Power Management System or Energy Management System).
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any


class ProjectType(str, Enum):
    """Supported Zenon project types."""
    PMS = "Power Management System"
    EMS = "Energy Management System"


class ProjectStatus(str, Enum):
    """Lifecycle status of a Zenon project."""
    CREATED = "created"
    CONFIGURED = "configured"
    REVIEWED = "reviewed"
    DEPLOYED = "deployed"
    DOCUMENTED = "documented"
    DELIVERED = "delivered"
    FAILED = "failed"


@dataclass
class ZenonProject:
    """
    Core model for a Zenon SCADA project.

    Attributes
    ----------
    project_id:     Unique identifier (auto-generated UUID).
    name:           Human-readable project name.
    project_type:   PMS or EMS.
    status:         Current lifecycle status.
    version:        Semantic version string.
    created_at:     Creation timestamp (UTC).
    metadata:       Arbitrary key-value store for agent-specific data.
    audit_log:      Ordered list of lifecycle events.
    """

    name: str
    project_type: ProjectType
    project_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    status: ProjectStatus = ProjectStatus.CREATED
    version: str = "1.0.0"
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    metadata: dict[str, Any] = field(default_factory=dict)
    audit_log: list[dict[str, Any]] = field(default_factory=list)

    # -------------------------------------------------------------------
    # Lifecycle helpers
    # -------------------------------------------------------------------

    def transition_to(self, new_status: ProjectStatus, notes: str = "") -> None:
        """Advance the project status and record the transition."""
        entry = {
            "from": self.status.value,
            "to": new_status.value,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "notes": notes,
        }
        self.audit_log.append(entry)
        self.status = new_status

    def update_metadata(self, key: str, value: Any) -> None:
        """Store/update a metadata entry."""
        self.metadata[key] = value

    # -------------------------------------------------------------------
    # Representation
    # -------------------------------------------------------------------

    def summary(self) -> dict[str, Any]:
        """Return a concise summary dict suitable for logging/reports."""
        return {
            "project_id": self.project_id,
            "name": self.name,
            "type": self.project_type.value,
            "status": self.status.value,
            "version": self.version,
            "created_at": self.created_at.isoformat(),
            "audit_events": len(self.audit_log),
        }

    def __repr__(self) -> str:  # pragma: no cover
        return (
            f"ZenonProject(name={self.name!r}, "
            f"type={self.project_type.value!r}, "
            f"status={self.status.value!r})"
        )
