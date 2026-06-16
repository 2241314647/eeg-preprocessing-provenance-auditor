from __future__ import annotations

import json
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml


REQUIRED_TOP_LEVEL = ("project", "dataset", "environment", "steps")
REQUIRED_DATASET_FIELDS = ("name", "subjects", "sessions", "sampling_rate_hz", "channels")
REQUIRED_ENV_FIELDS = ("python", "packages")
REQUIRED_STEP_FIELDS = ("name", "operation", "inputs", "outputs", "parameters", "software")
STOCHASTIC_OPERATIONS = {"ica", "autoreject", "ransac", "train_test_split", "augmentation"}
DECISION_OPERATIONS = {"bad_channel_detection", "interpolation", "ica", "epoch_rejection", "artifact_rejection"}


@dataclass(frozen=True)
class Finding:
    severity: str
    code: str
    location: str
    message: str


def load_pipeline(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        if path.suffix.lower() == ".json":
            data = json.load(handle)
        else:
            data = yaml.safe_load(handle)
    if not isinstance(data, dict):
        raise ValueError("Pipeline file must contain a mapping at the top level.")
    return data


def audit_pipeline(data: dict[str, Any]) -> list[Finding]:
    findings: list[Finding] = []
    findings.extend(_check_required_top_level(data))
    findings.extend(_check_dataset(data.get("dataset", {})))
    findings.extend(_check_environment(data.get("environment", {})))
    findings.extend(_check_steps(data.get("steps", [])))
    findings.extend(_check_outputs_are_unique(data.get("steps", [])))
    findings.extend(_check_derivative_descriptor(data))
    return findings


def summarize_findings(findings: list[Finding]) -> dict[str, int]:
    counts = {"error": 0, "warning": 0, "info": 0}
    for finding in findings:
        counts[finding.severity] = counts.get(finding.severity, 0) + 1
    return counts


def build_manifest(data: dict[str, Any], findings: list[Finding]) -> dict[str, Any]:
    steps = data.get("steps", [])
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "project": data.get("project", {}),
        "dataset": data.get("dataset", {}),
        "environment": data.get("environment", {}),
        "step_count": len(steps) if isinstance(steps, list) else 0,
        "summary": summarize_findings(findings),
        "findings": [asdict(item) for item in findings],
        "outputs": _collect_outputs(steps),
    }


def write_outputs(data: dict[str, Any], findings: list[Finding], out_dir: Path) -> tuple[Path, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest = build_manifest(data, findings)
    manifest_path = out_dir / "provenance_manifest.json"
    report_path = out_dir / "PROVENANCE_AUDIT.md"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    report_path.write_text(render_markdown_report(manifest), encoding="utf-8")
    return report_path, manifest_path


def render_markdown_report(manifest: dict[str, Any]) -> str:
    project = manifest.get("project", {})
    dataset = manifest.get("dataset", {})
    summary = manifest.get("summary", {})
    lines = [
        f"# Provenance Audit: {project.get('name', 'Unnamed EEG Project')}",
        "",
        f"- Generated: `{manifest.get('generated_at')}`",
        f"- Dataset: `{dataset.get('name', 'unknown')}`",
        f"- Subjects: `{dataset.get('subjects', 'unknown')}`",
        f"- Sampling rate: `{dataset.get('sampling_rate_hz', 'unknown')}` Hz",
        f"- Steps audited: `{manifest.get('step_count', 0)}`",
        f"- Findings: `{summary.get('error', 0)}` errors, `{summary.get('warning', 0)}` warnings, `{summary.get('info', 0)}` info",
        "",
        "## Findings",
        "",
    ]
    findings = manifest.get("findings", [])
    if not findings:
        lines.append("No issues detected.")
    else:
        for item in findings:
            lines.append(
                f"- **{item['severity'].upper()}** `{item['code']}` at `{item['location']}`: {item['message']}"
            )
    lines.extend(["", "## Declared Outputs", ""])
    outputs = manifest.get("outputs", [])
    if outputs:
        lines.extend(f"- `{output}`" for output in outputs)
    else:
        lines.append("No outputs declared.")
    lines.append("")
    return "\n".join(lines)


def _check_required_top_level(data: dict[str, Any]) -> list[Finding]:
    findings = []
    for field in REQUIRED_TOP_LEVEL:
        if field not in data:
            findings.append(Finding("error", "missing_top_level", field, f"Missing top-level field `{field}`."))
    return findings


def _check_dataset(dataset: Any) -> list[Finding]:
    if not isinstance(dataset, dict):
        return [Finding("error", "invalid_dataset", "dataset", "`dataset` must be a mapping.")]
    findings = []
    for field in REQUIRED_DATASET_FIELDS:
        if field not in dataset:
            findings.append(Finding("error", "missing_dataset_field", f"dataset.{field}", "Required dataset metadata is missing."))
    channels = dataset.get("channels")
    if isinstance(channels, list) and len(channels) < 8:
        findings.append(Finding("warning", "small_channel_set", "dataset.channels", "Fewer than 8 channels declared; confirm this is intentional."))
    return findings


def _check_environment(environment: Any) -> list[Finding]:
    if not isinstance(environment, dict):
        return [Finding("error", "invalid_environment", "environment", "`environment` must be a mapping.")]
    findings = []
    for field in REQUIRED_ENV_FIELDS:
        if field not in environment:
            findings.append(Finding("error", "missing_environment_field", f"environment.{field}", "Required environment metadata is missing."))
    packages = environment.get("packages", {})
    if isinstance(packages, dict):
        for name, version in packages.items():
            if version in (None, "", "latest"):
                findings.append(Finding("warning", "unpinned_package", f"environment.packages.{name}", "Package version should be pinned for reproducibility."))
    return findings


def _check_steps(steps: Any) -> list[Finding]:
    if not isinstance(steps, list) or not steps:
        return [Finding("error", "invalid_steps", "steps", "`steps` must be a non-empty list.")]
    findings = []
    for index, step in enumerate(steps):
        location = f"steps[{index}]"
        if not isinstance(step, dict):
            findings.append(Finding("error", "invalid_step", location, "Each step must be a mapping."))
            continue
        for field in REQUIRED_STEP_FIELDS:
            if field not in step:
                findings.append(Finding("error", "missing_step_field", f"{location}.{field}", "Required step metadata is missing."))
        operation = str(step.get("operation", "")).lower()
        params = step.get("parameters", {})
        software = step.get("software", {})
        if operation in STOCHASTIC_OPERATIONS and isinstance(params, dict) and "random_state" not in params:
            findings.append(Finding("warning", "missing_random_state", f"{location}.parameters", f"`{operation}` can be stochastic; declare `random_state`."))
        if operation in DECISION_OPERATIONS and not step.get("decision_log"):
            findings.append(Finding("warning", "missing_decision_log", location, f"`{operation}` should record reviewer or algorithm decisions."))
        if isinstance(software, dict) and not software.get("version"):
            findings.append(Finding("warning", "missing_software_version", f"{location}.software", "Step software version is missing."))
    return findings


def _check_outputs_are_unique(steps: Any) -> list[Finding]:
    if not isinstance(steps, list):
        return []
    seen: dict[str, str] = {}
    findings = []
    for index, step in enumerate(steps):
        if not isinstance(step, dict):
            continue
        outputs = step.get("outputs", [])
        if not isinstance(outputs, list):
            outputs = [outputs]
        for output in outputs:
            output_key = str(output)
            if output_key in seen:
                findings.append(Finding("error", "duplicate_output", f"steps[{index}].outputs", f"Output `{output_key}` already produced by {seen[output_key]}."))
            else:
                seen[output_key] = f"steps[{index}]"
    return findings


def _check_derivative_descriptor(data: dict[str, Any]) -> list[Finding]:
    derivatives = data.get("bids_derivatives", {})
    if not derivatives:
        return [Finding("info", "missing_bids_derivatives", "bids_derivatives", "Add derivative dataset metadata if outputs follow BIDS derivatives.")]
    if not isinstance(derivatives, dict):
        return [Finding("error", "invalid_bids_derivatives", "bids_derivatives", "`bids_derivatives` must be a mapping.")]
    findings = []
    for field in ("PipelineDescription", "GeneratedBy"):
        if field not in derivatives:
            findings.append(Finding("warning", "missing_derivative_descriptor", f"bids_derivatives.{field}", "BIDS derivative descriptor field is missing."))
    return findings


def _collect_outputs(steps: Any) -> list[str]:
    outputs: list[str] = []
    if not isinstance(steps, list):
        return outputs
    for step in steps:
        if not isinstance(step, dict):
            continue
        declared = step.get("outputs", [])
        if isinstance(declared, list):
            outputs.extend(str(item) for item in declared)
        elif declared:
            outputs.append(str(declared))
    return outputs

