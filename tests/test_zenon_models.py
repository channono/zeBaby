"""
Tests for the Zenon domain models.
"""

import pytest
from zenon.project import ZenonProject, ProjectType, ProjectStatus
from zenon.pms.config import PMSConfig, PMSBestPractices
from zenon.ems.config import EMSConfig, EMSBestPractices


# ---------------------------------------------------------------------------
# ZenonProject
# ---------------------------------------------------------------------------

class TestZenonProject:

    def test_default_status_is_created(self):
        p = ZenonProject(name="Test", project_type=ProjectType.PMS)
        assert p.status == ProjectStatus.CREATED

    def test_project_id_is_unique(self):
        p1 = ZenonProject(name="A", project_type=ProjectType.PMS)
        p2 = ZenonProject(name="B", project_type=ProjectType.EMS)
        assert p1.project_id != p2.project_id

    def test_transition_records_audit_log(self):
        p = ZenonProject(name="P", project_type=ProjectType.PMS)
        p.transition_to(ProjectStatus.CONFIGURED, notes="test note")
        assert p.status == ProjectStatus.CONFIGURED
        assert len(p.audit_log) == 1
        entry = p.audit_log[0]
        assert entry["from"] == "created"
        assert entry["to"] == "configured"
        assert entry["notes"] == "test note"

    def test_multiple_transitions_accumulate(self):
        p = ZenonProject(name="P", project_type=ProjectType.EMS)
        p.transition_to(ProjectStatus.CONFIGURED)
        p.transition_to(ProjectStatus.REVIEWED)
        assert len(p.audit_log) == 2

    def test_update_metadata(self):
        p = ZenonProject(name="P", project_type=ProjectType.PMS)
        p.update_metadata("key", "value")
        assert p.metadata["key"] == "value"

    def test_summary_keys(self):
        p = ZenonProject(name="Alpha", project_type=ProjectType.PMS)
        s = p.summary()
        for key in ("project_id", "name", "type", "status", "version", "created_at", "audit_events"):
            assert key in s


# ---------------------------------------------------------------------------
# PMSConfig
# ---------------------------------------------------------------------------

class TestPMSConfig:

    def test_defaults_use_best_practices(self):
        cfg = PMSConfig(project_name="Test")
        assert cfg.scan_cycle_fast_ms == PMSBestPractices.SCAN_CYCLE_FAST_MS
        assert cfg.historian_retention_days == PMSBestPractices.HISTORIAN_RETENTION_DAYS
        assert cfg.tls_enabled == PMSBestPractices.TLS_ENABLED
        assert cfg.hot_standby_enabled == PMSBestPractices.HOT_STANDBY_ENABLED

    def test_recommended_drivers_included(self):
        cfg = PMSConfig(project_name="Test")
        assert "IEC 61850" in cfg.drivers
        assert "OPC UA" in cfg.drivers

    def test_to_dict_round_trip(self):
        cfg = PMSConfig(project_name="Roundtrip")
        d = cfg.to_dict()
        cfg2 = PMSConfig.from_dict(d)
        assert cfg2.project_name == cfg.project_name
        assert cfg2.scan_cycle_fast_ms == cfg.scan_cycle_fast_ms
        assert cfg2.historian_retention_days == cfg.historian_retention_days
        assert cfg2.drivers == cfg.drivers

    def test_from_dict_with_overrides(self):
        d = {
            "project_name": "Override",
            "substation_name": "Sub_X",
            "scan_cycles": {"fast_ms": 200, "normal_ms": 2000, "slow_ms": 20000},
            "historian": {"enabled": False, "retention_days": 100},
            "security": {"tls_enabled": False, "audit_trail_enabled": True},
            "redundancy": {"hot_standby_enabled": False, "failover_timeout_sec": 10},
            "iec61850": {"port": 104, "goose_publisher_enabled": False},
        }
        cfg = PMSConfig.from_dict(d)
        assert cfg.substation_name == "Sub_X"
        assert cfg.scan_cycle_fast_ms == 200
        assert cfg.historian_enabled is False
        assert cfg.tls_enabled is False
        assert cfg.hot_standby_enabled is False


# ---------------------------------------------------------------------------
# EMSConfig
# ---------------------------------------------------------------------------

class TestEMSConfig:

    def test_defaults_use_best_practices(self):
        cfg = EMSConfig(project_name="Test")
        assert cfg.scan_cycle_realtime_ms == EMSBestPractices.SCAN_CYCLE_REALTIME_MS
        assert cfg.historian_retention_days == EMSBestPractices.HISTORIAN_RETENTION_DAYS
        assert cfg.tls_enabled == EMSBestPractices.TLS_ENABLED

    def test_enpi_list_non_empty(self):
        cfg = EMSConfig(project_name="Test")
        assert len(cfg.enpi_list) >= 5

    def test_to_dict_round_trip(self):
        cfg = EMSConfig(project_name="Roundtrip")
        d = cfg.to_dict()
        cfg2 = EMSConfig.from_dict(d)
        assert cfg2.project_name == cfg.project_name
        assert cfg2.scan_cycle_realtime_ms == cfg.scan_cycle_realtime_ms
        assert cfg2.enpi_list == cfg.enpi_list

    def test_from_dict_with_overrides(self):
        d = {
            "project_name": "Override",
            "site_name": "Site_Z",
            "scan_cycles": {"realtime_ms": 1000, "interval_ms": 900000},
            "iso50001": {
                "enpi_list": ["SEC"],
                "peak_demand_threshold_kw": 10000.0,
                "power_factor_threshold": 0.95,
            },
        }
        cfg = EMSConfig.from_dict(d)
        assert cfg.site_name == "Site_Z"
        assert cfg.scan_cycle_realtime_ms == 1000
        assert cfg.power_factor_threshold == 0.95
