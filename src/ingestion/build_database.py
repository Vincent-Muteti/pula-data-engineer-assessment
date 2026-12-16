
from pathlib import Path

import duckdb


# --------------------------------------------------
# 1. PROJECT PATHS
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[2]

RAW_CSV = PROJECT_ROOT / "data" / "raw" / "crop_production.csv"

DATABASE_PATH = (
    PROJECT_ROOT / "data" / "processed" / "pula.duckdb"
)


# --------------------------------------------------
# 2. HELPER FUNCTION
# --------------------------------------------------

def fetch_scalar(connection, query):
    """Execute a query and safely return its first value."""

    result = connection.execute(query).fetchone()

    if result is None:
        raise RuntimeError("Query returned no rows.")

    return result[0]


# --------------------------------------------------
# 3. DATABASE BUILD FUNCTION
# --------------------------------------------------

def build_database():

    if not RAW_CSV.exists():
        raise FileNotFoundError(
            f"Raw dataset not found: {RAW_CSV}"
        )

    DATABASE_PATH.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    connection = duckdb.connect(str(DATABASE_PATH))

    try:

        connection.execute("BEGIN TRANSACTION")

        # ------------------------------------------
        # RAW LAYER
        # Preserve source values as text.
        # ------------------------------------------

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

        # ------------------------------------------
        # CLEAN LAYER
        # Standardize text and convert data types.
        # ------------------------------------------

        connection.execute(
            """
            CREATE OR REPLACE TABLE clean_crop_production AS

            SELECT
                UPPER(TRIM(State_Name)) AS state_name,

                UPPER(TRIM(District_Name)) AS district_name,

                TRY_CAST(
                    TRIM(Crop_Year) AS INTEGER
                ) AS crop_year,

                UPPER(TRIM(Season)) AS season,

                UPPER(TRIM(Crop)) AS crop,

                TRY_CAST(
                    TRIM(Area) AS DOUBLE
                ) AS area_hectares,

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

        connection.execute("DROP TABLE IF EXISTS dim_state")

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
                ROW_NUMBER() OVER (ORDER BY state_name) AS state_id,
                state_name
            FROM (
                SELECT DISTINCT state_name
                FROM clean_crop_production
            )
            """
        )


        # ------------------------------------------
        # LOOKUP TABLE: DISTRICTS
        # ------------------------------------------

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

        # ------------------------------------------
        # LOOKUP TABLE: CROPS
        # ------------------------------------------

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

        # ------------------------------------------
        # LOOKUP TABLE: SEASONS
        # ------------------------------------------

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

        # ------------------------------------------
        # FACT TABLE
        # Enforce the composite primary key.
        # ------------------------------------------

        connection.execute(
            "DROP TABLE IF EXISTS fact_crop_yield"
        )

        connection.execute(
            """
            CREATE TABLE fact_crop_yield (

                state_name VARCHAR NOT NULL,
                district_name VARCHAR NOT NULL,
                crop_year INTEGER NOT NULL,
                season VARCHAR NOT NULL,
                crop VARCHAR NOT NULL,

                state_id BIGINT NOT NULL,
                district_id BIGINT NOT NULL,
                crop_id BIGINT NOT NULL,
                season_id BIGINT NOT NULL,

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

        # ------------------------------------------
        # LOAD FACT TABLE
        # ------------------------------------------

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

                    THEN
                        c.production_tonnes / c.area_hectares

                    ELSE NULL
                END AS yield_tonnes_per_hectare,

                c.production_tonnes IS NULL
                    AS production_missing,

                COALESCE(
                    c.production_tonnes = 0,
                    FALSE
                ) AS zero_production

            FROM clean_crop_production c

            JOIN dim_state s
                ON c.state_name = s.state_name

            JOIN dim_district d
                ON c.state_name = d.state_name
                AND c.district_name = d.district_name

            JOIN dim_crop cr
                ON c.crop = cr.crop

            JOIN dim_season se
                ON c.season = se.season
            """
        )

        # ------------------------------------------
        # BUILD VERIFICATION
        # ------------------------------------------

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
            )
            """
        )

        # ------------------------------------------
        # COMMIT TRANSACTION
        # ------------------------------------------

        connection.execute("COMMIT")

        # ------------------------------------------
        # DISPLAY RESULTS
        # ------------------------------------------

        print("\nDATABASE BUILD COMPLETED")

        print(f"Database: {DATABASE_PATH}")

        print(f"Raw records: {raw_count:,}")

        print(f"Fact records: {fact_count:,}")

        print(
            f"Duplicate business keys: {duplicate_count:,}"
        )

        print("\nLOOKUP TABLE COUNTS")

        lookup_tables = [
            "dim_state",
            "dim_district",
            "dim_crop",
            "dim_season"
        ]

        for table in lookup_tables:

            count = fetch_scalar(
                connection,
                f"SELECT COUNT(*) FROM {table}"
            )

            print(f"{table}: {count:,}")

        # ------------------------------------------
        # YIELD AND PRODUCTION SUMMARY
        # ------------------------------------------

        print("\nYIELD AND PRODUCTION SUMMARY")

        summary = connection.execute(
            """
            SELECT

                COUNT(*) AS total_records,

                COUNT(yield_tonnes_per_hectare)
                    AS records_with_yield,

                COUNT(*) FILTER (
                    WHERE production_missing
                ) AS missing_production,

                COUNT(*) FILTER (
                    WHERE zero_production
                ) AS zero_production_records

            FROM fact_crop_yield
            """
        ).fetchone()

        if summary is None:
            raise RuntimeError(
                "Could not retrieve database summary."
            )

        print(f"Total records: {summary[0]:,}")

        print(f"Records with yield: {summary[1]:,}")

        print(f"Missing production: {summary[2]:,}")

        print(f"Zero production: {summary[3]:,}")

    except Exception:

        connection.execute("ROLLBACK")

        raise

    finally:

        connection.close()


# --------------------------------------------------
# 4. RUN PIPELINE
# --------------------------------------------------

if __name__ == "__main__":
    build_database()
