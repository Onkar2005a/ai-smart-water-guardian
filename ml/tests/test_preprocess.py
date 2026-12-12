"""Parser unit tests; inline test fixtures are not collected measurements."""

import pandas as pd

from ml.src.preprocess import prepare_frame


def _metadata(dataset_key: str) -> dict[str, str]:
    return {
        "dataset_key": dataset_key,
        "source_file": "unit-fixture.csv",
        "source_sha256": "0" * 64,
    }


def test_cwc_maps_only_direct_ph_and_tds_fields() -> None:
    fixture = pd.DataFrame({
        "SlNo": ["fixture-only"],
        "Station": ["fixture-site"],
        "Data Acquisition Time": ["01-02-2024 08:00"],
        "Potential of Hydrogen (pH)": ["7.2"],
        "Total Dissolved Solids (mg/L)": ["350"],
    })

    prepared, summary = prepare_frame(
        fixture,
        **_metadata("cwc_ap_chemical_2021_2025"),
    )

    assert prepared.loc[0, "feature_ph"] == 7.2
    assert prepared.loc[0, "feature_tds_mg_l"] == 350
    assert pd.isna(prepared.loc[0, "feature_turbidity_ntu"])
    assert pd.isna(prepared.loc[0, "feature_temperature_c"])
    assert pd.isna(prepared.loc[0, "feature_water_level_m"])
    assert prepared.loc[0, "source_timestamp_naive"].tzinfo is None
    assert summary["rows_removed"] == 0
    assert summary["imputation_performed"] is False
    assert summary["source_acquired_on"] == "2026-12-13"
    assert "nwdp.nwic.gov.in" in summary["source_data_url"]


def test_cpcb_total_solids_and_conductivity_are_not_tds() -> None:
    fixture = pd.DataFrame({
        "SlNo": ["fixture-only"],
        "Station": ["fixture-site"],
        "Data Acquisition Time": ["01-02-2021 08:30"],
        "Electric Conductivity (µS/cm)": ["410"],
        "Turbidity (NTU)": ["2.1"],
        "Temperature (ºC)": [""],
        "Total Solids (mg/L)": ["350"],
    })

    prepared, _ = prepare_frame(
        fixture,
        **_metadata("cpcb_ap_physical_2021_2025"),
    )

    assert prepared.loc[0, "feature_turbidity_ntu"] == 2.1
    assert pd.isna(prepared.loc[0, "feature_ph"])
    assert pd.isna(prepared.loc[0, "feature_tds_mg_l"])
    assert pd.isna(prepared.loc[0, "feature_temperature_c"])


def test_missing_marker_remains_missing_without_losing_raw_value() -> None:
    fixture = pd.DataFrame({
        "SlNo": ["fixture-only"],
        "Station": ["fixture-site"],
        "Data Acquisition Time": ["01-02-2024 08:00"],
        "Potential of Hydrogen (pH)": ["-"],
        "Total Dissolved Solids (mg/L)": ["not-a-number"],
    })

    prepared, summary = prepare_frame(
        fixture,
        **_metadata("cwc_ap_chemical_2021_2025"),
    )

    assert prepared.loc[0, "Potential of Hydrogen (pH)"] == "-"
    assert pd.isna(prepared.loc[0, "feature_ph"])
    assert pd.isna(prepared.loc[0, "feature_tds_mg_l"])
    assert summary["canonical_feature_parse_errors"]["feature_tds_mg_l"] == 1


def test_exact_duplicate_rows_are_flagged_but_preserved() -> None:
    fixture = pd.DataFrame({
        "SlNo": ["fixture-only", "fixture-only"],
        "Station": ["fixture-site", "fixture-site"],
        "Data Acquisition Time": ["01-02-2024 08:00", "01-02-2024 08:00"],
        "Potential of Hydrogen (pH)": ["7.2", "7.2"],
        "Total Dissolved Solids (mg/L)": ["350", "350"],
    })

    prepared, summary = prepare_frame(
        fixture,
        **_metadata("cwc_ap_chemical_2021_2025"),
    )

    assert len(prepared) == 2
    assert prepared["is_exact_duplicate_source_row"].sum() == 2
    assert summary["exact_duplicate_rows_flagged"] == 2


def test_obviously_out_of_domain_values_are_flagged_but_preserved() -> None:
    fixture = pd.DataFrame({
        "SlNo": ["fixture-only"],
        "Station": ["fixture-site"],
        "Data Acquisition Time": ["01-02-2024 08:00"],
        "Potential of Hydrogen (pH)": ["15"],
        "Total Dissolved Solids (mg/L)": ["-4"],
    })

    prepared, summary = prepare_frame(
        fixture,
        **_metadata("cwc_ap_chemical_2021_2025"),
    )

    assert prepared.loc[0, "feature_ph"] == 15
    assert prepared.loc[0, "feature_tds_mg_l"] == -4
    assert bool(prepared.loc[0, "screen_feature_ph_out_of_domain"])
    assert bool(prepared.loc[0, "screen_feature_tds_mg_l_out_of_domain"])
    assert summary["domain_screening_flagged_counts"]["feature_ph"] == 1
