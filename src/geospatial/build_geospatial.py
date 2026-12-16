
from pathlib import Path
import re
import unicodedata

import duckdb
import geopandas as gpd
import matplotlib.pyplot as plt
import pandas as pd


# ---------------------------------------------------------------------
# PATHS AND SETTINGS
# ---------------------------------------------------------------------

ROOT = Path(__file__).resolve().parents[2]

RAW_DIR = ROOT / "data" / "raw"
DB_PATH = ROOT / "data" / "processed" / "pula.duckdb"

ADM1_PATH = RAW_DIR / "geoBoundaries-IND-ADM1.geojson"
ADM2_PATH = RAW_DIR / "geoBoundaries-IND-ADM2.geojson"

OUTPUT_DIR = ROOT / "outputs"
FIGURE_DIR = OUTPUT_DIR / "figures"
REPORT_DIR = ROOT / "reports"

GPKG_PATH = OUTPUT_DIR / "district_rice_yield_2010_2014.gpkg"
MAP_PATH = FIGURE_DIR / "rice_yield_2010_2014.png"
UNMATCHED_PATH = OUTPUT_DIR / "unmatched_districts.csv"
REPORT_PATH = REPORT_DIR / "geospatial_report.md"

AREA_CRS = "EPSG:6933"
RICE_START_YEAR = 2010
RICE_END_YEAR = 2014


# Conservative aliases. An alias is only applied when its target
# actually exists in the boundary dataset.
DISTRICT_ALIASES = {
    ("ANDHRA PRADESH", "KADAPA"): "CUDDAPAH",
    ("ANDHRA PRADESH", "VISAKHAPATANAM"): "VISAKHAPATNAM",
    ("KARNATAKA", "DAKSHIN KANNAD"): "DAKSHINA KANNADA",
    ("MAHARASHTRA", "AHMEDNAGAR"): "AHMADNAGAR",
    ("PUDUCHERRY", "PONDICHERRY"): "PUDUCHERRY",
    ("PUNJAB", "NAWANSHAHR"): "SHAHEED BHAGAT SINGH NAGAR",
    ("TAMIL NADU", "TUTICORIN"): "THOOTHUKKUDI",
    ("WEST BENGAL", "COOCHBEHAR"): "KOCH BIHAR",
    ("WEST BENGAL", "HOOGHLY"): "HUGLI",
    ("WEST BENGAL", "HOWRAH"): "HAORA",
}

STATE_ALIASES = {
    "DADRA AND NAGAR HAVELI":
        "DADRA AND NAGAR HAVELI AND DAMAN AND DIU",
}


# ---------------------------------------------------------------------
# HELPERS
# ---------------------------------------------------------------------

def normalize_name(value):
    """Normalize names for conservative administrative-area matching."""
    if pd.isna(value):
        return ""

    value = str(value).strip()
    value = unicodedata.normalize("NFKD", value)
    value = "".join(
        char for char in value
        if not unicodedata.combining(char)
    )

    value = value.upper()
    value = value.replace("&", " AND ")
    value = re.sub(r"[^A-Z0-9]+", " ", value)
    value = re.sub(r"\s+", " ", value).strip()

    return value


def require_file(path):
    if not path.exists():
        raise FileNotFoundError(f"Required file not found: {path}")


def markdown_table(dataframe):
    """Render a small pandas DataFrame as Markdown without extra packages."""
    if dataframe.empty:
        return "_None._"

    columns = [str(column) for column in dataframe.columns]

    rows = [
        [str(value).replace("|", "\\|") for value in row]
        for row in dataframe.fillna("").itertuples(index=False, name=None)
    ]

    header = "| " + " | ".join(columns) + " |"
    divider = "| " + " | ".join(["---"] * len(columns)) + " |"

    body = [
        "| " + " | ".join(row) + " |"
        for row in rows
    ]

    return "\n".join([header, divider] + body)


# ---------------------------------------------------------------------
# MAIN PIPELINE
# ---------------------------------------------------------------------

def main():

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    FIGURE_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)

    for path in [DB_PATH, ADM1_PATH, ADM2_PATH]:
        require_file(path)

    print("Loading administrative boundary files...")

    adm1 = gpd.read_file(ADM1_PATH)
    adm2 = gpd.read_file(ADM2_PATH)

    if adm1.crs is None or adm2.crs is None:
        raise ValueError("An administrative boundary file has no CRS.")

    if "shapeName" not in adm1.columns:
        raise ValueError("ADM1 file does not contain shapeName.")

    if "shapeName" not in adm2.columns:
        raise ValueError("ADM2 file does not contain shapeName.")

    adm1 = adm1.to_crs("EPSG:4326").copy()
    adm2 = adm2.to_crs("EPSG:4326").copy()

    adm1 = adm1[
        adm1.geometry.notna() & ~adm1.geometry.is_empty
    ].copy()

    adm2 = adm2[
        adm2.geometry.notna() & ~adm2.geometry.is_empty
    ].copy()

    # Stable identifier prevents districts with identical names in
    # different states from receiving each other's state assignment.
    adm2 = adm2.reset_index(drop=True)
    adm2["_adm2_id"] = adm2.index

    adm1["state_boundary_name"] = adm1["shapeName"]
    adm1["state_norm"] = adm1["state_boundary_name"].apply(
        normalize_name
    )

    adm2["district_boundary_name"] = adm2["shapeName"]
    adm2["district_norm"] = adm2["district_boundary_name"].apply(
        normalize_name
    )

    # Repair invalid geometries before spatial operations.
    adm1["geometry"] = adm1.geometry.make_valid()
    adm2["geometry"] = adm2.geometry.make_valid()

    # -----------------------------------------------------------------
    # ASSIGN DISTRICT POLYGONS TO STATES
    # -----------------------------------------------------------------

    print("Assigning district polygons to states...")

    adm2_points = adm2[
        ["_adm2_id", "district_boundary_name", "district_norm", "geometry"]
    ].copy()

    adm2_points["geometry"] = (
        adm2_points.geometry.representative_point()
    )

    state_polygons = adm1[
        ["state_boundary_name", "state_norm", "geometry"]
    ].copy()

    state_join = gpd.sjoin(
        adm2_points,
        state_polygons,
        how="left",
        predicate="within"
    )

    # Retain one spatial state assignment per original ADM2 polygon.
    # Use a stable polygon ID rather than district name: district names
    # can legitimately repeat across different states.
    state_lookup = (
        state_join[
            ["_adm2_id", "state_boundary_name", "state_norm"]
        ]
        .drop_duplicates(subset=["_adm2_id"], keep="first")
    )

    # ADM2 does not normally contain state columns, but drop them
    # defensively so the merge always produces predictable column names.
    adm2 = adm2.drop(
        columns=["state_boundary_name", "state_norm"],
        errors="ignore"
    ).merge(
        state_lookup,
        on="_adm2_id",
        how="left",
        validate="one_to_one"
    )

    assigned_boundary_count = int(
        adm2["state_norm"].notna().sum()
    )

    unassigned_boundary_count = int(
        adm2["state_norm"].isna().sum()
    )

    print(f"ADM2 polygons loaded: {len(adm2):,}")
    print(
        "ADM2 polygons assigned to a state: "
        f"{assigned_boundary_count:,}"
    )
    print(
        "ADM2 polygons without a state assignment: "
        f"{unassigned_boundary_count:,}"
    )

    # -----------------------------------------------------------------
    # LOAD CROP DATA
    # -----------------------------------------------------------------

    print("Loading crop records from DuckDB...")

    con = duckdb.connect(str(DB_PATH), read_only=True)

    try:
        crop = con.execute("""
            SELECT
                state_name,
                district_name,
                crop_year,
                season,
                crop,
                area_hectares,
                production_tonnes,
                yield_tonnes_per_hectare
            FROM fact_crop_yield
        """).df()
    finally:
        con.close()

    crop["state_norm"] = crop["state_name"].apply(normalize_name)

    crop["district_norm_original"] = crop["district_name"].apply(
        normalize_name
    )

    crop["district_norm"] = crop["district_norm_original"]

    # Normalize the state name used for the Dadra and Nagar Haveli
    # administrative reorganization.
    crop["state_norm"] = crop["state_norm"].replace(STATE_ALIASES)

    # Apply district aliases only when the proposed target exists
    # in the boundary data for that state.
    available_boundary_keys = set(
        zip(
            adm2.loc[
                adm2["state_norm"].notna(), "state_norm"
            ],
            adm2.loc[
                adm2["state_norm"].notna(), "district_norm"
            ]
        )
    )

    applied_aliases = []

    for (state_name, source_name), target_name in DISTRICT_ALIASES.items():

        target_key = (
            normalize_name(state_name),
            normalize_name(target_name)
        )

        if target_key in available_boundary_keys:

            source_key = (
                normalize_name(state_name),
                normalize_name(source_name)
            )

            mask = (
                (crop["state_norm"] == source_key[0])
                & (crop["district_norm"] == source_key[1])
            )

            if mask.any():
                crop.loc[mask, "district_norm"] = target_key[1]

                applied_aliases.append(
                    f"{state_name}: {source_name} -> {target_name}"
                )

    # -----------------------------------------------------------------
    # BUILD BOUNDARY LOOKUP
    # -----------------------------------------------------------------

    boundary = adm2.copy()

    boundary = boundary[
        boundary["state_norm"].notna()
    ].copy()

    boundary["boundary_key"] = (
        boundary["state_norm"] + "|" + boundary["district_norm"]
    )

    crop["boundary_key"] = (
        crop["state_norm"] + "|" + crop["district_norm"]
    )

    boundary_key_counts = boundary["boundary_key"].value_counts()

    ambiguous_keys = set(
        boundary_key_counts[
            boundary_key_counts > 1
        ].index
    )

    # Exclude ambiguous keys rather than arbitrarily selecting
    # one polygon for a crop district.
    boundary_unique = boundary[
        ~boundary["boundary_key"].isin(ambiguous_keys)
    ].copy()

    boundary_lookup = boundary_unique[
        [
            "boundary_key",
            "shapeID",
            "district_boundary_name",
            "state_boundary_name",
            "geometry"
        ]
    ].copy()

    # -----------------------------------------------------------------
    # MATCH CROP DISTRICTS TO POLYGONS
    # -----------------------------------------------------------------

    print("Matching crop districts to boundary polygons...")

    crop_districts = (
        crop[
            [
                "state_name",
                "district_name",
                "state_norm",
                "district_norm",
                "boundary_key"
            ]
        ]
        .drop_duplicates()
        .copy()
    )

    crop_districts["boundary_key_ambiguous"] = (
        crop_districts["boundary_key"].isin(ambiguous_keys)
    )

    matched_districts = crop_districts[
        ~crop_districts["boundary_key_ambiguous"]
    ].merge(
        boundary_lookup,
        on="boundary_key",
        how="inner",
        validate="one_to_one"
    )

    matched_keys = set(matched_districts["boundary_key"])

    unmatched_districts = crop_districts[
        ~crop_districts["boundary_key"].isin(matched_keys)
    ].copy()

    def unmatched_reason(row):

        if row["boundary_key_ambiguous"]:
            return (
                "Multiple boundary polygons share this normalized "
                "state-district key."
            )

        return (
            "No exact normalized state-district match was found "
            "in the ADM2 boundary dataset."
        )

    def unmatched_resolution(row):

        if row["boundary_key_ambiguous"]:
            return (
                "Review the boundary polygons and create an explicit "
                "one-to-one crosswalk before matching."
            )

        return (
            "Review district name variants and administrative boundary "
            "changes; resolve through a documented district crosswalk."
        )

    unmatched_districts["reason"] = unmatched_districts.apply(
        unmatched_reason,
        axis=1
    )

    unmatched_districts["recommended_resolution"] = (
        unmatched_districts.apply(
            unmatched_resolution,
            axis=1
        )
    )

    unmatched_export = unmatched_districts[
        [
            "state_name",
            "district_name",
            "reason",
            "recommended_resolution"
        ]
    ].sort_values(
        ["state_name", "district_name"]
    )

    unmatched_export.to_csv(
        UNMATCHED_PATH,
        index=False
    )

    total_crop_districts = len(crop_districts)
    matched_count = len(matched_districts)
    unmatched_count = len(unmatched_districts)

    match_rate = (
        matched_count / total_crop_districts * 100
        if total_crop_districts else 0
    )

    # -----------------------------------------------------------------
    # CALCULATE DISTRICT LAND AREA
    # -----------------------------------------------------------------

    print("Calculating district land area...")

    matched_gdf = gpd.GeoDataFrame(
        matched_districts,
        geometry="geometry",
        crs="EPSG:4326"
    )

    matched_projected = matched_gdf.to_crs(AREA_CRS)

    matched_gdf["district_area_ha"] = (
        matched_projected.geometry.area / 10_000
    )

    # -----------------------------------------------------------------
    # CROP AREA PLAUSIBILITY CHECK
    # -----------------------------------------------------------------

    # Compare district land area against the largest single reported
    # crop-area observation for that district. We do not sum across
    # years or seasons because that would double-count land use.
    max_crop_area = (
        crop.groupby("boundary_key", as_index=False)
        .agg(
            max_single_reported_crop_area_ha=(
                "area_hectares", "max"
            )
        )
    )

    matched_gdf = matched_gdf.merge(
        max_crop_area,
        on="boundary_key",
        how="left",
        validate="one_to_one"
    )

    matched_gdf["max_crop_area_share_of_district"] = (
        matched_gdf["max_single_reported_crop_area_ha"]
        / matched_gdf["district_area_ha"]
    )

    matched_gdf["crop_area_exceeds_district_area"] = (
        matched_gdf["max_crop_area_share_of_district"] > 1
    )

    # -----------------------------------------------------------------
    # CALCULATE WEIGHTED AVERAGE RICE YIELD, 2010-2014
    # -----------------------------------------------------------------

    print("Calculating district rice yield for 2010-2014...")

    rice = crop[
        (crop["crop"].fillna("").str.strip().str.upper() == "RICE")
        & crop["crop_year"].between(
            RICE_START_YEAR,
            RICE_END_YEAR
        )
        & crop["production_tonnes"].notna()
        & crop["area_hectares"].notna()
        & (crop["area_hectares"] > 0)
    ].copy()

    rice_yield = (
        rice.groupby("boundary_key", as_index=False)
        .agg(
            rice_area_ha=("area_hectares", "sum"),
            rice_production_tonnes=("production_tonnes", "sum"),
            rice_observation_count=("production_tonnes", "count")
        )
    )

    rice_yield["average_rice_yield_tonnes_per_ha"] = (
        rice_yield["rice_production_tonnes"]
        / rice_yield["rice_area_ha"]
    )

    matched_gdf = matched_gdf.merge(
        rice_yield[
            [
                "boundary_key",
                "rice_area_ha",
                "rice_production_tonnes",
                "rice_observation_count",
                "average_rice_yield_tonnes_per_ha"
            ]
        ],
        on="boundary_key",
        how="left",
        validate="one_to_one"
    )

    # -----------------------------------------------------------------
    # EXPORT GEOPACKAGE
    # -----------------------------------------------------------------

    print("Exporting district GeoPackage...")

    export_columns = [
        "state_boundary_name",
        "district_boundary_name",
        "district_area_ha",
        "max_single_reported_crop_area_ha",
        "max_crop_area_share_of_district",
        "crop_area_exceeds_district_area",
        "rice_area_ha",
        "rice_production_tonnes",
        "rice_observation_count",
        "average_rice_yield_tonnes_per_ha",
        "geometry"
    ]

    export_gdf = matched_gdf[export_columns].copy()

    if GPKG_PATH.exists():
        GPKG_PATH.unlink()

    export_gdf.to_file(
        GPKG_PATH,
        layer="district_rice_yield_2010_2014",
        driver="GPKG"
    )

    # -----------------------------------------------------------------
    # CREATE STATIC MAP
    # -----------------------------------------------------------------

    print("Creating rice yield map...")

    map_gdf = export_gdf[
        export_gdf[
            "average_rice_yield_tonnes_per_ha"
        ].notna()
    ].copy()

    fig, ax = plt.subplots(figsize=(12, 12))

    export_gdf.boundary.plot(
        ax=ax,
        linewidth=0.25,
        color="grey"
    )

    if not map_gdf.empty:

        map_gdf.plot(
            column="average_rice_yield_tonnes_per_ha",
            ax=ax,
            legend=True,
            cmap="YlGn",
            missing_kwds={
                "color": "lightgrey",
                "label": "No rice yield data"
            },
            legend_kwds={
                "label": "Weighted average rice yield (tonnes/hectare)",
                "shrink": 0.65
            }
        )

    ax.set_title(
        "District-Level Average Rice Yield in India (2010–2014)",
        fontsize=14
    )

    ax.set_axis_off()

    plt.tight_layout()

    plt.savefig(
        MAP_PATH,
        dpi=300,
        bbox_inches="tight"
    )

    plt.close(fig)

    # -----------------------------------------------------------------
    # SUMMARY STATISTICS AND REPORT
    # -----------------------------------------------------------------

    area_exceedances = int(
        matched_gdf[
            "crop_area_exceeds_district_area"
        ].fillna(False).sum()
    )

    rice_districts = int(
        matched_gdf[
            "average_rice_yield_tonnes_per_ha"
        ].notna().sum()
    )

    median_rice_yield = matched_gdf[
        "average_rice_yield_tonnes_per_ha"
    ].median()

    unmatched_state_summary = (
        unmatched_export.groupby("state_name")
        .size()
        .reset_index(name="unmatched_district_count")
        .sort_values(
            "unmatched_district_count",
            ascending=False
        )
    )

    report = f"""# Geospatial Integration Report

## 1. Overview

This step links district-level crop production records to ADM2 district
polygons and ADM1 state boundaries.

- Crop records read from DuckDB: **{len(crop):,}**
- ADM1 state polygons loaded: **{len(adm1):,}**
- ADM2 district polygons loaded: **{len(adm2):,}**
- ADM2 polygons assigned to a state: **{assigned_boundary_count:,}**
- ADM2 polygons without a state assignment: **{unassigned_boundary_count:,}**

## 2. District Matching

Matching uses normalized state and district names. Normalization removes
diacritics, standardizes case, and removes punctuation. A small set of
documented district aliases is applied only when the target name exists
in the boundary dataset.

- Unique crop state-district pairs: **{total_crop_districts:,}**
- Matched crop districts: **{matched_count:,}**
- Unmatched crop districts: **{unmatched_count:,}**
- District match rate: **{match_rate:.2f}%**
- Ambiguous boundary keys excluded: **{len(ambiguous_keys):,}**

Unmatched districts are exported to
`outputs/unmatched_districts.csv`, with a reason and recommended
resolution for each record.

### Unmatched districts by state

{markdown_table(unmatched_state_summary)}

### Applied district aliases

{chr(10).join("- " + item for item in applied_aliases) if applied_aliases else "_No aliases were required._"}

## 3. District Land Area

District polygon area was calculated after projecting geometries to
**{AREA_CRS}**, an equal-area projection. Polygon area in square metres
was converted to hectares by dividing by 10,000.

Crop-area plausibility was screened by comparing each district's
largest single reported crop-area observation with its polygon land
area. The comparison does not sum across years or seasons, avoiding
double-counting repeated land use.

- Matched districts where the maximum single crop-area observation
  exceeds polygon area: **{area_exceedances:,}**

An exceedance is a screening flag, not proof of an error. Differences
may reflect source reporting problems, boundary vintage differences,
or other inconsistencies requiring investigation.

## 4. Rice Yield, 2010–2014

Rice yield was aggregated by district for crop years 2010–2014.
The reported average is an area-weighted yield:

**Total rice production (tonnes) / total rice area (hectares)**

Only observations with non-null production and positive, non-null
area are included. Missing production is not imputed.

- Matched districts with rice yield observations: **{rice_districts:,}**
- Median district weighted rice yield: **{median_rice_yield:.3f} tonnes/hectare**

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
"""

    REPORT_PATH.write_text(
        report,
        encoding="utf-8"
    )

    # -----------------------------------------------------------------
    # PRINT EXECUTION SUMMARY
    # -----------------------------------------------------------------

    print("\nGEOSPATIAL PIPELINE COMPLETED")
    print("----------------------------------------")
    print(f"Crop records: {len(crop):,}")
    print(f"Unique crop districts: {total_crop_districts:,}")
    print(f"Matched districts: {matched_count:,}")
    print(f"Unmatched districts: {unmatched_count:,}")
    print(f"District match rate: {match_rate:.2f}%")
    print(
        "ADM2 polygons without state: "
        f"{unassigned_boundary_count:,}"
    )
    print(f"District area exceedance flags: {area_exceedances:,}")
    print(f"Districts with rice yield: {rice_districts:,}")

    print("\nOUTPUT FILES")
    print(f"GeoPackage: {GPKG_PATH}")
    print(f"Map: {MAP_PATH}")
    print(f"Unmatched districts: {UNMATCHED_PATH}")
    print(f"Report: {REPORT_PATH}")


if __name__ == "__main__":
    main()
