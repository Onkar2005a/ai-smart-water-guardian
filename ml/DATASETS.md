# Dataset inventory and source cards

Acquisition review date: **2026-12-13** (Asia/Calcutta). Both local source CSVs were downloaded from the Government of India's National Water Data Portal (NWDP/NWIC). Raw files are preserved unmodified locally and excluded from version control. Dataset metadata calls the license **“Other (Open)”** but does not identify a standard license text or reuse conditions. Treat these files as research-review material; do not redistribute until the portal publisher's permitted reuse terms are confirmed.

## Comparison

| Dataset | Publisher and source | Actual local dimensions | Actual coverage | Direct measurements available | License / collection method | Fitness and limits |
| --- | --- | ---: | --- | --- | --- | --- |
| Andhra Pradesh surface-water chemical parameters (manual) | Central Water Commission (CWC), [NWDP resource record](https://nwdp.nwic.gov.in/en/dataset/surface-water-quality-manual-chemical-parameters-andhra-pradesh-central-water-commission-cwc/resource/b984b7a9-958b-4d46-8f6d-02ccbc8afdcf) and [CSV resource](https://nwdp.nwic.gov.in/dataset/4e4c6fcc-6f5a-4a7f-822c-a101581e4767/resource/b984b7a9-958b-4d46-8f6d-02ccbc8afdcf/download/swq_chemical_parameter_manual_cwc_ap_2021_2025.csv) | **1,434 rows × 52 source columns** | 2021-01-01 08:00 to 2025-04-21 08:41; 22 stations; 757 distinct timestamps and 1,434 unique station/time pairs; source does not declare timezone | pH: **1,432/1,434**; directly named total dissolved solids: **1,414/1,434**, mg/L. No turbidity, water temperature, or water level. Other chemistry fields are present. | Portal metadata: “Other (Open)”; manual acquisition, as described by CWC/NWDP. Exact license terms, sample protocol, and station-specific calibration metadata need confirmation. | Best acquired source for descriptive pH/TDS relationships and cautious site/time exploratory analysis. Sampling is manual/irregular and is not ESP32 telemetry. No quality-class label. Not suitable for validating live high-frequency forecasts or potable-water safety. |
| Andhra Pradesh surface-water physical parameters (manual) | Central Pollution Control Board (CPCB), [NWDP resource record](https://nwdp.nwic.gov.in/en/dataset/surface-water-quality-manual-physical-parameters-cpcb/resource/5b6b9c20-0af6-4af4-bb0c-16cb7d40b10e) and [CSV resource](https://nwdp.nwic.gov.in/dataset/c547abaa-fbdc-4f46-b152-dc023be0c75c/resource/5b6b9c20-0af6-4af4-bb0c-16cb7d40b10e/download/swq_physical_parameter_manual_cpcb_ap_2021_2025.csv) | **1,393 rows × 25 source columns** | 2021-01-01 08:30 to 2021-12-27 08:30; 214 stations; 202 distinct timestamps and 1,393 unique station/time pairs; source does not declare timezone. Despite the resource title's 2021–2025 range, this local file contains 2021 records only. | Turbidity: **66/1,393** (4.74%), NTU. Temperature column exists but **0/1,393** populated. pH and direct TDS are absent. Electrical conductivity is 1,071/1,393, µS/cm, and is kept as conductivity. “Total Solids” exists but is not TDS. | Portal metadata: “Other (Open)”; manual monthly physical monitoring is described by NWDP. Exact license terms, lab/field method, and calibration metadata need confirmation. | Very sparse turbidity, no populated temperature and no pH/direct TDS. Cannot train a complete ESP32 feature model or label quality. Useful for documenting missingness and feature-domain mismatch only. |

The dimensions above were computed from the downloaded CSV files, not copied from portal preview counts. SHA-256 checksums:

- CWC chemical CSV: `3b6a050078a3c4483f9e3760db13c457193a118db47e9ebd428901a808e3f90d`
- CPCB physical CSV: `4b8d352b5e6633f6d0d84d55e63c6c00409e452112077415202bd2d0d6d17dce`

The source site is represented as a monitoring station, not assumed to equal an onboarded domestic/industrial customer site. No records from CWC and CPCB were merged.

## Candidate sources reviewed but not acquired

- Environment and Climate Change Canada (ECCC), [Automated Fresh Water Quality Monitoring and Surveillance Data](https://open.canada.ca/data/en/dataset/f258b0c8-7871-4572-b567-1ba2bd55f1b6): metadata describes hourly monitoring at 23+ locations, including pH, water temperature, specific conductance, dissolved oxygen, and turbidity, under the Open Government Licence—Canada. The linked data resource failed during retrieval (redirected to a 404 page), so no data were downloaded or analyzed. No direct TDS is promised.
- Kaggle, [Water Quality / Water Potability](https://www.kaggle.com/datasets/adityakadiwal/water-potability): a secondary review describes 3,276 rows and a binary `Potability` field, but provenance and label generation are not sufficiently documented for environmental validation; the `Solids` feature is not assumed to be TDS. It is not acquired and is not included in any report or test result. Kaggle's listing describes CC0; verify the source listing and underlying provenance before any future use.
- USGS, [Water Data APIs](https://api.waterdata.usgs.gov/): the portal offers substantial station-based observation data, but parameter coverage, units, sampling cadence, and site continuity would need query-specific curation. Specific conductance is not directly substituted for TDS. No USGS extract was acquired for this milestone.

## Source integrity and handling

- Each original file has a local SHA-256 checksum recorded above and is independently mapped in `src/preprocess.py`.
- Raw files are not rewritten, normalized, imputed, deduplicated, or joined.
- Processed outputs retain source fields, raw timestamp text, record/site identifiers where provided, source publisher, source filename, checksum, parser status, and source-row number.
- Timestamp values are retained as naive source-local values because no timezone is declared. Do not reinterpret as UTC without source confirmation.
- Portal license metadata is not sufficient to establish permission for redistribution or commercial use. Keep raw files outside Git.
