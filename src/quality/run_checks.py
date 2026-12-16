
from pathlib import Path
from datetime import datetime, timezone

import duckdb


# --------------------------------------------------
# PROJECT PATHS
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[2]

DATABASE_PATH = (
    PROJECT_ROOT / "data" / "processed" / "pula.duckdb"
)

REPORT_PATH = (
    PROJECT_ROOT / "reports" / "dq_report.md"
)


# --------------------------------------------------
# HELPER FUNCTION
# --------------------------------------------------

def fetch_scalar(connection, query):
    """Execute a query and safely return its first value."""

    result = connection.execute(query).fetchone()

    if result is None:
        raise RuntimeError("Database query returned no results.")

    return result[0]


# --------------------------------------------------
# DATA QUALITY RULES
# --------------------------------------------------

CHECKS = [

    {
        "name": "DQ01 - Required identifiers",
        "description": (
            "Checks for missing state, district, year, "
            "season, or crop identifiers."
        ),
        "severity": "BLOCK",
        "sql": """
            SELECT state_name, district_name, crop_year, season, crop
            FROM fact_crop_yield
            WHERE state_name IS NULL
               OR district_name IS NULL
               OR crop_year IS NULL
               OR season IS NULL
               OR crop IS NULL
        """,
    },

    {
        "name": "DQ02 - Duplicate business keys",
        "description": (
            "Checks uniqueness of state, district, year, "
            "season, and crop combinations."
        ),
        "severity": "BLOCK",
        "sql": """
            SELECT
                state_name,
                district_name,
                crop_year,
                season,
                crop,
                COUNT(*) AS duplicate_count
            FROM fact_crop_yield
            GROUP BY
                state_name,
                district_name,
                crop_year,
                season,
                crop
            HAVING COUNT(*) > 1
        """,
    },

    {
        "name": "DQ03 - Invalid crop years",
        "description": (
            "Checks that crop years fall within the source "
            "period of 1997 to 2015."
        ),
        "severity": "BLOCK",
        "sql": """
            SELECT
                state_name,
                district_name,
                crop_year,
                season,
                crop
            FROM fact_crop_yield
            WHERE crop_year < 1997
               OR crop_year > 2015
        """,
    },

    {
        "name": "DQ04 - Invalid crop area",
        "description": (
            "Checks for missing, zero, or negative crop area."
        ),
        "severity": "BLOCK",
        "sql": """
            SELECT
                state_name,
                district_name,
                crop_year,
                season,
                crop,
                area_hectares
            FROM fact_crop_yield
            WHERE area_hectares IS NULL
               OR area_hectares <= 0
        """,
    },

    {
        "name": "DQ05 - Negative production",
        "description": (
            "Checks for physically invalid negative "
            "production values."
        ),
        "severity": "BLOCK",
        "sql": """
            SELECT
                state_name,
                district_name,
                crop_year,
                season,
                crop,
                production_tonnes
            FROM fact_crop_yield
            WHERE production_tonnes < 0
        """,
    },

    {
        "name": "DQ06 - Missing production",
        "description": (
            "Identifies records with unavailable production values."
        ),
        "severity": "WARN",
        "sql": """
            SELECT
                state_name,
                district_name,
                crop_year,
                season,
                crop,
                area_hectares,
                production_tonnes
            FROM fact_crop_yield
            WHERE production_tonnes IS NULL
        """,
    },

    {
        "name": "DQ07 - Zero production",
        "description": (
            "Identifies records reporting zero production."
        ),
        "severity": "WARN",
        "sql": """
            SELECT
                state_name,
                district_name,
                crop_year,
                season,
                crop,
                area_hectares,
                production_tonnes
            FROM fact_crop_yield
            WHERE production_tonnes = 0
        """,
    },

    {
        "name": "DQ08 - Extreme crop yields",
        "description": (
            "Flags yields above 1,000 tonnes per hectare "
            "for further investigation."
        ),
        "severity": "WARN",
        "sql": """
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
            WHERE yield_tonnes_per_hectare > 1000
        """,
    },

    {
        "name": "DQ09 - Yield calculation consistency",
        "description": (
            "Checks whether stored yields agree with "
            "production divided by area."
        ),
        "severity": "BLOCK",
        "sql": """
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
            WHERE (
                production_tonnes IS NOT NULL
                AND area_hectares IS NOT NULL
                AND area_hectares > 0
                AND (
                    yield_tonnes_per_hectare IS NULL
                    OR ABS(
                        yield_tonnes_per_hectare
                        - production_tonnes / area_hectares
                    ) > GREATEST(
                        0.000000001,
                        ABS(
                            production_tonnes / area_hectares
                        ) * 0.000000001
                    )
                )
            )
            OR (
                (
                    production_tonnes IS NULL
                    OR area_hectares IS NULL
                    OR area_hectares <= 0
                )
                AND yield_tonnes_per_hectare IS NOT NULL
            )
        """,
    },
]


# --------------------------------------------------
# RUN DATA QUALITY CHECKS
# --------------------------------------------------

def run_checks():

    if not DATABASE_PATH.exists():
        raise FileNotFoundError(
            f"Database not found: {DATABASE_PATH}. "
            "Run the ingestion script first."
        )

    REPORT_PATH.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    connection = duckdb.connect(
        str(DATABASE_PATH),
        read_only=True
    )

    results = []

    try:

        total_records = fetch_scalar(
            connection,
            "SELECT COUNT(*) FROM fact_crop_yield"
        )

        for check in CHECKS:

            count_query = f"""
                SELECT COUNT(*)
                FROM ({check['sql']}) AS failed_records
            """

            failure_count = fetch_scalar(
                connection,
                count_query
            )

            sample_cursor = connection.execute(
                f"{check['sql']} LIMIT 5"
            )

            sample_rows = sample_cursor.fetchall()

            description = sample_cursor.description

            sample_columns = (
                [column[0] for column in description]
                if description is not None
                else []
            )

            results.append({
                "name": check["name"],
                "description": check["description"],
                "severity": check["severity"],
                "failure_count": failure_count,
                "sample_columns": sample_columns,
                "sample_rows": sample_rows,
            })

    finally:
        connection.close()

    # --------------------------------------------------
    # SUMMARIZE RESULTS
    # --------------------------------------------------

    blocking_failures = sum(
        result["failure_count"]
        for result in results
        if result["severity"] == "BLOCK"
    )

    warning_failures = sum(
        result["failure_count"]
        for result in results
        if result["severity"] == "WARN"
    )

    passed_rules = sum(
        1
        for result in results
        if result["failure_count"] == 0
    )

    # --------------------------------------------------
    # BUILD QUALITY REPORT
    # --------------------------------------------------

    lines = [

        "# Data Quality Report",

        "",

        f"Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}",

        "",

        "## 1. Overall results",

        "",

        f"- Records evaluated: {total_records:,}",

        f"- Quality rules executed: {len(results)}",

        f"- Rules with zero failures: {passed_rules}",

        f"- Blocking failures: {blocking_failures:,}",

        f"- Warning failures: {warning_failures:,}",

        f"- Overall status: {'BLOCKED' if blocking_failures else 'PASSED'}",

        "",

        "BLOCK failures indicate critical structural or calculation "
        "problems that should prevent a trusted analytical load.",

        "",

        "WARN failures are retained and reported for investigation.",

        "",

        "## 2. Rule results",

        "",

        "| Rule | Severity | Failure count | Result |",

        "|---|---|---:|---|",

    ]

    for result in results:

        status = (
            "PASS"
            if result["failure_count"] == 0
            else "FAIL"
        )

        lines.append(
            f"| {result['name']} "
            f"| {result['severity']} "
            f"| {result['failure_count']:,} "
            f"| {status} |"
        )

    # --------------------------------------------------
    # ADD RULE DETAILS AND SAMPLE RECORDS
    # --------------------------------------------------

    for result in results:

        lines.extend([

            "",

            f"### {result['name']}",

            "",

            f"**Severity:** {result['severity']}",

            "",

            result["description"],

            "",

            f"**Failure count:** {result['failure_count']:,}",

            "",

            "**Sample failed records (maximum 5):**",

            "",

        ])

        if result["sample_rows"]:

            lines.append(
                "| " + " | ".join(result["sample_columns"]) + " |"
            )

            lines.append(
                "|"
                + "|".join(
                    ["---"] * len(result["sample_columns"])
                )
                + "|"
            )

            for row in result["sample_rows"]:

                values = [
                    str(value).replace("|", "\\|")
                    if value is not None
                    else "NULL"
                    for value in row
                ]

                lines.append(
                    "| " + " | ".join(values) + " |"
                )

        else:

            lines.append("No failed records.")

    # --------------------------------------------------
    # INSURANCE YIELD ANALYSIS
    # --------------------------------------------------

    lines.extend([

        "",

        "## 3. Three issues most likely to distort insurance yield analysis",

        "",

        "### 1. Missing production values",

        "",

        "The exploratory analysis identified 3,730 records with "
        "missing production. These records cannot produce valid "
        "yield values. Excluding them without monitoring their "
        "distribution could bias historical yield estimates, "
        "particularly in states and districts with high missingness.",

        "",

        "**Treatment:** Retain the original records, represent "
        "missing production as NULL, flag them, and exclude them "
        "from yield calculations until validated.",

        "",

        "### 2. Extreme reported crop yields",

        "",

        "The exploratory analysis identified 969 records with "
        "yields above 1,000 tonnes per hectare. Such values can "
        "distort averages, historical loss estimates, and insurance "
        "pricing if accepted without validation.",

        "",

        "**Treatment:** Retain and flag the records, investigate "
        "their underlying area and production values, and exclude "
        "unverified extreme yields from trusted analytical summaries.",

        "",

        "### 3. Zero production values",

        "",

        "The exploratory analysis identified 3,523 records reporting "
        "zero production. These may represent genuine crop failure, "
        "reporting gaps, or other data issues. Treating all of them "
        "as ordinary observations without investigation could distort "
        "yield distributions and risk estimates.",

        "",

        "**Treatment:** Retain and flag zero-production records. "
        "Do not automatically replace them with missing values. "
        "Investigate their context and perform sensitivity analysis.",

        "",

        "## 4. Quality handling principles",

        "",

        "- Preserve source records rather than silently deleting them.",

        "- Block records that violate critical structural or calculation rules.",

        "- Retain warning-level records with explicit quality flags.",

        "- Do not impute missing production without supporting evidence.",

        "- Investigate extreme values before using them in insurance models.",

        "",

    ])

    REPORT_PATH.write_text(
        "\n".join(lines),
        encoding="utf-8"
    )

    # --------------------------------------------------
    # PRINT RESULTS
    # --------------------------------------------------

    print("\nDATA QUALITY CHECKS COMPLETED")

    print(f"Database: {DATABASE_PATH}")

    print(f"Report: {REPORT_PATH}")

    print(f"Records evaluated: {total_records:,}")

    print(f"Rules executed: {len(results)}")

    print(f"Rules with zero failures: {passed_rules}")

    print(f"Blocking failures: {blocking_failures:,}")

    print(f"Warning failures: {warning_failures:,}")

    print("\nINDIVIDUAL CHECK RESULTS")

    for result in results:

        print(
            f"{result['name']}: "
            f"{result['failure_count']:,} failures "
            f"({result['severity']})"
        )

    if blocking_failures > 0:

        raise RuntimeError(
            "Data quality checks identified blocking failures. "
            "Review reports/dq_report.md before proceeding."
        )


# --------------------------------------------------
# SCRIPT ENTRY POINT
# --------------------------------------------------

if __name__ == "__main__":
    run_checks()
