"""Evaluation harness for the track-analysis record (docs/analysis/ANALYSIS-SPEC.md, PR-11).

Standard-library only, CPU only, no audio is read. `labels` loads the owner's hand-filled CSVs, `records` reads
`analysis_record/1` files, `metrics` holds the scorers, `run_eval` writes the measurement note.
"""
