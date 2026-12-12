"""Reproducible, source-separated EDA for acquired public water datasets."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns

from ml.src.preprocess import (
    CANONICAL_FEATURES,
    DATASETS,
    PROCESSED_DIR,
    PROJECT_ROOT,
    RAW_DIR,
    SCREENING_BOUNDS,
    process_all,
    sha256_file,
)

REPORT_DIR = PROJECT_ROOT / "ml" / "reports" / "eda"
PALETTE = {"navy": "#073B4C", "teal": "#0B8F87", "aqua": "#34B7C6", "ice": "#BFE8EF", "gold": "#C49A57", "gray": "#6B7A84"}
FEATURE_LABELS = {
    "feature_ph": "pH (unitless)",
    "feature_tds_mg_l": "TDS (mg/L)",
    "feature_turbidity_ntu": "Turbidity (NTU)",
    "feature_temperature_c": "Temperature (°C)",
    "feature_water_level_m": "Water level (m)",
}


def _load_processed(dataset_key: str) -> pd.DataFrame:
    path = PROCESSED_DIR / f"{dataset_key}.csv"
    frame = pd.read_csv(path, keep_default_na=True)
    if "source_timestamp_naive" in frame:
        frame["source_timestamp_naive"] = pd.to_datetime(
            frame["source_timestamp_naive"], errors="coerce"
        )
    for feature in CANONICAL_FEATURES:
        frame[feature] = pd.to_numeric(frame[feature], errors="coerce")
        flag_column = f"screen_{feature}_out_of_domain"
        if flag_column in frame:
            frame[flag_column] = frame[flag_column].astype("boolean")
    return frame


def _format_feature_source(dataset_key: str, feature: str) -> str:
    source_column = DATASETS[dataset_key]["features"].get(feature)
    return source_column or "not provided by this dataset"


def _outlier_bounds(values: pd.Series) -> dict[str, Any]:
    clean = pd.to_numeric(values, errors="coerce").dropna()
    if clean.empty:
        return {"n": 0, "q1": None, "median": None, "q3": None, "iqr": None, "low_fence": None, "high_fence": None, "iqr_flagged_n": 0}
    q1, median, q3 = (float(clean.quantile(q)) for q in (0.25, 0.5, 0.75))
    iqr = q3 - q1
    low, high = q1 - 1.5 * iqr, q3 + 1.5 * iqr
    return {
        "n": int(clean.size),
        "q1": q1,
        "median": median,
        "q3": q3,
        "iqr": float(iqr),
        "low_fence": float(low),
        "high_fence": float(high),
        "iqr_flagged_n": int(((clean < low) | (clean > high)).sum()),
    }


def _build_summary(dataset_key: str, frame: pd.DataFrame) -> tuple[
    dict[str, Any], list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]
]:
    raw_path = RAW_DIR / DATASETS[dataset_key]["filename"]
    source_columns = [column for column in frame.columns if column not in {
        "source_dataset_key", "source_file", "source_file_sha256", "source_agency",
        "source_page_url", "source_data_url", "source_license_metadata",
        "source_collection_method", "source_acquired_on",
        "source_row_number", "source_record_id", "source_site", "source_time_raw",
        "source_timestamp_naive", "source_time_zone_status", "timestamp_parse_error",
        *CANONICAL_FEATURES,
        *(f"screen_{feature}_out_of_domain" for feature in CANONICAL_FEATURES),
        "is_exact_duplicate_source_row",
    }]
    timestamp = frame["source_timestamp_naive"].dropna()
    sites = frame["source_site"].astype("string")
    all_site_time_rows = frame[["source_site", "source_timestamp_naive"]].dropna()
    site_time_pairs = all_site_time_rows.drop_duplicates()
    summary = {
        "dataset_key": dataset_key,
        "publisher": DATASETS[dataset_key]["agency"],
        "source_page_url": DATASETS[dataset_key]["source_page_url"],
        "source_data_url": DATASETS[dataset_key]["source_data_url"],
        "license_metadata": DATASETS[dataset_key]["source_license_metadata"],
        "collection_method": DATASETS[dataset_key]["source_collection_method"],
        "source_acquired_on": DATASETS[dataset_key]["source_acquired_on"],
        "raw_filename": raw_path.name,
        "sha256": sha256_file(raw_path),
        "rows": int(len(frame)),
        "source_columns": int(len(source_columns)),
        "stations": int(sites.nunique()),
        "distinct_timestamps": int(timestamp.nunique()),
        "unique_station_timestamp_pairs": int(len(site_time_pairs)),
        "duplicate_station_timestamp_rows": int(all_site_time_rows.duplicated().sum()),
        "exact_duplicate_rows_flagged": int(frame["is_exact_duplicate_source_row"].fillna(False).sum()),
        "timestamp_parsed_rows": int(timestamp.size),
        "timestamp_min_naive": timestamp.min().isoformat() if not timestamp.empty else "",
        "timestamp_max_naive": timestamp.max().isoformat() if not timestamp.empty else "",
        "time_zone": "not declared by source; retained as naive local/source time",
        "usable_class_label": False,
        "domain_screening_flagged_counts": {
            feature: int(frame[f"screen_{feature}_out_of_domain"].fillna(False).sum())
            for feature in CANONICAL_FEATURES
        },
        "source_columns_not_inferred_as_sensor_features": [
            column for column in source_columns
            if column == "Total Solids (mg/L)" or "conductivity" in column.casefold()
        ],
    }

    missing_rows: list[dict[str, Any]] = []
    numeric_rows: list[dict[str, Any]] = []
    outlier_rows: list[dict[str, Any]] = []
    domain_rows: list[dict[str, Any]] = []
    for feature in CANONICAL_FEATURES:
        values = pd.to_numeric(frame[feature], errors="coerce")
        non_missing = int(values.notna().sum())
        missing_rows.append({
            "dataset_key": dataset_key,
            "feature": feature,
            "display_name": FEATURE_LABELS[feature],
            "source_field": _format_feature_source(dataset_key, feature),
            "rows": int(len(frame)),
            "non_missing": non_missing,
            "missing": int(len(frame) - non_missing),
            "missing_pct": float((len(frame) - non_missing) / len(frame) * 100) if len(frame) else np.nan,
        })
        clean = values.dropna()
        stats = {
            "dataset_key": dataset_key,
            "feature": feature,
            "display_name": FEATURE_LABELS[feature],
            "n": int(clean.size),
            "mean": float(clean.mean()) if not clean.empty else np.nan,
            "std": float(clean.std()) if clean.size > 1 else np.nan,
            "min": float(clean.min()) if not clean.empty else np.nan,
            "q25": float(clean.quantile(0.25)) if not clean.empty else np.nan,
            "median": float(clean.median()) if not clean.empty else np.nan,
            "q75": float(clean.quantile(0.75)) if not clean.empty else np.nan,
            "max": float(clean.max()) if not clean.empty else np.nan,
        }
        numeric_rows.append(stats)
        outlier_rows.append({
            "dataset_key": dataset_key,
            "feature": feature,
            "display_name": FEATURE_LABELS[feature],
            **_outlier_bounds(values),
            "interpretation": "IQR screening only; flagged values are retained and require source/sensor review",
        })
        lower, upper = SCREENING_BOUNDS[feature]
        domain_rows.append({
            "dataset_key": dataset_key,
            "feature": feature,
            "display_name": FEATURE_LABELS[feature],
            "minimum_screening_bound": lower,
            "maximum_screening_bound": upper,
            "screenable_observed": int(frame[f"screen_{feature}_out_of_domain"].notna().sum()),
            "flagged_out_of_domain": int(frame[f"screen_{feature}_out_of_domain"].fillna(False).sum()),
            "interpretation": "coarse measurement-domain screen only; flagged values retained; not a safety/regulatory threshold",
        })
    return summary, missing_rows, numeric_rows, outlier_rows, domain_rows


def _write_charts(frames: dict[str, pd.DataFrame], missing: pd.DataFrame, sites: pd.DataFrame) -> list[str]:
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    sns.set_theme(style="whitegrid", context="notebook", font_scale=0.95)
    created: list[str] = []

    available = missing.copy()
    dataset_names = {
        "cwc_ap_chemical_2021_2025": "CWC AP chemical (manual)",
        "cpcb_ap_physical_2021_2025": "CPCB AP physical (manual)",
    }
    available["dataset"] = available["dataset_key"].map(dataset_names)
    available["available_pct"] = 100 - available["missing_pct"]
    fig, ax = plt.subplots(figsize=(11, 5.2))
    sns.barplot(data=available, x="display_name", y="available_pct", hue="dataset", ax=ax,
                palette=[PALETTE["teal"], PALETTE["aqua"]])
    ax.set(title="Direct sensor-feature coverage in each source", xlabel="Canonical sensor feature", ylabel="Rows with a direct matching field (%)", ylim=(0, 105))
    ax.tick_params(axis="x", rotation=12)
    ax.legend(title="Source dataset", frameon=False, loc="upper right")
    fig.tight_layout()
    out = REPORT_DIR / "feature_coverage.png"
    fig.savefig(out, dpi=180, bbox_inches="tight")
    plt.close(fig)
    created.append(out.name)

    cwc = frames["cwc_ap_chemical_2021_2025"]
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.3))
    for ax, feature, color in zip(axes, ("feature_ph", "feature_tds_mg_l"), (PALETTE["teal"], PALETTE["gold"])):
        values = cwc[feature].dropna()
        ax.hist(values, bins="auto", color=color, alpha=0.88, edgecolor="white")
        ax.set_title(FEATURE_LABELS[feature])
        ax.set_xlabel(FEATURE_LABELS[feature])
        ax.set_ylabel("Observed source rows")
        ax.text(0.98, 0.96, f"n = {len(values):,}", ha="right", va="top", transform=ax.transAxes, color=PALETTE["navy"])
    fig.suptitle("CWC Andhra Pradesh: measured pH and TDS distributions", color=PALETTE["navy"], y=1.02, fontweight="bold")
    fig.tight_layout()
    out = REPORT_DIR / "cwc_ph_tds_distributions.png"
    fig.savefig(out, dpi=180, bbox_inches="tight")
    plt.close(fig)
    created.append(out.name)

    station_year = cwc.loc[cwc["source_timestamp_naive"].notna()].copy()
    station_year["year"] = station_year["source_timestamp_naive"].dt.year.astype("Int64")
    station_year_counts = station_year.groupby(["source_site", "year"], observed=True).size().unstack(fill_value=0)
    station_year_counts = station_year_counts.sort_index()
    fig, ax = plt.subplots(figsize=(10, max(5, 0.32 * len(station_year_counts))))
    sns.heatmap(station_year_counts, annot=True, fmt="d", cmap=sns.light_palette(PALETTE["teal"], as_cmap=True), linewidths=0.4, linecolor="white", cbar_kws={"label": "Rows"}, ax=ax)
    ax.set(title="CWC sample-count coverage by station and year", xlabel="Source timestamp year", ylabel="Source station")
    fig.tight_layout()
    out = REPORT_DIR / "cwc_station_year_coverage.png"
    fig.savefig(out, dpi=180, bbox_inches="tight")
    plt.close(fig)
    created.append(out.name)

    cpcb = frames["cpcb_ap_physical_2021_2025"]
    turbidity = cpcb["feature_turbidity_ntu"].dropna()
    fig, axes = plt.subplots(1, 2, figsize=(10.5, 4.1))
    axes[0].hist(turbidity, bins="auto", color=PALETTE["aqua"], edgecolor="white")
    axes[0].set(title="Observed turbidity values only", xlabel="Turbidity (NTU)", ylabel="Rows")
    by_month = cpcb.loc[cpcb["source_timestamp_naive"].notna()].copy()
    by_month = by_month.assign(month=by_month["source_timestamp_naive"].dt.to_period("M").astype(str))
    counts = by_month.groupby("month")["feature_turbidity_ntu"].agg(total_rows="size", observed="count")
    axes[1].bar(counts.index, counts["total_rows"], color=PALETTE["ice"], label="Source rows")
    axes[1].bar(counts.index, counts["observed"], color=PALETTE["teal"], label="Turbidity observed")
    axes[1].set(title="CPCB monthly coverage (2021)", xlabel="Source month", ylabel="Rows")
    axes[1].tick_params(axis="x", rotation=70, labelsize=8)
    axes[1].legend(frameon=False)
    fig.tight_layout()
    out = REPORT_DIR / "cpcb_turbidity_sparse_coverage.png"
    fig.savefig(out, dpi=180, bbox_inches="tight")
    plt.close(fig)
    created.append(out.name)

    selected = [
        "Total Dissolved Solids (mg/L)",
        "Potential of Hydrogen (pH)",
        "Dissolved oxygen (mg/L)",
        "Chloride (mg/L)",
        "Sulphate (mg/L)",
        "Total Hardness (mgCaCO3/L)",
        "Calcium (mg/L)",
        "Sodium (mg/L)",
    ]
    source_path = RAW_DIR / DATASETS["cwc_ap_chemical_2021_2025"]["filename"]
    raw = pd.read_csv(source_path, keep_default_na=False, dtype="string", encoding="utf-8-sig")
    available_cols = [
        column for column in selected
        if column in raw.columns
        and pd.to_numeric(raw[column].replace(list({"", "-", "--", "NA", "N/A"}), np.nan), errors="coerce").notna().sum() >= 30
    ]
    numeric = raw[available_cols].replace(list({"", "-", "--", "NA", "N/A"}), np.nan).apply(pd.to_numeric, errors="coerce")
    corr = numeric.corr(min_periods=30)
    n_pair = numeric.notna().astype(int).T.dot(numeric.notna().astype(int))
    if len(available_cols) > 1:
        short_labels = {
            "Total Dissolved Solids (mg/L)": "TDS",
            "Potential of Hydrogen (pH)": "pH",
            "Dissolved oxygen (mg/L)": "Dissolved oxygen",
            "Chloride (mg/L)": "Chloride",
            "Sulphate (mg/L)": "Sulphate",
            "Total Hardness (mgCaCO3/L)": "Total hardness",
            "Calcium (mg/L)": "Calcium",
            "Sodium (mg/L)": "Sodium",
        }
        labels = [short_labels[column] for column in available_cols]
        corr.index = labels
        corr.columns = labels
        n_pair.index = labels
        n_pair.columns = labels
        annot = corr.round(2).astype("string") + "\n(n=" + n_pair.astype("string") + ")"
        fig, ax = plt.subplots(figsize=(9.2, 7.4))
        sns.heatmap(corr, cmap="vlag", vmin=-1, vmax=1, center=0, annot=annot, fmt="", square=True, linewidths=0.5, cbar_kws={"label": "Pairwise Pearson correlation"}, ax=ax)
        ax.set(title="CWC within-row chemistry correlations\n(pairwise sample counts shown; descriptive only)")
        fig.tight_layout()
        out = REPORT_DIR / "cwc_pairwise_correlations.png"
        fig.savefig(out, dpi=180, bbox_inches="tight")
        plt.close(fig)
        created.append(out.name)

    return created


def run_eda() -> dict[str, Any]:
    """Re-run preprocessing, profile the actual raw CSVs, and save EDA outputs."""
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    provenance = process_all()
    frames = {dataset_key: _load_processed(dataset_key) for dataset_key in DATASETS}
    summaries: list[dict[str, Any]] = []
    missing_rows: list[dict[str, Any]] = []
    numeric_rows: list[dict[str, Any]] = []
    outlier_rows: list[dict[str, Any]] = []
    domain_rows: list[dict[str, Any]] = []
    for dataset_key, frame in frames.items():
        summary, missing, numeric, outliers, domain = _build_summary(dataset_key, frame)
        summaries.append(summary)
        missing_rows.extend(missing)
        numeric_rows.extend(numeric)
        outlier_rows.extend(outliers)
        domain_rows.extend(domain)

    missing_df = pd.DataFrame(missing_rows)
    summary_df = pd.DataFrame(summaries)
    numeric_df = pd.DataFrame(numeric_rows)
    outlier_df = pd.DataFrame(outlier_rows)
    domain_df = pd.DataFrame(domain_rows)
    site_rows: list[dict[str, Any]] = []
    for dataset_key, frame in frames.items():
        grouped = frame.groupby("source_site", dropna=False, observed=True)
        for site, rows in grouped:
            ts = rows["source_timestamp_naive"].dropna()
            item: dict[str, Any] = {
                "dataset_key": dataset_key,
                "source_site": site,
                "rows": int(len(rows)),
                "timestamp_min_naive": ts.min().isoformat() if not ts.empty else "",
                "timestamp_max_naive": ts.max().isoformat() if not ts.empty else "",
            }
            for feature in CANONICAL_FEATURES:
                item[f"{feature}_non_missing"] = int(rows[feature].notna().sum())
            site_rows.append(item)
    site_df = pd.DataFrame(site_rows)

    summary_df.to_csv(REPORT_DIR / "dataset_summary.csv", index=False)
    missing_df.to_csv(REPORT_DIR / "feature_missingness.csv", index=False)
    numeric_df.to_csv(REPORT_DIR / "canonical_feature_summary.csv", index=False)
    outlier_df.to_csv(REPORT_DIR / "iqr_outlier_screen.csv", index=False)
    domain_df.to_csv(REPORT_DIR / "measurement_domain_screening.csv", index=False)
    site_df.to_csv(REPORT_DIR / "station_coverage.csv", index=False)
    (REPORT_DIR / "preprocessing_provenance.json").write_text(
        json.dumps(provenance, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    charts = _write_charts(frames, missing_df, site_df)
    result = {
        "datasets": summaries,
        "charts": charts,
        "reports": [
            "dataset_summary.csv",
            "feature_missingness.csv",
            "canonical_feature_summary.csv",
            "iqr_outlier_screen.csv",
            "measurement_domain_screening.csv",
            "station_coverage.csv",
            "preprocessing_provenance.json",
        ],
        "class_label_columns_found": [],
        "labels_fabricated": False,
        "cross_dataset_join_performed": False,
        "imputation_performed": False,
        "outlier_rows_removed": False,
    }
    (REPORT_DIR / "eda_run_summary.json").write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    return result


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps(run_eda(), indent=2, ensure_ascii=False))
