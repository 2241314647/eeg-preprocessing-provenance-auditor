from eeg_provenance_auditor.audit import audit_pipeline, build_manifest


def valid_pipeline():
    return {
        "project": {"name": "demo"},
        "dataset": {
            "name": "demo eeg",
            "subjects": 4,
            "sessions": 1,
            "sampling_rate_hz": 250,
            "channels": ["C3", "C4", "P3", "P4", "F3", "F4", "O1", "O2"],
        },
        "environment": {"python": "3.12", "packages": {"mne": "1.10.0"}},
        "bids_derivatives": {"PipelineDescription": {"Name": "demo"}, "GeneratedBy": [{"Name": "tool"}]},
        "steps": [
            {
                "name": "ica",
                "operation": "ica",
                "inputs": ["raw"],
                "outputs": ["clean"],
                "parameters": {"random_state": 42},
                "decision_log": "decisions.csv",
                "software": {"name": "mne", "version": "1.10.0"},
            }
        ],
    }


def test_valid_pipeline_has_no_errors():
    findings = audit_pipeline(valid_pipeline())
    assert [item for item in findings if item.severity == "error"] == []


def test_missing_random_state_is_warning():
    pipeline = valid_pipeline()
    pipeline["steps"][0]["parameters"] = {}
    findings = audit_pipeline(pipeline)
    assert any(item.code == "missing_random_state" and item.severity == "warning" for item in findings)


def test_manifest_collects_outputs_and_counts():
    findings = audit_pipeline(valid_pipeline())
    manifest = build_manifest(valid_pipeline(), findings)
    assert manifest["outputs"] == ["clean"]
    assert manifest["summary"]["error"] == 0

