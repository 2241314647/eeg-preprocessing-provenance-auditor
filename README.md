# EEG Preprocessing Provenance Auditor

A compact, locally runnable Python utility for auditing EEG/BCI preprocessing
pipeline metadata before a dataset or derivative is shared.

The tool reads a YAML or JSON pipeline record, checks whether key reproducibility
fields are present, and writes:

- `PROVENANCE_AUDIT.md`
- `provenance_manifest.json`

It is meant for research documentation and lab handoffs, not clinical or
regulatory validation.

## Why this exists

EEG preprocessing often includes manual or semi-manual decisions: bad-channel
marking, interpolation, ICA component rejection, epoch rejection, and stochastic
algorithms. Those choices can be difficult to reconstruct after model training.
This utility gives small labs a simple provenance checklist and machine-readable
manifest.

References:

- BIDS EEG and derivatives specifications: https://bids-specification.readthedocs.io/
- MNE-Python preprocessing tutorials: https://mne.tools/stable/auto_tutorials/preprocessing/
- FAIR principles overview: https://www.go-fair.org/fair-principles/

## Install

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Run the demo

```powershell
python -m eeg_provenance_auditor demo --out reports/demo_audit
```

Expected output:

- `reports/demo_audit/PROVENANCE_AUDIT.md`
- `reports/demo_audit/provenance_manifest.json`

## Audit your own pipeline

```powershell
python -m eeg_provenance_auditor audit --input examples/motor_imagery_preprocessing.yml --out reports/my_audit
```

Use strict mode when warnings should fail automation:

```powershell
python -m eeg_provenance_auditor audit --input examples/motor_imagery_preprocessing.yml --strict
```

## What it checks

- required project, dataset, environment, and preprocessing step fields
- pinned package and step software versions
- declared random states for stochastic steps such as ICA
- decision logs for manual or semi-manual artifact decisions
- duplicate declared outputs
- lightweight BIDS derivatives descriptor fields

## Verification

```powershell
python -m pytest
python -m eeg_provenance_auditor demo --out reports/demo_audit
```

