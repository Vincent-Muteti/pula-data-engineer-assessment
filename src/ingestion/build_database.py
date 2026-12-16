
from pathlib import Path
import subprocess
import sys

import duckdb


# --------------------------------------------------
# PROJECT PATHS
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[2]

RAW_CSV = PROJECT_ROOT / "data" / "raw" / "crop_production.csv"

DATABASE_PATH = (
    PROJECT_ROOT / "data" / "processed" / "pula.duckdb"
)

QUALITY_SCRIPT = (
    PROJECT_ROOT / "src" / "quality" / "run_checks.py"
)


# --------------------------------------------------
# HELPER FUNCTION
# --------------------------------------------------

def fetch_scalar(connection, query):
    """Safely retrieve the first value returned by a query."""

    result = connection.execute(query).fetchone()

    if result is None:
        raise RuntimeError("Database query returned no results.")

    return result[0]


# --------------------------------------------------
# BUILD DATABASE
# --------------------------------------------------

def build_database():

    if not RAW_CSV.exists():
        raise FileNotFoundError(
            f"Raw crop production file not found: {RAW_CSV}"
        )

    DATABASE_PATH.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    connection = duckdb.connect(str(DATABASE_PATH))

    try:

        connection.execute("BEGIN TRANSACTION")

        # --------------------------------------------------
        # RAW DATA LAYER
        # --------------------------------------------------

        connection.execute(
            """
            CREATE OR REPLACE TABLE raw_crop_production AS
            SELECT *
            FROM read_csv(
                ?,
                header = true,
                all_varchar = true
            )
            """,
            [str(RAW_CSV)]
        )

        raw_count = fetch_scalar(
            connection,
            "SELECT COUNT(*) FROM raw_crop_production"
        )

        # --------------------------------------------------
        # CLEAN DATA LAYER
        # --------------------------------------------------

        connection.execute(
            """
            CREATE OR REPLACE TABLE clean_crop_production AS

            SELECT
                UPPER(TRIM(State_Name)) AS state_name,
                UPPER(TRIM(District_Name)) AS district_name,
                TRY_CAST(Crop_Year AS INTEGER) AS crop_year,
                UPPER(TRIM(Season)) AS season,
                UPPER(TRIM(Crop)) AS crop,
                TRY_CAST(Area AS DOUBLE) AS area_hectares,
                TRY_CAST(
                    NULLIF(TRIM(Production), '')
                    AS DOUBLE
                ) AS production_tonnes

            FROM raw_crop_production
            """
        )

        # --------------------------------------------------
        # LOOKUP TABLE: STATES
        # --------------------------------------------------

        connection.execute(
            "DROP TABLE IF EXISTS dim_state"
        )

        connection.execute(
            """
            CREATE TABLE dim_state (
                state_id BIGINT PRIMARY KEY,
                state_name VARCHAR NOT NULL UNIQUE
            )
            """
        )

        connection.execute(
            """
            INSERT INTO dim_state

            SELECT
                ROW_NUMBER() OVER (
                    ORDER BY state_name
                ) AS state_id,
                state_name

            FROM (
                SELECT DISTINCT state_name
                FROM clean_crop_production
            )
            """
        )

        # --------------------------------------------------
        # LOOKUP TABLE: DISTRICTS
        # --------------------------------------------------

        connection.execute(
            """
            CREATE OR REPLACE TABLE dim_district AS

            SELECT
                ROW_NUMBER() OVER (
                    ORDER BY state_name, district_name
                ) AS district_id,
                state_name,
                district_name

            FROM (
                SELECT DISTINCT
                    state_name,
                    district_name
                FROM clean_crop_production
            )
            """
        )

        # --------------------------------------------------
        # LOOKUP TABLE: CROPS
        # --------------------------------------------------

        connection.execute(
            """
            CREATE OR REPLACE TABLE dim_crop AS

            SELECT
                ROW_NUMBER() OVER (
                    ORDER BY crop
                ) AS crop_id,
                crop

            FROM (
                SELECT DISTINCT crop
                FROM clean_crop_production
            )
            """
        )

        # --------------------------------------------------
        # LOOKUP TABLE: SEASONS
        # --------------------------------------------------

        connection.execute(
            """
            CREATE OR REPLACE TABLE dim_season AS

            SELECT
                ROW_NUMBER() OVER (
                    ORDER BY season
                ) AS season_id,
                season

            FROM (
                SELECT DISTINCT season
                FROM clean_crop_production
            )
            """
        )

        # --------------------------------------------------
        # FACT TABLE
        # --------------------------------------------------

        connection.execute(
            "DROP TABLE IF EXISTS fact_crop_yield"
        )

        connection.execute(
            """
            CREATE TABLE fact_crop_yield (

                state_name VARCHAR,
                district_name VARCHAR,
                crop_year INTEGER,
                season VARCHAR,
                crop VARCHAR,

                state_id BIGINT,
                district_id BIGINT,
                crop_id BIGINT,
                season_id BIGINT,

                area_hectares DOUBLE,
                production_tonnes DOUBLE,
                yield_tonnes_per_hectare DOUBLE,

                production_missing BOOLEAN,
                zero_production BOOLEAN,

                PRIMARY KEY (
                    state_name,
                    district_name,
                    crop_year,
                    season,
                    crop
                )
            )
            """
        )

        connection.execute(
            """
            INSERT INTO fact_crop_yield

            SELECT
                c.state_name,
                c.district_name,
                c.crop_year,
                c.season,
                c.crop,

                s.state_id,
                d.district_id,
                cr.crop_id,
                se.season_id,

                c.area_hectares,
                c.production_tonnes,

                CASE
                    WHEN c.production_tonnes IS NOT NULL
                         AND c.area_hectares > 0
                    THEN c.production_tonnes / c.area_hectares
                    ELSE NULL
                END AS yield_tonnes_per_hectare,

                c.production_tonnes IS NULL
                    AS production_missing,

                COALESCE(
                    c.production_tonnes = 0,
                    FALSE
                ) AS zero_production

            FROM clean_crop_production c

            INNER JOIN dim_state s
                ON c.state_name = s.state_name

            INNER JOIN dim_district d
                ON c.state_name = d.state_name
                AND c.district_name = d.district_name

            INNER JOIN dim_crop cr
                ON c.crop = cr.crop

            INNER JOIN dim_season se
                ON c.season = se.season
            """
        )

        # --------------------------------------------------
        # VALIDATION
        # --------------------------------------------------

        fact_count = fetch_scalar(
            connection,
            "SELECT COUNT(*) FROM fact_crop_yield"
        )

        duplicate_count = fetch_scalar(
            connection,
            """
            SELECT COUNT(*)
            FROM (
                SELECT
                    state_name,
                    district_name,
                    crop_year,
                    season,
                    crop
                FROM fact_crop_yield
                GROUP BY ALL
                HAVING COUNT(*) > 1
            ) duplicates
            """
        )

        state_count = fetch_scalar(
            connection,
            "SELECT COUNT(*) FROM dim_state"
        )

        district_count = fetch_scalar(
            connection,
            "SELECT COUNT(*) FROM dim_district"
        )

        crop_count = fetch_scalar(
            connection,
            "SELECT COUNT(*) FROM dim_crop"
        )

        season_count = fetch_scalar(
            connection,
            "SELECT COUNT(*) FROM dim_season"
        )

        yield_count = fetch_scalar(
            connection,
            """
            SELECT COUNT(*)
            FROM fact_crop_yield
            WHERE yield_tonnes_per_hectare IS NOT NULL
            """
        )

        missing_production_count = fetch_scalar(
            connection,
            """
            SELECT COUNT(*)
            FROM fact_crop_yield
            WHERE production_missing = TRUE
            """
        )

        zero_production_count = fetch_scalar(
            connection,
            """
            SELECT COUNT(*)
            FROM fact_crop_yield
            WHERE zero_production = TRUE
            """
        )

        if fact_count != raw_count:
            raise RuntimeError(
                f"Record count mismatch: raw={raw_count}, "
                f"fact={fact_count}"
            )

        if duplicate_count > 0:
            raise RuntimeError(
                f"Found {duplicate_count} duplicate business keys."
            )

        connection.execute("COMMIT")

        # --------------------------------------------------
        # BUILD SUMMARY
        # --------------------------------------------------

        print("\nDATABASE BUILD COMPLETED")

        print(f"Database: {DATABASE_PATH}")

        print(f"Raw records: {raw_count:,}")

        print(f"Fact records: {fact_count:,}")

        print(f"Duplicate business keys: {duplicate_count:,}")

        print("\nLOOKUP TABLE COUNTS")

        print(f"dim_state: {state_count:,}")

        print(f"dim_district: {district_count:,}")

        print(f"dim_crop: {crop_count:,}")

        print(f"dim_season: {season_count:,}")

        print("\nYIELD AND PRODUCTION SUMMARY")

        print(f"Total records: {fact_count:,}")

        print(f"Records with yield: {yield_count:,}")

        print(
            f"Missing production: "
            f"{missing_production_count:,}"
        )

        print(
            f"Zero production: "
            f"{zero_production_count:,}"
        )

    except Exception:

        connection.execute("ROLLBACK")

        raise

    finally:

        connection.close()


# --------------------------------------------------
# MAIN PIPELINE
# --------------------------------------------------

if __name__ == "__main__":

    # First, rebuild the database.
    build_database()

    # Then automatically execute Part B quality checks.
    print("\nSTARTING AUTOMATED DATA QUALITY CHECKS...")

    subprocess.run(
        [
            sys.executable,
            str(QUALITY_SCRIPT)
        ],
        check=True
    )

    print("\nCOMPLETE PIPELINE EXECUTION SUCCESSFUL")
