"""Run the complete Pula data engineering assessment pipeline."""

from pathlib import Path
import subprocess
import sys


PROJECT_ROOT = Path(__file__).resolve().parent

PIPELINE_STEPS = [
    (
        "Database ingestion, transformation, and data quality checks",
        PROJECT_ROOT / "src" / "ingestion" / "build_database.py",
    ),
    (
        "Geospatial integration and map generation",
        PROJECT_ROOT / "src" / "geospatial" / "build_geospatial.py",
    ),
]


def main():
    for step_name, script_path in PIPELINE_STEPS:
        print(f"\n{'=' * 70}")
        print(step_name)
        print(f"{'=' * 70}\n")

        if not script_path.exists():
            raise FileNotFoundError(
                f"Pipeline script not found: {script_path}"
            )

        subprocess.run(
            [sys.executable, str(script_path)],
            cwd=PROJECT_ROOT,
            check=True,
        )

    print(f"\n{'=' * 70}")
    print("COMPLETE PULA ASSESSMENT PIPELINE SUCCEEDED")
    print(f"{'=' * 70}")


if __name__ == "__main__":
    main()