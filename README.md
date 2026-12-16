# Pula Data Engineering Assessment

## Project Overview

This project implements a data engineering pipeline for Indian district-level crop statistics and administrative district boundaries. It prepares crop production data for agricultural insurance analysis through ingestion, transformation, automated data quality checks, geospatial integration, and reporting.

The pipeline uses Python, DuckDB, Pandas, GeoPandas, Shapely, PyProj, and Matplotlib.

## Assessment Coverage

### Part A — Data Ingestion and Modelling

- Preserves the original crop production CSV in a raw DuckDB table.
- Creates cleaned and standardised data.
- Builds state, district, crop, and season dimension tables.
- Creates a district-level crop fact table with calculated yield in tonnes per hectare.
- Enforces primary-key constraints on the state dimension.
- Supports repeatable database builds.

### Part B — Automated Data Quality

Nine automated checks cover required identifiers, duplicate business keys, valid crop years, area and production validity, missing and zero production, extreme yields, and yield calculation consistency.

Checks are classified as blocking failures or warnings. Results include failure counts and sample records.

See `reports/dq_report.md`.

### Part C — Geospatial Integration

- Matches crop district records to ADM2 administrative boundaries.
- Calculates district land area in hectares using an appropriate equal-area projection.
- Flags reported crop areas exceeding district land area.
- Calculates average rice yield for 2010–2014.
- Exports a GeoPackage, unmatched-district CSV, and static choropleth map.

See `reports/geospatial_report.md`.

### Part D — Architecture Design

The proposed production architecture, including ingestion orchestration, storage, reruns, quality gates, monitoring, and consumer notifications, is documented in `DESIGN.md`.

## Repository Structure

```text
pula-data-engineer-assessment/
├── data/
│   ├── raw/
│   └── processed/
├── notebooks/
│   └── 01_crop_data_exploration.ipynb
├── src/
│   ├── ingestion/
│   │   └── build_database.py
│   ├── quality/
│   │   └── run_checks.py
│   └── geospatial/
│       └── build_geospatial.py
├── outputs/
│   ├── figures/
│   ├── district_rice_yield_2010_2014.gpkg
│   └── unmatched_districts.csv
├── reports/
│   ├── dq_report.md
│   └── geospatial_report.md
├── run_pipeline.py
├── requirements.txt
├── DESIGN.md
├── AI_USAGE.md
├── PART_A_NOTES.md
├── PART_B_NOTES.md
└── PART_C_NOTES.md
```

## Requirements

- Python compatible with the pinned packages in `requirements.txt`
- Git
- The three source datasets listed below

## Input Data

Download the original assessment datasets and place them in `data/raw/` using these exact filenames:

1. `crop_production.csv`
2. `geoBoundaries-IND-ADM1.geojson`
3. `geoBoundaries-IND-ADM2.geojson`

Use the original source links and dataset references supplied in the assessment instructions.

Raw input files and generated database files are excluded from Git to avoid committing large datasets and derived binary files.

## Setup

Clone the repository:

```bash
git clone https://github.com/Vincent-Muteti/pula-data-engineer-assessment.git
cd pula-data-engineer-assessment
```

Create and activate a virtual environment:

```bash
python -m venv .venv
source .venv/Scripts/activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Place the three input datasets in `data/raw/`.

## Running the Complete Pipeline

From the repository root, run:

```bash
python run_pipeline.py
```

This single command:

1. Builds the DuckDB database.
2. Creates the cleaned data, dimension tables, and fact table.
3. Executes all nine automated data quality checks.
4. Generates the data quality report.
5. Performs district boundary matching and geospatial calculations.
6. Exports the GeoPackage, unmatched-district CSV, map, and geospatial report.

The pipeline stops if a blocking error occurs.

## Main Outputs

| Output | Description |
|---|---|
| `data/processed/pula.duckdb` | Analytical DuckDB database |
| `reports/dq_report.md` | Automated data quality results |
| `reports/geospatial_report.md` | Geospatial matching and area analysis |
| `outputs/district_rice_yield_2010_2014.gpkg` | District rice yield geospatial dataset |
| `outputs/figures/rice_yield_2010_2014.png` | Rice yield choropleth map |
| `outputs/unmatched_districts.csv` | Districts not matched to boundaries |

## Key Execution Results

The completed pipeline produced the following results:

- **246,091** crop production records processed.
- **246,091** records in the fact table.
- **9** automated data quality rules executed.
- **0** blocking data quality failures.
- **8,222** warning-level failures across missing production, zero production, and extreme yields.
- **569 of 652** unique crop districts matched to administrative boundaries.
- **87.27%** district matching rate.
- **503** districts with rice yield observations for 2010–2014.
- **46** district area exceedance flags.

These results are generated from the supplied assessment datasets and should be interpreted alongside the reports and documented limitations.

## Assumptions and Limitations

- The original crop production data is preserved in the raw layer.
- Missing production values are not imputed; affected yields remain unavailable.
- Zero production values are retained and flagged because they may represent genuine crop failures or reporting issues.
- Extremely high yields are flagged for investigation rather than automatically deleted.
- District matching uses standardised names and documented aliases. The unmatched output retains records that could not be confidently matched.
- Crop area exceedance flags identify records requiring investigation; they do not independently establish the cause of the discrepancy.
- The geospatial analysis uses the available administrative boundary dataset, which may not perfectly align with historical district names and boundaries.

## Time Spent

Approximately 5 hours of focused work covering data exploration, pipeline development, data quality validation, geospatial analysis, debugging, testing, and documentation.

## Potential Next Steps

- Investigate unresolved district matches and historical administrative boundary changes.
- Validate extreme crop production and area records against authoritative source data.
- Add automated regression tests for the ingestion, quality, and geospatial components.
- Extend the pipeline to support additional crops, years, states, and countries.
- Implement the proposed orchestration, monitoring, and alerting architecture in a cloud environment.

## AI Usage

AI assistance and the areas in which it was used are disclosed in `AI_USAGE.md`.