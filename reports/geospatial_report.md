# Geospatial Integration Report

## 1. Overview

This step links district-level crop production records to ADM2 district
polygons and ADM1 state boundaries.

- Crop records read from DuckDB: **246,091**
- ADM1 state polygons loaded: **36**
- ADM2 district polygons loaded: **735**
- ADM2 polygons assigned to a state: **734**
- ADM2 polygons without a state assignment: **1**

## 2. District Matching

Matching uses normalized state and district names. Normalization removes
diacritics, standardizes case, and removes punctuation. A small set of
documented district aliases is applied only when the target name exists
in the boundary dataset.

- Unique crop state-district pairs: **652**
- Matched crop districts: **569**
- Unmatched crop districts: **83**
- District match rate: **87.27%**
- Ambiguous boundary keys excluded: **0**

Unmatched districts are exported to
`outputs/unmatched_districts.csv`, with a reason and recommended
resolution for each record.

### Unmatched districts by state

| state_name | unmatched_district_count |
| --- | --- |
| UTTAR PRADESH | 11 |
| WEST BENGAL | 9 |
| JAMMU AND KASHMIR | 7 |
| CHHATTISGARH | 6 |
| UTTARAKHAND | 5 |
| MAHARASHTRA | 4 |
| TELANGANA | 4 |
| RAJASTHAN | 4 |
| ODISHA | 4 |
| MADHYA PRADESH | 4 |
| KARNATAKA | 4 |
| JHARKHAND | 4 |
| ASSAM | 3 |
| PUNJAB | 3 |
| TAMIL NADU | 2 |
| TRIPURA | 2 |
| ANDHRA PRADESH | 2 |
| ANDAMAN AND NICOBAR ISLANDS | 1 |
| GUJARAT | 1 |
| BIHAR | 1 |
| PUDUCHERRY | 1 |
| MEGHALAYA | 1 |

### Applied district aliases

- ANDHRA PRADESH: VISAKHAPATANAM -> VISAKHAPATNAM
- KARNATAKA: DAKSHIN KANNAD -> DAKSHINA KANNADA
- MAHARASHTRA: AHMEDNAGAR -> AHMADNAGAR
- PUDUCHERRY: PONDICHERRY -> PUDUCHERRY
- TAMIL NADU: TUTICORIN -> THOOTHUKKUDI
- WEST BENGAL: COOCHBEHAR -> KOCH BIHAR
- WEST BENGAL: HOOGHLY -> HUGLI
- WEST BENGAL: HOWRAH -> HAORA

## 3. District Land Area

District polygon area was calculated after projecting geometries to
**EPSG:6933**, an equal-area projection. Polygon area in square metres
was converted to hectares by dividing by 10,000.

Crop-area plausibility was screened by comparing each district's
largest single reported crop-area observation with its polygon land
area. The comparison does not sum across years or seasons, avoiding
double-counting repeated land use.

- Matched districts where the maximum single crop-area observation
  exceeds polygon area: **46**

An exceedance is a screening flag, not proof of an error. Differences
may reflect source reporting problems, boundary vintage differences,
or other inconsistencies requiring investigation.

## 4. Rice Yield, 2010–2014

Rice yield was aggregated by district for crop years 2010–2014.
The reported average is an area-weighted yield:

**Total rice production (tonnes) / total rice area (hectares)**

Only observations with non-null production and positive, non-null
area are included. Missing production is not imputed.

- Matched districts with rice yield observations: **503**
- Median district weighted rice yield: **2.140 tonnes/hectare**

The GeoPackage includes the weighted yield, contributing rice area,
production, and observation count.

## 5. Deliverables

- `outputs/district_rice_yield_2010_2014.gpkg`
- `outputs/figures/rice_yield_2010_2014.png`
- `outputs/unmatched_districts.csv`

## 6. Limitations

1. Name-based matching cannot reliably resolve every administrative
   boundary reorganization.
2. Unmatched districts require a reviewed historical-to-current
   district crosswalk before they can be safely assigned.
3. Polygon area is a geometric land-area approximation and may differ
   from official administrative land-area statistics.
4. Crop-area exceedances require investigation; they should not be
   interpreted as definitive proof that the polygon or crop record
   is incorrect.
5. Rice yield summarizes available records across the 2010–2014 period.
   It does not represent a complete annual time series.
