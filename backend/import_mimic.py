import os
from pathlib import Path

import pandas as pd
from sqlalchemy import create_engine, text


DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://postgres:local_secure_password@db:5432/clinical_trials_db",
)
MIMIC_DATA_ROOT = Path(os.getenv("MIMIC_DATA_ROOT", "/mimic_data"))
CHUNKSIZE = int(os.getenv("MIMIC_IMPORT_CHUNKSIZE", "10000"))

SOURCE_SCHEMAS = {
    "hosp": "mimiciv_hosp",
    "icu": "mimiciv_icu",
}


def table_name_for(path: Path) -> str:
    if path.name.endswith(".csv.gz"):
        return path.name.removesuffix(".csv.gz")
    return path.stem


def discover_csv_files(source_dir: Path) -> list[Path]:
    candidates = sorted(
        [
            *source_dir.glob("*.csv"),
            *source_dir.glob("*.csv.gz"),
        ]
    )
    selected: dict[str, Path] = {}

    for candidate in candidates:
        table_name = table_name_for(candidate)
        existing = selected.get(table_name)

        if existing is None or existing.suffixes == [".csv", ".gz"]:
            selected[table_name] = candidate

    return [selected[name] for name in sorted(selected)]


def ensure_database_objects(engine) -> None:
    with engine.begin() as connection:
        connection.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        for schema_name in SOURCE_SCHEMAS.values():
            connection.execute(text(f"CREATE SCHEMA IF NOT EXISTS {schema_name}"))


def import_file(engine, csv_path: Path, schema_name: str) -> None:
    table_name = table_name_for(csv_path)
    print(f"Importing {csv_path} into {schema_name}.{table_name}")

    for chunk_index, chunk in enumerate(
        pd.read_csv(csv_path, chunksize=CHUNKSIZE, dtype=str)
    ):
        if_exists = "replace" if chunk_index == 0 else "append"
        chunk.to_sql(
            table_name,
            engine,
            schema=schema_name,
            if_exists=if_exists,
            index=False,
        )
        print(f"  loaded chunk {chunk_index + 1} ({len(chunk)} rows)")


def import_mimic() -> None:
    if not MIMIC_DATA_ROOT.exists():
        raise FileNotFoundError(f"MIMIC data root not found: {MIMIC_DATA_ROOT}")

    engine = create_engine(DATABASE_URL, pool_pre_ping=True)
    ensure_database_objects(engine)

    for folder_name, schema_name in SOURCE_SCHEMAS.items():
        source_dir = MIMIC_DATA_ROOT / folder_name
        if not source_dir.exists():
            print(f"Skipping missing folder: {source_dir}")
            continue

        csv_files = discover_csv_files(source_dir)
        if not csv_files:
            print(f"No CSV files found in {source_dir}")
            continue

        for csv_path in csv_files:
            import_file(engine, csv_path, schema_name)

    print("MIMIC-IV import complete.")


if __name__ == "__main__":
    import_mimic()
