from __future__ import annotations

import argparse
from pathlib import Path

from .audit import audit_pipeline, load_pipeline, write_outputs


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Audit EEG preprocessing provenance metadata.")
    subparsers = parser.add_subparsers(dest="command", required=True)

    audit_parser = subparsers.add_parser("audit", help="Audit a YAML or JSON pipeline file.")
    audit_parser.add_argument("--input", required=True, type=Path, help="Pipeline metadata file.")
    audit_parser.add_argument("--out", default=Path("reports/provenance_audit"), type=Path, help="Output directory.")
    audit_parser.add_argument("--strict", action="store_true", help="Return non-zero when warnings are present.")

    demo_parser = subparsers.add_parser("demo", help="Run the bundled example pipeline audit.")
    demo_parser.add_argument("--out", default=Path("reports/demo_audit"), type=Path, help="Output directory.")
    demo_parser.add_argument("--strict", action="store_true", help="Return non-zero when warnings are present.")

    args = parser.parse_args(argv)
    input_path = _demo_path() if args.command == "demo" else args.input
    data = load_pipeline(input_path)
    findings = audit_pipeline(data)
    report_path, manifest_path = write_outputs(data, findings, args.out)
    summary = {severity: sum(1 for item in findings if item.severity == severity) for severity in ("error", "warning", "info")}
    print(f"Wrote {report_path}")
    print(f"Wrote {manifest_path}")
    print(f"Findings: {summary['error']} errors, {summary['warning']} warnings, {summary['info']} info")
    if summary["error"] or (args.strict and summary["warning"]):
        return 1
    return 0


def _demo_path() -> Path:
    return Path(__file__).resolve().parent.parent / "examples" / "motor_imagery_preprocessing.yml"

