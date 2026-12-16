# Part C — Geospatial Integration Notes

## Objective

Integrate the cleaned crop production data with India's district administrative boundaries, calculate district land area, assess crop-area plausibility, and produce a district-level rice yield dataset and map.

## Boundary data

The geospatial workflow uses:
- ADM1 GeoJSON for state boundaries.
- ADM2 GeoJSON for district boundaries.
- Crop production records stored in DuckDB.

The ADM2 dataset contains 735 district boundary features. Spatial assignment to ADM1 state polygons successfully assigned 734 features, leaving one without a state assignment.

## District matching

The crop dataset contains 652 unique state-district combinations.

| Metric | Result |
|---|---:|
| Unique crop districts | 652 |
| Matched districts | 569 |
| Unmatched districts | 83 |
| Match rate | 87.27% |

Matching uses normalized state and district names, with a limited set of documented aliases for known naming differences.

Unmatched districts are retained in `outputs/unmatched_districts.csv`. Each record includes the source state and district, the reason for the unmatched status, and a recommended resolution.

Fuzzy matching was not used to force uncertain matches. This avoids attaching crop statistics to potentially incorrect district polygons, particularly where administrative boundaries have changed over time.

## District land area and plausibility

District polygon areas are calculated using the equal-area projected CRS EPSG:6933. Areas are converted from square metres to hectares.

The workflow compares district land area with the maximum single reported crop-area observation associated with each matched district.

A total of 46 districts were flagged where a single reported crop-area observation exceeds the calculated district land area.

These are screening flags rather than confirmed errors. Crop-area figures can reflect reporting inconsistencies, aggregation issues, or differences in source definitions. The flags should therefore be investigated rather than automatically treated as invalid.

The exported GeoPackage retains the calculated district area and crop-area comparison fields.

## Rice yield analysis

The analysis selects rice records from 2010 through 2014.

For each matched district, average rice yield is calculated as:

Total rice production (tonnes) / Total rice area (hectares)

Records with missing production or non-positive area are excluded from the yield calculation. This produces an area-weighted yield rather than an unweighted average of individual annual observations.

The output contains 569 matched district features, of which 503 have a calculated rice yield. The remaining 66 have no usable rice yield for the selected period.

## Deliverables

| Deliverable | Location |
|---|---|
| District rice yield GeoPackage | `outputs/district_rice_yield_2010_2014.gpkg` |
| Rice yield map | `outputs/figures/rice_yield_2010_2014.png` |
| Unmatched district records | `outputs/unmatched_districts.csv` |
| Geospatial processing report | `reports/geospatial_report.md` |
| Geospatial pipeline script | `src/geospatial/build_geospatial.py` |

## Limitations and assumptions

1. Administrative boundary data may represent a different administrative vintage from the historical crop records.
2. District names and administrative divisions have changed over time. The 87.27% match rate reflects the documented matching approach and available boundary dataset.
3. One ADM2 polygon could not be assigned to an ADM1 state polygon.
4. The 46 crop-area exceedance flags identify records requiring investigation; they do not establish that the source values are incorrect.
5. The rice yield output is a weighted summary for 2010–2014, not a separate annual yield time series.
6. Unmatched districts are preserved for review rather than silently discarded or assigned through uncertain matching.

