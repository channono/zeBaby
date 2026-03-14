"""
main.py — Zenon AI Agent Cluster entry point.

Run a complete PMS and EMS project lifecycle from the command line:

    python main.py --type PMS --name SubstationAlpha --env development
    python main.py --type EMS --name SiteOmega --env staging --client "GridCo"
    python main.py --demo   # Run both PMS and EMS demo projects
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path

from zenon.project import ZenonProject, ProjectType
from orchestrator import ZenonOrchestrator

# ---------------------------------------------------------------------------
# Logging setup
# ---------------------------------------------------------------------------

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
    datefmt="%Y-%m-%dT%H:%M:%S",
)
logger = logging.getLogger("main")


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Zenon AI Agent Cluster — Power & Energy Management Systems",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument(
        "--type", choices=["PMS", "EMS"],
        help="Project type: PMS (Power Management) or EMS (Energy Management)",
    )
    parser.add_argument("--name", help="Project name")
    parser.add_argument(
        "--env",
        default="development",
        choices=["development", "staging", "production"],
        help="Target deployment environment (default: development)",
    )
    parser.add_argument(
        "--client", default="Client", help="Delivery client name"
    )
    parser.add_argument(
        "--dry-run", action="store_true", default=False,
        help="Simulate deployment without applying changes",
    )
    parser.add_argument(
        "--demo", action="store_true",
        help="Run demonstration projects for both PMS and EMS",
    )
    parser.add_argument(
        "--experience-dir",
        default=None,
        help="Directory to persist agent experience (default: ~/.zenon_agents/)",
    )
    parser.add_argument(
        "--output", default=None,
        help="Write the final report to a JSON file",
    )
    return parser.parse_args(argv)


# ---------------------------------------------------------------------------
# Demo
# ---------------------------------------------------------------------------

def run_demo(orchestrator: ZenonOrchestrator) -> None:
    projects = [
        ZenonProject(name="SubstationAlpha_Demo", project_type=ProjectType.PMS),
        ZenonProject(name="SiteOmega_Demo", project_type=ProjectType.EMS),
    ]
    for project in projects:
        logger.info("=" * 60)
        logger.info("DEMO: Starting pipeline for %s (%s)", project.name, project.project_type.value)
        logger.info("=" * 60)
        report = orchestrator.run(
            project,
            target_env="development",
            dry_run=True,
            client_name="Demo Client",
            include_fat=True,
        )
        _print_report(report)
        # Print generated documentation excerpt
        doc = project.metadata.get("documentation", {})
        if doc.get("markdown"):
            preview = "\n".join(doc["markdown"].split("\n")[:30])
            print("\n--- Documentation Preview (first 30 lines) ---")
            print(preview)
            print("...\n")

    # Show experience summaries
    print("\n--- Agent Experience Summaries ---")
    for agent_name, summary in orchestrator.agent_experience_summaries().items():
        print(
            f"  {agent_name:16s}: "
            f"{summary['successful_runs']}/{summary['total_runs']} runs succeeded "
            f"({summary['success_rate']:.0%})"
        )


def _print_report(report: dict) -> None:
    print("\n=== Pipeline Report ===")
    proj = report["project"]
    print(f"  Project : {proj['name']} ({proj['type']})")
    print(f"  Status  : {report['final_status']}")
    print(f"  Duration: {report['total_duration_sec']:.2f}s")
    print(f"  Outcome : {'✓ SUCCEEDED' if report['pipeline_succeeded'] else '✗ FAILED'}")
    print("  Stages:")
    for stage in report["stages"]:
        icon = "✓" if stage["success"] else "✗"
        print(f"    {icon} {stage['stage']:25s} ({stage['duration_sec']:.3f}s)")
    print()


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)

    orchestrator = ZenonOrchestrator(experience_dir=args.experience_dir)

    if args.demo:
        run_demo(orchestrator)
        return 0

    if not args.type or not args.name:
        print("Error: --type and --name are required (or use --demo).", file=sys.stderr)
        return 1

    project_type = ProjectType.PMS if args.type == "PMS" else ProjectType.EMS
    project = ZenonProject(name=args.name, project_type=project_type)

    report = orchestrator.run(
        project,
        target_env=args.env,
        dry_run=args.dry_run or args.env == "production",
        client_name=args.client,
        include_fat=True,
    )

    _print_report(report)

    if args.output:
        out_path = Path(args.output)
        out_path.write_text(
            json.dumps(report, indent=2, default=str), encoding="utf-8"
        )
        print(f"Report written to {out_path}")

    return 0 if report["pipeline_succeeded"] else 2


if __name__ == "__main__":
    sys.exit(main())
