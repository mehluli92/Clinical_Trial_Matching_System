import os
from typing import Any

from sqlalchemy import create_engine, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models import Base, PatientEmbedding
from app.services.embedding import (
    EMBEDDING_DIMENSIONS,
    EMBEDDING_MODEL_NAME,
    EMBEDDING_PROVIDER,
    embed_texts,
)


DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://postgres:local_secure_password@db:5432/clinical_trials_db",
)
PATIENT_LIMIT = int(os.getenv("PATIENT_LIMIT", "100"))
DIAGNOSIS_LIMIT = int(os.getenv("PATIENT_DIAGNOSIS_LIMIT", "12"))
LAB_LIMIT = int(os.getenv("PATIENT_LAB_LIMIT", "20"))
PRESCRIPTION_LIMIT = int(os.getenv("PATIENT_PRESCRIPTION_LIMIT", "15"))
BATCH_SIZE = int(os.getenv("PATIENT_EMBEDDING_BATCH_SIZE", "16"))


def ensure_database_objects(engine) -> None:
    with engine.begin() as connection:
        connection.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
    Base.metadata.create_all(bind=engine)


def fetch_patients(session: Session) -> list[dict[str, Any]]:
    rows = session.execute(
        text(
            """
            SELECT subject_id, gender, anchor_age
            FROM mimiciv_hosp.patients
            ORDER BY subject_id
            LIMIT :limit
            """
        ),
        {"limit": PATIENT_LIMIT},
    ).mappings()
    return [dict(row) for row in rows]


def fetch_diagnoses(session: Session, subject_id: int) -> list[str]:
    rows = session.execute(
        text(
            """
            SELECT DISTINCT
                COALESCE(d.long_title, dx.icd_code) AS diagnosis
            FROM mimiciv_hosp.diagnoses_icd dx
            LEFT JOIN mimiciv_hosp.d_icd_diagnoses d
                ON d.icd_code = dx.icd_code
                AND d.icd_version = dx.icd_version
            WHERE dx.subject_id = :subject_id
            ORDER BY diagnosis
            LIMIT :limit
            """
        ),
        {"subject_id": str(subject_id), "limit": DIAGNOSIS_LIMIT},
    ).scalars()
    return [value for value in rows if value]


def fetch_labs(session: Session, subject_id: int) -> list[str]:
    rows = session.execute(
        text(
            """
            SELECT
                COALESCE(items.label, labs.itemid) AS label,
                labs.valuenum,
                labs.value,
                labs.valueuom,
                labs.flag
            FROM mimiciv_hosp.labevents labs
            LEFT JOIN mimiciv_hosp.d_labitems items
                ON items.itemid = labs.itemid
            WHERE labs.subject_id = :subject_id
            ORDER BY labs.charttime DESC NULLS LAST
            LIMIT :limit
            """
        ),
        {"subject_id": str(subject_id), "limit": LAB_LIMIT},
    ).mappings()

    formatted_labs: list[str] = []
    for row in rows:
        value = row["valuenum"] or row["value"] or "not reported"
        unit = f" {row['valueuom']}" if row["valueuom"] else ""
        flag = f" ({row['flag']})" if row["flag"] else ""
        formatted_labs.append(f"{row['label']}: {value}{unit}{flag}")
    return formatted_labs


def fetch_prescriptions(session: Session, subject_id: int) -> list[str]:
    rows = session.execute(
        text(
            """
            SELECT DISTINCT
                COALESCE(
                    drug,
                    formulary_drug_cd,
                    gsn,
                    ndc
                ) AS medication
            FROM mimiciv_hosp.prescriptions
            WHERE subject_id = :subject_id
                AND COALESCE(drug, formulary_drug_cd, gsn, ndc) IS NOT NULL
            ORDER BY medication
            LIMIT :limit
            """
        ),
        {"subject_id": str(subject_id), "limit": PRESCRIPTION_LIMIT},
    ).scalars()
    return [value for value in rows if value]


def sentence_list(values: list[str], empty_message: str) -> str:
    if not values:
        return empty_message
    return "; ".join(values)


def build_patient_summary(
    patient: dict[str, Any],
    diagnoses: list[str],
    labs: list[str],
    prescriptions: list[str],
) -> str:
    subject_id = patient["subject_id"]
    gender = patient.get("gender") or "unknown sex"
    age = patient.get("anchor_age")
    age_phrase = f"aged {age}" if age is not None else "of unknown age"

    return (
        f"Patient ID {subject_id} is a {gender} patient {age_phrase}. "
        f"Diagnoses include: {sentence_list(diagnoses, 'no coded diagnoses found')}. "
        f"Recent lab events include: {sentence_list(labs, 'no recent lab events found')}. "
        f"Prescriptions include: {sentence_list(prescriptions, 'no prescriptions found')}."
    )


def upsert_embeddings(session: Session, rows: list[dict[str, Any]]) -> int:
    if not rows:
        return 0

    statement = insert(PatientEmbedding).values(rows)
    statement = statement.on_conflict_do_update(
        index_elements=[PatientEmbedding.subject_id],
        set_={
            "clinical_summary": statement.excluded.clinical_summary,
            "embedding": statement.excluded.embedding,
        },
    )
    session.execute(statement)
    session.commit()
    return len(rows)


def chunks(values: list[dict[str, Any]], size: int):
    for start in range(0, len(values), size):
        yield values[start : start + size]


def embed_patients() -> None:
    engine = create_engine(DATABASE_URL, pool_pre_ping=True)
    ensure_database_objects(engine)

    print(f"Embedding provider: {EMBEDDING_PROVIDER}")
    print(f"Embedding model: {EMBEDDING_MODEL_NAME}")
    print(f"Persisting embeddings as Vector({EMBEDDING_DIMENSIONS})")

    with Session(engine) as session:
        patients = fetch_patients(session)
        prepared_rows: list[dict[str, Any]] = []

        for patient in patients:
            subject_id = int(patient["subject_id"])
            clinical_summary = build_patient_summary(
                patient=patient,
                diagnoses=fetch_diagnoses(session, subject_id),
                labs=fetch_labs(session, subject_id),
                prescriptions=fetch_prescriptions(session, subject_id),
            )
            prepared_rows.append(
                {"subject_id": subject_id, "clinical_summary": clinical_summary}
            )

        imported_count = 0
        for batch in chunks(prepared_rows, BATCH_SIZE):
            embeddings = embed_texts([row["clinical_summary"] for row in batch])
            rows_to_upsert = [
                {
                    "subject_id": row["subject_id"],
                    "clinical_summary": row["clinical_summary"],
                    "embedding": embedding,
                }
                for row, embedding in zip(batch, embeddings, strict=True)
            ]
            imported_count += upsert_embeddings(session, rows_to_upsert)
            print(f"Upserted {imported_count}/{len(prepared_rows)} embeddings")

    print(f"Finished {imported_count} rows in public.patient_embeddings.")


if __name__ == "__main__":
    embed_patients()
