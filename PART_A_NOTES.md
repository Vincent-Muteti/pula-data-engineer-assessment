# Part A — Data Ingestion and Modelling

## 1. Objective

The objective of Part A was to ingest the original Indian crop production dataset into DuckDB, preserve the source data, create a standardized analytical layer, and build a fact table suitable for historical district-level crop yield analysis.

## 2. Database and ingestion approach

DuckDB was selected as the analytical database because it is lightweight, open-source, and suitable for local analytical workloads without requiring a separate database server.

The pipeline is implemented in `src/ingestion/build_database.py`.

The original CSV is loaded into `raw_crop_production`, with all source fields initially read as text to preserve their original values.

## 3. Data transformation

A clean table, `clean_crop_production`, is generated programmatically from the raw table.

The transformations include:

- Trimming leading and trailing whitespace.
- Standardizing state, district, season and crop names to uppercase.
- Converting crop year to an integer.
- Converting area and production to numeric types.
- Preserving missing production as NULL.

The original CSV is not manually modified.

## 4. Database model

The database is structured into raw, clean, dimension, and fact layers.

| Table | Purpose |
|---|---|
| `raw_crop_production` | Preserves the original source records. |
| `clean_crop_production` | Standardizes text and converts fields to appropriate data types. |
| `dim_state` | State lookup table with an enforced primary key. |
| `dim_district` | Unique state–district combinations. |
| `dim_crop` | Crop lookup table. |
| `dim_season` | Season lookup table. |
| `fact_crop_yield` | Central analytical table containing crop production, area, and calculated yield. |

The `dim_state` table uses `state_id` as its primary key and enforces uniqueness and non-null constraints on `state_name`.

The fact table enforces a composite primary key consisting of:

`state_name, district_name, crop_year, season, crop`

This prevents duplicate business records for the same state, district, year, season, and crop.

## 5. Yield calculation and missing-value treatment

Yield is calculated as:

**Yield (tonnes/hectare) = Production (tonnes) / Area (hectares)**

Yield is left NULL when production is missing or area is not positive.

Missing production is retained and explicitly flagged. Zero production is also retained and separately flagged rather than automatically treated as missing.

No unsupported production imputation is performed.

## 6. Idempotency and initial validation

The pipeline recreates its database tables rather than appending records. It was executed twice to test repeatability.

Both executions produced identical results:

| Validation metric | Result |
|---|---:|
| Raw records | 246,091 |
| Fact records | 246,091 |
| State lookup records | 33 |
| District lookup records | 652 |
| Crop lookup records | 124 |
| Season lookup records | 6 |
| Records with calculated yield | 242,361 |
| Missing production | 3,730 |
| Zero production | 3,523 |
| Duplicate business keys | 0 |

The 652 district lookup entries represent distinct state–district combinations, rather than distinct district names alone.

These results provide an initial validation of the ingestion and modelling pipeline. Further constraint and data-quality tests are documented separately.

## 7. Limitations and next steps

The initial pipeline establishes the raw, clean, lookup and fact layers. Further work will include explicit database constraint verification, automated data-quality checks, geospatial matching and production-readiness improvements.