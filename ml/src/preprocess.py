"""Source-preserving preprocessing for the two acquired NWDP CSV datasets.

This module parses source data without joining agencies, imputing values,
converting electrical conductivity to TDS, or treating total solids as TDS.
Raw columns remain intact in each processed export; canonical features are
separate columns and retain NULLs for unavailable measurements.
"""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = PROJECT_ROOT / "ml" / "data" / "raw"
PROCESSED_DIR = PROJECT_ROOT / "ml" / "data" / "processed"

DATASETS: dict[str, dict[str, Any]] = {
    "cwc_ap_chemical_2021_2025": {
        "filename": "swq_chemical_parameter_manual_cwc_ap_2021_2025.csv",
        "agency": "Central Water Commission (CWC)",
        "source_page_url": "https://nwdp.nwic.gov.in/en/dataset/surface-water-quality-manual-chemical-parameters-andhra-pradesh-central-water-commission-cwc/resource/b984b7a9-958b-4d46-8f6d-02ccbc8afdcf",
        "source_data_url": "https://nwdp.nwic.gov.in/dataset/4e4c6fcc-6f5a-4a7f-822c-a101581e4767/resource/b984b7a9-958b-4d46-8f6d-02ccbc8afdcf/download/swq_chemical_parameter_manual_cwc_ap_2021_2025.csv",
        "source_license_metadata": "Other (Open); standard license text/terms not identified",
        "source_collection_method": "Manual acquisition as described by NWDP/CWC; exact sample protocol not provided in this file",
        "source_acquired_on": "2026-12-13",
        "features": {
            "feature_ph": "Potential of Hydrogen (pH)",
            "feature_tds_mg_l": "Total Dissolved Solids (mg/L)",
        },
    },
    "cpcb_ap_physical_2021_2025": {
        "filename": "swq_physical_parameter_manual_cpcb_ap_2021_2025.csv",
        "agency": "Central Pollution Control Board (CPCB)",
        "source_page_url": "https://nwdp.nwic.gov.in/en/dataset/surface-water-quality-manual-physical-parameters-cpcb/resource/5b6b9c20-0af6-4af4-bb0c-16cb7d40b10e",
        "source_data_url": "https://nwdp.nwic.gov.in/dataset/c547abaa-fbdc-4f46-b152-dc023be0c75c/resource/5b6b9c20-0af6-4af4-bb0c-16cb7d40b10e/download/swq_physical_parameter_manual_cpcb_ap_2021_2025.csv",
        "source_license_metadata": "Other (Open); standard license text/terms not identified",
        "source_collection_method": "Manual monthly acquisition as described by NWDP/CPCB; exact measurement protocol not provided in this file",
        "source_acquired_on": "2026-12-13",
        "features": {
            "feature_turbidity_ntu": "Turbidity (NTU)",
            "feature_temperature_c": "Temperature (ºC)",
        },
    },
}

CANONICAL_FEATURES = (
    "feature_ph",
    "feature_tds_mg_l",
    "feature_turbidity_ntu",
    "feature_temperature_c",
    "feature_water_level_m",
)
# Broad parser/sanity screens only, not regulatory criteria or safety thresholds.
# pH is conventionally defined on 0–14; concentration/turbidity cannot be negative.
# Temperature and water-level bounds are intentionally unset because the dataset
# and sensor reference datums do not define defensible physical limits.
SCREENING_BOUNDS: dict[str, tuple[float | None, float | None]] = {
    "feature_ph": (0.0, 14.0),
    "feature_tds_mg_l": (0.0, None),
    "feature_turbidity_ntu": (0.0, None),
    "feature_temperature_c": (None, None),
    "feature_water_level_m": (None, None),
}
MISSING_TOKENS = {"", "-", "--", "na", "n/a", "null", "none"}


def sha256_file(path: Path) -> str:
    """Return the SHA-256 checksum of a source file."""
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _numeric_series(raw: pd.Series) -> tuple[pd.Series, int]:
    text = raw.astype("string").str.strip()
    normalized_missing = text.str.casefold().isin(MISSING_TOKENS)
    values = pd.to_numeric(text.mask(normalized_missing), errors="coerce").astype("Float64")
    invalid = int((~normalized_missing & values.isna()).sum())
    return values, invalid


def prepare_frame(
    raw_frame: pd.DataFrame,
    *,
    dataset_key: str,
    source_file: str,
    source_sha256: str,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Add parsed time, provenance and direct canonical features to one source.

    The caller must pass rows from exactly one source file. No data are
    synthesized or merged. Source timestamps are parsed as naive datetimes
    because these files do not declare a time zone.
    """
    if dataset_key not in DATASETS:
        raise ValueError(f"Unsupported dataset key: {dataset_key}")

    config = DATASETS[dataset_key]
    frame = raw_frame.copy()
    raw_columns = list(frame.columns)
    frame = frame.astype("string")
    frame["source_dataset_key"] = dataset_key
    frame["source_file"] = source_file
    frame["source_file_sha256"] = source_sha256
    frame["source_agency"] = config["agency"]
    frame["source_page_url"] = config["source_page_url"]
    frame["source_data_url"] = config["source_data_url"]
    frame["source_license_metadata"] = config["source_license_metadata"]
    frame["source_collection_method"] = config["source_collection_method"]
    frame["source_acquired_on"] = config["source_acquired_on"]
    frame["source_row_number"] = pd.Series(range(1, len(frame) + 1), dtype="Int64")
    frame["source_record_id"] = frame["SlNo"] if "SlNo" in frame else pd.NA
    frame["source_site"] = frame["Station"] if "Station" in frame else pd.NA
    time_col = "Data Acquisition Time"
    time_raw = frame[time_col] if time_col in frame else pd.Series(pd.NA, index=frame.index, dtype="string")
    frame["source_time_raw"] = time_raw
    frame["source_timestamp_naive"] = pd.to_datetime(
        time_raw, format="%d-%m-%Y %H:%M", errors="coerce"
    )
    frame["source_time_zone_status"] = "time zone not declared by source"
    frame["timestamp_parse_error"] = frame["source_timestamp_naive"].isna() & time_raw.notna()

    invalid_counts: dict[str, int] = {}
    for canonical in CANONICAL_FEATURES:
        source_column = config["features"].get(canonical)
        if source_column is None or source_column not in frame:
            frame[canonical] = pd.Series(pd.NA, index=frame.index, dtype="Float64")
            invalid_counts[canonical] = 0
            continue
        values, invalid_count = _numeric_series(frame[source_column])
        frame[canonical] = values
        invalid_counts[canonical] = invalid_count

    domain_screening_flagged_counts: dict[str, int] = {}
    for canonical, (lower, upper) in SCREENING_BOUNDS.items():
        flag_column = f"screen_{canonical}_out_of_domain"
        flags = pd.Series(pd.NA, index=frame.index, dtype="boolean")
        observed = frame[canonical].notna()
        if lower is not None or upper is not None:
            values = frame.loc[observed, canonical]
            outside = pd.Series(False, index=values.index)
            if lower is not None:
                outside |= values < lower
            if upper is not None:
                outside |= values > upper
            flags.loc[observed] = outside
        frame[flag_column] = flags
        domain_screening_flagged_counts[canonical] = int(flags.fillna(False).sum())

    frame["is_exact_duplicate_source_row"] = frame.duplicated(
        subset=raw_columns, keep=False
    )

    feature_non_missing = {
        feature: int(frame[feature].notna().sum()) for feature in CANONICAL_FEATURES
    }
    parsed_time = frame["source_timestamp_naive"].dropna()
    sites = frame["source_site"].dropna().astype("string")
    summary = {
        "dataset_key": dataset_key,
        "source_file": source_file,
        "source_sha256": source_sha256,
        "source_page_url": config["source_page_url"],
        "source_data_url": config["source_data_url"],
        "source_license_metadata": config["source_license_metadata"],
        "source_collection_method": config["source_collection_method"],
        "source_acquired_on": config["source_acquired_on"],
        "rows": int(len(frame)),
        "source_columns": int(len(raw_columns)),
        "processed_columns": int(len(frame.columns)),
        "unique_sites": int(sites.nunique()),
        "exact_duplicate_rows_flagged": int(frame["is_exact_duplicate_source_row"].sum()),
        "timestamp_parse_errors": int(frame["timestamp_parse_error"].sum()),
        "timestamp_min_naive": parsed_time.min().isoformat() if not parsed_time.empty else None,
        "timestamp_max_naive": parsed_time.max().isoformat() if not parsed_time.empty else None,
        "canonical_feature_non_missing": feature_non_missing,
        "canonical_feature_parse_errors": invalid_counts,
        "domain_screening_bounds": {
            feature: {"minimum": bounds[0], "maximum": bounds[1]}
            for feature, bounds in SCREENING_BOUNDS.items()
        },
        "domain_screening_flagged_counts": domain_screening_flagged_counts,
        "timezone_assumption": "none; source timezone not specified",
        "rows_removed": 0,
        "imputation_performed": False,
    }
    return frame, summary


def process_dataset(dataset_key: str, *, raw_dir: Path = RAW_DIR, output_dir: Path = PROCESSED_DIR) -> dict[str, Any]:
    """Write a source-specific processed CSV and a small provenance summary."""
    if dataset_key not in DATASETS:
        raise ValueError(f"Unsupported dataset key: {dataset_key}")
    filename = DATASETS[dataset_key]["filename"]
    source_path = raw_dir / filename
    if not source_path.is_file():
        raise FileNotFoundError(f"Required source CSV not found: {source_path}")

    raw = pd.read_csv(source_path, dtype="string", keep_default_na=False, encoding="utf-8-sig")
    prepared, summary = prepare_frame(
        raw,
        dataset_key=dataset_key,
        source_file=filename,
        source_sha256=sha256_file(source_path),
    )
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / f"{dataset_key}.csv"
    prepared.to_csv(output_path, index=False, na_rep="", date_format="%Y-%m-%dT%H:%M:%S")
    summary["processed_file"] = output_path.name
    return summary


def process_all(*, raw_dir: Path = RAW_DIR, output_dir: Path = PROCESSED_DIR) -> list[dict[str, Any]]:
    """Process each acquired source independently."""
    return [
        process_dataset(dataset_key, raw_dir=raw_dir, output_dir=output_dir)
        for dataset_key in DATASETS
    ]


if __name__ == "__main__":
    import json

    print(json.dumps(process_all(), indent=2))
