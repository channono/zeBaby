"""
Tests for all Zenon AI Agents.
"""

import pytest
from unittest.mock import patch

from zenon.project import ZenonProject, ProjectType, ProjectStatus
from zenon.pms.config import PMSConfig
from zenon.ems.config import EMSConfig
from agents import (
    ProjectCreationAgent,
    ConfigurationAgent,
    ReviewAgent,
    DeploymentAgent,
    DocumentationAgent,
    DeliveryAgent,
)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def tmp_exp_dir(tmp_path):
    """Return a temporary directory to store agent experience."""
    return str(tmp_path)


@pytest.fixture
def pms_project():
    return ZenonProject(name="TestPMS", project_type=ProjectType.PMS)


@pytest.fixture
def ems_project():
    return ZenonProject(name="TestEMS", project_type=ProjectType.EMS)


def advance_to_reviewed(project: ZenonProject, exp_dir: str) -> None:
    """Helper: run a project through creation, config, and review."""
    ProjectCreationAgent(experience_dir=exp_dir).run(project)
    ConfigurationAgent(experience_dir=exp_dir).run(project)
    ReviewAgent(experience_dir=exp_dir).run(project)


# ---------------------------------------------------------------------------
# ProjectCreationAgent
# ---------------------------------------------------------------------------

class TestProjectCreationAgent:

    def test_creates_pms_project(self, pms_project, tmp_exp_dir):
        agent = ProjectCreationAgent(experience_dir=tmp_exp_dir)
        result = agent.run(pms_project)
        assert result["success"] is True
        assert pms_project.status == ProjectStatus.CREATED
        assert "template" in pms_project.metadata
        template = pms_project.metadata["template"]
        assert "Power" in template["zenon_edition"]

    def test_creates_ems_project(self, ems_project, tmp_exp_dir):
        agent = ProjectCreationAgent(experience_dir=tmp_exp_dir)
        result = agent.run(ems_project)
        assert result["success"] is True
        template = ems_project.metadata["template"]
        assert "Energy" in template["zenon_edition"]

    def test_project_structure_populated(self, pms_project, tmp_exp_dir):
        agent = ProjectCreationAgent(experience_dir=tmp_exp_dir)
        agent.run(pms_project)
        structure = pms_project.metadata.get("project_structure", {})
        assert "folders" in structure
        assert len(structure["folders"]) > 0

    def test_pms_has_singlelinediagram_folder(self, pms_project, tmp_exp_dir):
        agent = ProjectCreationAgent(experience_dir=tmp_exp_dir)
        agent.run(pms_project)
        folders = pms_project.metadata["project_structure"]["folders"]
        assert any("OneLineDiagram" in f for f in folders)

    def test_ems_has_iso50001_folder(self, ems_project, tmp_exp_dir):
        agent = ProjectCreationAgent(experience_dir=tmp_exp_dir)
        agent.run(ems_project)
        folders = ems_project.metadata["project_structure"]["folders"]
        assert any("ISO50001" in f for f in folders)

    def test_audit_log_entry_added(self, pms_project, tmp_exp_dir):
        agent = ProjectCreationAgent(experience_dir=tmp_exp_dir)
        agent.run(pms_project)
        assert len(pms_project.audit_log) == 1

    def test_experience_persisted(self, pms_project, tmp_exp_dir):
        agent = ProjectCreationAgent(experience_dir=tmp_exp_dir)
        agent.run(pms_project)
        summary = agent.experience_summary()
        assert summary["total_runs"] == 1
        assert summary["successful_runs"] == 1


# ---------------------------------------------------------------------------
# ConfigurationAgent
# ---------------------------------------------------------------------------

class TestConfigurationAgent:

    def test_configures_pms(self, pms_project, tmp_exp_dir):
        ProjectCreationAgent(experience_dir=tmp_exp_dir).run(pms_project)
        agent = ConfigurationAgent(experience_dir=tmp_exp_dir)
        result = agent.run(pms_project)
        assert result["success"] is True
        assert pms_project.status == ProjectStatus.CONFIGURED
        assert "pms_config" in pms_project.metadata

    def test_configures_ems(self, ems_project, tmp_exp_dir):
        ProjectCreationAgent(experience_dir=tmp_exp_dir).run(ems_project)
        agent = ConfigurationAgent(experience_dir=tmp_exp_dir)
        result = agent.run(ems_project)
        assert result["success"] is True
        assert "ems_config" in ems_project.metadata

    def test_pms_config_has_iec61850(self, pms_project, tmp_exp_dir):
        ProjectCreationAgent(experience_dir=tmp_exp_dir).run(pms_project)
        ConfigurationAgent(experience_dir=tmp_exp_dir).run(pms_project)
        cfg = pms_project.metadata["pms_config"]
        assert any("61850" in d for d in cfg["drivers"])

    def test_ems_config_has_enpi(self, ems_project, tmp_exp_dir):
        ProjectCreationAgent(experience_dir=tmp_exp_dir).run(ems_project)
        ConfigurationAgent(experience_dir=tmp_exp_dir).run(ems_project)
        cfg = ems_project.metadata["ems_config"]
        assert len(cfg["iso50001"]["enpi_list"]) >= 5

    def test_kwargs_override_applied(self, pms_project, tmp_exp_dir):
        ProjectCreationAgent(experience_dir=tmp_exp_dir).run(pms_project)
        agent = ConfigurationAgent(experience_dir=tmp_exp_dir)
        agent.run(pms_project, substation_name="MY_SUB")
        cfg = pms_project.metadata["pms_config"]
        assert cfg["substation_name"] == "MY_SUB"


# ---------------------------------------------------------------------------
# ReviewAgent
# ---------------------------------------------------------------------------

class TestReviewAgent:

    def test_review_passes_on_valid_pms(self, pms_project, tmp_exp_dir):
        ProjectCreationAgent(experience_dir=tmp_exp_dir).run(pms_project)
        ConfigurationAgent(experience_dir=tmp_exp_dir).run(pms_project)
        agent = ReviewAgent(experience_dir=tmp_exp_dir)
        result = agent.run(pms_project)
        assert result["success"] is True
        assert pms_project.status == ProjectStatus.REVIEWED

    def test_review_passes_on_valid_ems(self, ems_project, tmp_exp_dir):
        ProjectCreationAgent(experience_dir=tmp_exp_dir).run(ems_project)
        ConfigurationAgent(experience_dir=tmp_exp_dir).run(ems_project)
        agent = ReviewAgent(experience_dir=tmp_exp_dir)
        result = agent.run(ems_project)
        assert result["success"] is True

    def test_review_report_stored_in_metadata(self, pms_project, tmp_exp_dir):
        ProjectCreationAgent(experience_dir=tmp_exp_dir).run(pms_project)
        ConfigurationAgent(experience_dir=tmp_exp_dir).run(pms_project)
        ReviewAgent(experience_dir=tmp_exp_dir).run(pms_project)
        report = pms_project.metadata.get("review_report", {})
        assert "overall_pass" in report
        assert "findings" in report

    def test_review_fails_if_tls_disabled(self, pms_project, tmp_exp_dir):
        ProjectCreationAgent(experience_dir=tmp_exp_dir).run(pms_project)
        ConfigurationAgent(experience_dir=tmp_exp_dir).run(pms_project)
        # Manually disable TLS to trigger failure
        pms_project.metadata["pms_config"]["security"]["tls_enabled"] = False
        agent = ReviewAgent(experience_dir=tmp_exp_dir)
        result = agent.run(pms_project)
        assert result["success"] is False
        assert pms_project.status == ProjectStatus.FAILED

    def test_review_findings_include_security_checks(self, pms_project, tmp_exp_dir):
        ProjectCreationAgent(experience_dir=tmp_exp_dir).run(pms_project)
        ConfigurationAgent(experience_dir=tmp_exp_dir).run(pms_project)
        ReviewAgent(experience_dir=tmp_exp_dir).run(pms_project)
        findings = pms_project.metadata["review_report"]["findings"]
        check_ids = [f["check_id"] for f in findings]
        assert "SEC-001" in check_ids
        assert "SEC-002" in check_ids

    def test_ems_review_checks_enpi(self, ems_project, tmp_exp_dir):
        ProjectCreationAgent(experience_dir=tmp_exp_dir).run(ems_project)
        ConfigurationAgent(experience_dir=tmp_exp_dir).run(ems_project)
        ReviewAgent(experience_dir=tmp_exp_dir).run(ems_project)
        findings = ems_project.metadata["review_report"]["findings"]
        check_ids = [f["check_id"] for f in findings]
        assert "EMS-ISO-001" in check_ids


# ---------------------------------------------------------------------------
# DocumentationAgent
# ---------------------------------------------------------------------------

class TestDocumentationAgent:

    def _setup_reviewed_project(self, project, exp_dir):
        advance_to_reviewed(project, exp_dir)

    def test_documentation_generated_for_pms(self, pms_project, tmp_exp_dir):
        advance_to_reviewed(pms_project, tmp_exp_dir)
        agent = DocumentationAgent(experience_dir=tmp_exp_dir)
        result = agent.run(pms_project)
        assert result["success"] is True
        assert pms_project.status == ProjectStatus.DOCUMENTED
        assert "documentation" in pms_project.metadata

    def test_documentation_generated_for_ems(self, ems_project, tmp_exp_dir):
        advance_to_reviewed(ems_project, tmp_exp_dir)
        agent = DocumentationAgent(experience_dir=tmp_exp_dir)
        result = agent.run(ems_project)
        assert result["success"] is True

    def test_markdown_generated(self, pms_project, tmp_exp_dir):
        advance_to_reviewed(pms_project, tmp_exp_dir)
        DocumentationAgent(experience_dir=tmp_exp_dir).run(pms_project)
        doc = pms_project.metadata["documentation"]
        assert "markdown" in doc
        assert len(doc["markdown"]) > 100

    def test_markdown_contains_project_name(self, pms_project, tmp_exp_dir):
        advance_to_reviewed(pms_project, tmp_exp_dir)
        DocumentationAgent(experience_dir=tmp_exp_dir).run(pms_project)
        md = pms_project.metadata["documentation"]["markdown"]
        assert pms_project.name in md

    def test_runbook_sections_present(self, pms_project, tmp_exp_dir):
        advance_to_reviewed(pms_project, tmp_exp_dir)
        DocumentationAgent(experience_dir=tmp_exp_dir).run(pms_project)
        runbook = pms_project.metadata["documentation"]["operational_runbook"]
        assert "startup_procedure" in runbook
        assert "shutdown_procedure" in runbook
        assert "failover_procedure" in runbook
        assert "backup_procedure" in runbook

    def test_pms_section_present(self, pms_project, tmp_exp_dir):
        advance_to_reviewed(pms_project, tmp_exp_dir)
        DocumentationAgent(experience_dir=tmp_exp_dir).run(pms_project)
        assert "pms_details" in pms_project.metadata["documentation"]

    def test_ems_section_present(self, ems_project, tmp_exp_dir):
        advance_to_reviewed(ems_project, tmp_exp_dir)
        DocumentationAgent(experience_dir=tmp_exp_dir).run(ems_project)
        assert "ems_details" in ems_project.metadata["documentation"]


# ---------------------------------------------------------------------------
# DeploymentAgent
# ---------------------------------------------------------------------------

class TestDeploymentAgent:

    def _setup_documented_project(self, project, exp_dir):
        advance_to_reviewed(project, exp_dir)
        DocumentationAgent(experience_dir=exp_dir).run(project)

    def test_deploys_to_development(self, pms_project, tmp_exp_dir):
        self._setup_documented_project(pms_project, tmp_exp_dir)
        agent = DeploymentAgent(experience_dir=tmp_exp_dir)
        result = agent.run(pms_project, target_env="development", dry_run=False)
        assert result["success"] is True
        assert pms_project.status == ProjectStatus.DEPLOYED

    def test_deploys_ems_to_staging(self, ems_project, tmp_exp_dir):
        self._setup_documented_project(ems_project, tmp_exp_dir)
        agent = DeploymentAgent(experience_dir=tmp_exp_dir)
        result = agent.run(ems_project, target_env="staging", dry_run=True)
        assert result["success"] is True

    def test_deployment_record_stored(self, pms_project, tmp_exp_dir):
        self._setup_documented_project(pms_project, tmp_exp_dir)
        DeploymentAgent(experience_dir=tmp_exp_dir).run(pms_project, target_env="development")
        assert "deployment" in pms_project.metadata

    def test_deployment_steps_all_succeed(self, pms_project, tmp_exp_dir):
        self._setup_documented_project(pms_project, tmp_exp_dir)
        DeploymentAgent(experience_dir=tmp_exp_dir).run(pms_project, target_env="development")
        steps = pms_project.metadata["deployment"]["steps"]
        assert all(s["success"] for s in steps)

    def test_deployment_blocked_if_review_failed(self, pms_project, tmp_exp_dir):
        # Force project into FAILED state
        advance_to_reviewed(pms_project, tmp_exp_dir)
        pms_project.metadata["review_report"]["overall_pass"] = False
        pms_project.transition_to(ProjectStatus.FAILED)
        agent = DeploymentAgent(experience_dir=tmp_exp_dir)
        result = agent.run(pms_project, target_env="development")
        assert result["success"] is False

    def test_unknown_environment_fails(self, pms_project, tmp_exp_dir):
        advance_to_reviewed(pms_project, tmp_exp_dir)
        DocumentationAgent(experience_dir=tmp_exp_dir).run(pms_project)
        agent = DeploymentAgent(experience_dir=tmp_exp_dir)
        result = agent.run(pms_project, target_env="nonexistent")
        assert result["success"] is False


# ---------------------------------------------------------------------------
# DeliveryAgent
# ---------------------------------------------------------------------------

class TestDeliveryAgent:

    def _setup_deployed_project(self, project, exp_dir):
        advance_to_reviewed(project, exp_dir)
        DocumentationAgent(experience_dir=exp_dir).run(project)
        DeploymentAgent(experience_dir=exp_dir).run(project, target_env="development")

    def test_delivery_succeeds_for_pms(self, pms_project, tmp_exp_dir):
        self._setup_deployed_project(pms_project, tmp_exp_dir)
        agent = DeliveryAgent(experience_dir=tmp_exp_dir)
        result = agent.run(pms_project, client_name="Acme Corp", include_fat=True)
        assert result["success"] is True
        assert pms_project.status == ProjectStatus.DELIVERED

    def test_delivery_succeeds_for_ems(self, ems_project, tmp_exp_dir):
        self._setup_deployed_project(ems_project, tmp_exp_dir)
        agent = DeliveryAgent(experience_dir=tmp_exp_dir)
        result = agent.run(ems_project, client_name="EnergyGrid", include_fat=True)
        assert result["success"] is True

    def test_delivery_package_contains_project_info(self, pms_project, tmp_exp_dir):
        self._setup_deployed_project(pms_project, tmp_exp_dir)
        DeliveryAgent(experience_dir=tmp_exp_dir).run(
            pms_project, client_name="GridCo", include_fat=True
        )
        pkg = pms_project.metadata["delivery_package"]
        assert pkg["project_name"] == pms_project.name
        assert pkg["client"] == "GridCo"
        assert pkg["completeness_score"] == 1.0

    def test_delivery_blocked_if_not_ready(self, pms_project, tmp_exp_dir):
        # Project is still in CREATED state
        agent = DeliveryAgent(experience_dir=tmp_exp_dir)
        result = agent.run(pms_project, client_name="Client")
        assert result["success"] is False

    def test_delivery_checklist_mandatory_items_complete(self, pms_project, tmp_exp_dir):
        self._setup_deployed_project(pms_project, tmp_exp_dir)
        DeliveryAgent(experience_dir=tmp_exp_dir).run(
            pms_project, client_name="X", include_fat=True
        )
        pkg = pms_project.metadata["delivery_package"]
        mandatory_items = [c for c in pkg["checklist"] if c["mandatory"]]
        assert all(c["completed"] for c in mandatory_items)


# ---------------------------------------------------------------------------
# BaseAgent experience persistence
# ---------------------------------------------------------------------------

class TestBaseAgentExperience:

    def test_experience_persists_across_instances(self, pms_project, tmp_exp_dir):
        # Run once
        a1 = ProjectCreationAgent(experience_dir=tmp_exp_dir)
        a1.run(pms_project)

        # Fresh instance reads persisted experience
        pms_project2 = ZenonProject(name="TestPMS2", project_type=ProjectType.PMS)
        a2 = ProjectCreationAgent(experience_dir=tmp_exp_dir)
        assert len(a2._experience) == 1

    def test_experience_summary_tracks_by_type(self, pms_project, ems_project, tmp_exp_dir):
        agent = ProjectCreationAgent(experience_dir=tmp_exp_dir)
        agent.run(pms_project)
        agent.run(ems_project)
        summary = agent.experience_summary()
        assert summary["total_runs"] == 2
        assert ProjectType.PMS.value in summary["by_project_type"]
        assert ProjectType.EMS.value in summary["by_project_type"]
