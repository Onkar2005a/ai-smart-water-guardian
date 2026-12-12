# Processed data directory

Source-specific generated extracts are intentionally ignored by Git. Recreate them with `python -m ml.src.preprocess`. Each file preserves its source rows, raw source columns, per-source checksum, parsed timestamp/provenance fields, and direct canonical feature columns. No sources are joined, no values imputed, and no duplicate/outlier rows removed.
