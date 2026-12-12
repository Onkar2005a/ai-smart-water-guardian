# Data dictionary

## Canonical sensor features

Canonical names exist only where the source has a direct, semantically matching field. An absent feature is null; no proxy conversion is applied.

| Canonical column | Meaning | Canonical unit | CWC source | CPCB source | Observed availability |
| --- | --- | --- | --- | --- | --- |
| `feature_ph` | Measured pH | pH scale (unitless) | `Potential of Hydrogen (pH)` | Not present | CWC 1,432/1,434; CPCB 0 |
| `feature_tds_mg_l` | Total dissolved solids | mg/L | `Total Dissolved Solids (mg/L)` | Not present | CWC 1,414/1,434; CPCB 0 |
| `feature_turbidity_ntu` | Turbidity | NTU | Not present | `Turbidity (NTU)` | CWC 0; CPCB 66/1,393 |
| `feature_temperature_c` | Water temperature | °C | Not present | `Temperature (ºC)` | 0 in both files; CPCB column is entirely empty |
| `feature_water_level_m` | Operational water-level measurement | m | Not present | Not present | 0 in both files |

## Provenance and parser fields

| Column | Definition |
| --- | --- |
| `source_dataset_key` | Stable source-specific key from the curated ingestion mapping. |
| `source_file` | Original source filename. |
| `source_file_sha256` | Checksum of the unmodified original CSV; identifies the data version used. |
| `source_agency` | Publisher recorded in the dataset resource metadata. |
| `source_page_url` / `source_data_url` | Dataset resource page and direct download URL used for this extract. |
| `source_license_metadata` | Portal's reported reuse field, including the caveat that “Other (Open)” has no identified standard license terms. |
| `source_collection_method` | Collection mode as described by the portal/publisher; not a claim that the file provides detailed sample or calibration methods. |
| `source_acquired_on` | Local extraction date recorded for this source-file version. |
| `source_row_number` | One-based original data-row index after CSV header parsing. |
| `source_record_id` | Original `SlNo` where present; retained as text. It is not assumed globally unique. |
| `source_site` | Original `Station` value; a source station, not a product tenant/site ID. |
| `source_time_raw` | Original `Data Acquisition Time` string. |
| `source_timestamp_naive` | Parsed timestamp with no timezone attached because the source does not specify one. |
| `source_time_zone_status` | Explicit note that source timezone is undeclared. |
| `timestamp_parse_error` | True if a non-null source timestamp could not be parsed using the documented format. |
| `is_exact_duplicate_source_row` | Marks all rows in an exact duplicate group across original source columns. Rows are retained for review. |
| `screen_<canonical-feature>_out_of_domain` | Nullable coarse screening flag: pH outside 0–14 or negative TDS/turbidity is flagged; missing values stay null. These are broad measurement-domain checks, not regulatory/safety limits. Flags do not delete or rewrite source/canonical values. Temperature and water-level bounds are unset pending source/sensor-specific definitions. |

## Unmapped source fields

- CPCB `Electric Conductivity (µS/cm)` remains conductivity. No assumed conversion factor is defensible without chemistry context, calibration, and reference method.
- CPCB `Total Solids (mg/L)` remains total solids. It is not the same named measurand as total dissolved solids and does not populate `feature_tds_mg_l`.
- Temperature is only considered observed when a direct numeric source value is present. Empty source columns stay null.
- Any nonnumeric value other than documented missing markers is retained in the source field, maps to null in its canonical numeric feature, and increments that feature's parse-error count.
- EDA IQR fences are statistical screens, not physical validity ranges. The pipeline separately flags only obvious pH-domain and negative concentration/turbidity values; flagged observations are retained and must be checked against source methods and qualified sensor specifications.
