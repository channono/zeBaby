"""
Integration tests for the ZenonOrchestrator — full pipeline end-to-end.
"""

import pytest
from zenon.project import ZenonProject, ProjectType, ProjectStatus
from orchestrator import ZenonOrchestrator


@pytest.fixture
def tmp_exp_dir(tmp_path):
    return str(tmp_path)


class TestZenonOrchestrator:

    def test_full_pms_pipeline_succeeds(self, tmp_exp_dir):
        orch = ZenonOrchestrator(experience_dir=tmp_exp_dir)
        project = ZenonProject(name="IntegrationPMS", project_type=ProjectType.PMS)
        report = orch.run(
            project,
            target_env="development",
            dry_run=False,
            client_name="TestClient",
            include_fat=True,
        )
        assert report["pipeline_succeeded"] is True
        assert report["final_status"] == ProjectStatus.DELIVERED.value

    def test_full_ems_pipeline_succeeds(self, tmp_exp_dir):
        orch = ZenonOrchestrator(experience_dir=tmp_exp_dir)
        project = ZenonProject(name="IntegrationEMS", project_type=ProjectType.EMS)
        report = orch.run(
            project,
            target_env="staging",
            dry_run=True,
            client_name="EnergyClient",
            include_fat=True,
        )
        assert report["pipeline_succeeded"] is True
        assert report["final_status"] == ProjectStatus.DELIVERED.value

    def test_report_contains_all_stages(self, tmp_exp_dir):
        orch = ZenonOrchestrator(experience_dir=tmp_exp_dir)
        project = ZenonProject(name="Stages", project_type=ProjectType.PMS)
        report = orch.run(project, include_fat=True)
        stage_names = [s["stage"] for s in report["stages"]]
        for expected in (
            "project_creation", "configuration", "review",
            "documentation", "deployment", "delivery",
        ):
            assert expected in stage_names

    def test_report_contains_project_summary(self, tmp_exp_dir):
        orch = ZenonOrchestrator(experience_dir=tmp_exp_dir)
        project = ZenonProject(name="ReportCheck", project_type=ProjectType.EMS)
        report = orch.run(project)
        assert "project" in report
        assert report["project"]["name"] == "ReportCheck"

    def test_pipeline_stops_on_review_failure(self, tmp_exp_dir):
        """When review fails the pipeline should stop and subsequent stages skipped."""
        orch = ZenonOrchestrator(experience_dir=tmp_exp_dir, max_retries=0)
        project = ZenonProject(name="ReviewFail", project_type=ProjectType.PMS)

        # Monkey-patch ReviewAgent to always fail
        original_review = orch._agents["review"].execute

        def failing_review(p, **kw):
            return {"success": False, "notes": "Forced failure for test."}

        orch._agents["review"].execute = failing_review

        report = orch.run(project, include_fat=True)
        assert report["pipeline_succeeded"] is False
        # Stages after review should be skipped
        skipped = [
            s for s in report["stages"]
            if s["notes"] == "Skipped — previous stage failed."
        ]
        assert len(skipped) > 0

    def test_experience_summaries_available(self, tmp_exp_dir):
        orch = ZenonOrchestrator(experience_dir=tmp_exp_dir)
        project = ZenonProject(name="ExpSummary", project_type=ProjectType.PMS)
        orch.run(project, include_fat=True)
        summaries = orch.agent_experience_summaries()
        for agent_name in ("creation", "configuration", "review", "documentation", "deployment", "delivery"):
            assert agent_name in summaries
            assert summaries[agent_name]["total_runs"] == 1

    def test_multiple_runs_accumulate_experience(self, tmp_exp_dir):
        orch = ZenonOrchestrator(experience_dir=tmp_exp_dir)
        for i in range(3):
            project = ZenonProject(name=f"Proj{i}", project_type=ProjectType.PMS)
            orch.run(project, include_fat=True)
        summaries = orch.agent_experience_summaries()
        assert summaries["creation"]["total_runs"] == 3
