# Part B: Automated Data Quality Checks

## 1. Objective

The objective of Part B was to implement automated data quality checks that identify structural errors, invalid values, missing information, and implausible crop yields in the Indian crop production dataset.

The checks are executed automatically after the DuckDB database is rebuilt.

## 2. Implementation

The quality-check script is located at:

`src/quality/run_checks.py`

The script queries the `fact_crop_yield` table and executes nine automated rules.

The pipeline integration is implemented in:

`src/ingestion/build_database.py`

The quality checks run immediately after database ingestion and transformation.

## 3. Automated quality rules

| Rule | Description | Severity |
|---|---|---|
| DQ01 | Required identifiers | BLOCK |
| DQ02 | Duplicate business keys | BLOCK |
| DQ03 | Invalid crop years | BLOCK |
| DQ04 | Invalid crop area | BLOCK |
| DQ05 | Negative production | BLOCK |
| DQ06 | Missing production | WARN |
| DQ07 | Zero production | WARN |
| DQ08 | Extreme crop yields above 1,000 tonnes/ha | WARN |
| DQ09 | Yield calculation consistency | BLOCK |

Each rule reports its failure count and up to five sample failed records.

## 4. Severity and handling approach

**BLOCK:** Critical structural or calculation failures that prevent the pipeline from completing successfully.

**WARN:** Suspicious or incomplete records that are retained for investigation rather than automatically deleted.

Missing production values remain NULL and are excluded from yield calculations. Zero-production records are retained and flagged. Extreme yields are retained for investigation and should not automatically be treated as reliable observations in insurance analysis.

## 5. Execution results

The integrated pipeline was executed successfully against 246,091 records.

| Metric | Result |
|---|---:|
| Records evaluated | 246,091 |
| Quality rules executed | 9 |
| Rules with zero failures | 6 |
| Blocking failures | 0 |
| Warning-rule failures | 8,222 |

Individual warning results:

- Missing production: 3,730 records.
- Zero production: 3,523 records.
- Extreme yields: 969 records.

These warning counts are rule-level counts and should not be interpreted as 8,222 unique records.

## 6. Three major risks to insurance yield analysis

### Missing production

Missing production prevents yield calculation and can introduce bias if affected districts or states are disproportionately excluded.

### Extreme reported yields

Implausibly high yields can distort historical averages, expected production estimates, and insurance pricing.

### Zero production

Zero production may represent genuine crop failure or reporting problems. Treating all such observations identically without investigation can distort risk estimates.

## 7. Reporting

The automated report is generated at:

`reports/dq_report.md`

It contains overall results, rule-level failure counts, severity classifications, sample records, and recommendations for handling the major data-quality issues.

## 8. Limitations and next steps

- The 1,000 tonnes/ha threshold is an investigation threshold, not a universal agronomic limit.
- Extreme values require crop-specific and regional validation.
- Missing and zero production should be monitored across states, districts, crops, and years.
- Future improvements could include configurable thresholds, historical quality monitoring, and automated alerts when failure rates change.