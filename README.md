# zeBaby — Zenon AI Agent Cluster

A self-learning AI Agent cluster that automates the full lifecycle of
**Zenon SCADA** projects for **Power Management Systems (PMS)** and
**Energy Management Systems (EMS)** — from initial creation through
configuration, review, deployment, documentation, and client delivery.

---

## 🏗️ Architecture

```
ZenonOrchestrator
│
├── ProjectCreationAgent   ← Initialises the project with the right template
├── ConfigurationAgent     ← Applies PMS/EMS best-practice configurations
├── ReviewAgent            ← Validates against 10+ compliance/security checks
├── DocumentationAgent     ← Auto-generates Markdown technical docs & runbooks
├── DeploymentAgent        ← Deploys to development / staging / production
└── DeliveryAgent          ← Assembles client hand-off package & sign-off checklist
```

Every agent inherits from `BaseAgent` which provides:
- **Self-learning**: experience is persisted to disk between runs; heuristics
  improve automatically with each project (e.g. tighter scan cycles after
  many successful runs, conservative hardware sizing after failures).
- **Structured logging** and per-run metrics.
- **Experience summaries** per agent and per project type.

---

## 📦 Project structure

```
zeBaby/
├── agents/
│   ├── base_agent.py            # Self-learning base class
│   ├── project_creation_agent.py
│   ├── configuration_agent.py
│   ├── review_agent.py
│   ├── deployment_agent.py
│   ├── documentation_agent.py
│   └── delivery_agent.py
├── zenon/
│   ├── project.py               # ZenonProject domain model
│   ├── pms/config.py            # PMS best-practice constants & config
│   └── ems/config.py            # EMS best-practice constants & config
├── orchestrator.py              # Coordinates the full pipeline
├── main.py                      # CLI entry point
├── tests/
│   ├── test_zenon_models.py
│   ├── test_agents.py
│   └── test_orchestrator.py
└── requirements-dev.txt
```

---

## 🚀 Quick start

```bash
# Install test dependencies
pip install -r requirements-dev.txt

# Run demo (both PMS and EMS)
python main.py --demo

# Create a specific PMS project
python main.py --type PMS --name SubstationAlpha --env development

# Create an EMS project and deliver to a client
python main.py --type EMS --name SiteOmega --env staging --client "GridCo"

# Save the pipeline report to a file
python main.py --type PMS --name GridSub01 --output report.json
```

---

## 🤖 Supported project types

### Power Management System (PMS)
Follows **Zenon Power Solutions Edition** best practices with:
- IEC 61850 / IEC 60870-5-104 / DNP3 / Modbus TCP / OPC UA drivers
- 100 ms fast scan cycle for protection signals
- Hot-standby redundancy with 5 s failover
- Standard screens: Single Line Diagram, Fault Recorder, Load Flow, Alarm Overview
- IEC 61850 GOOSE publisher & Sampled Values
- 5-year historian retention

### Energy Management System (EMS)
Follows **Zenon Energy Edition** + **ISO 50001** best practices with:
- IEC 62056 DLMS/COSEM / Modbus TCP / M-Bus metering protocols
- 500 ms real-time + 15-minute interval data
- ISO 50001 Energy Performance Indicators (EnPI)
- Carbon footprint, demand management, cost analysis screens
- 10-year historian retention

---

## ✅ Review checks

The `ReviewAgent` runs **10 automated checks** per project:

| ID | Category | Severity |
|----|----------|----------|
| SEC-001 | Security — TLS | Critical |
| SEC-002 | Security — Audit Trail | High |
| RED-001 | Redundancy — Hot Standby | High |
| HIST-001 | Historian Enabled | High |
| HMI-001 | Screens Configured | Medium |
| PMS-DRV-001 | IEC 61850 Driver | Critical (PMS) |
| PMS-DRV-002 | OPC UA Driver | Medium (PMS) |
| PMS-SCAN-001 | Fast Scan Cycle | High (PMS) |
| PMS-IEC-001 | GOOSE Publisher | Medium (PMS) |
| EMS-PROTO-001 | DLMS/COSEM Protocol | High (EMS) |
| EMS-ISO-001 | ≥5 EnPI KPIs | High (EMS) |
| EMS-ISO-002 | Power Factor Threshold | Medium (EMS) |

---

## 🧪 Running tests

```bash
python -m pytest tests/ -v
```

**59 tests** covering models, all 6 agents, and end-to-end pipeline.

---

## 🔁 Self-learning

Each agent persists its experience to `~/.zenon_agents/<AgentName>/experience.json`.
On subsequent runs:
- `ProjectCreationAgent` applies conservative hardware sizing if the historical
  failure rate exceeds 20 %.
- `ConfigurationAgent` tightens scan cycles after 5+ successful projects.
- `ReviewAgent` surfaces the most frequently failing checks at the top of reports.

View accumulated experience at runtime:

```python
from orchestrator import ZenonOrchestrator
orch = ZenonOrchestrator()
print(orch.agent_experience_summaries())
```
