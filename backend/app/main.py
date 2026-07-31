from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Query
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.db import get_db, initialize_database
from app.services.matching_agent import evaluate_trial_eligibility


@asynccontextmanager
async def lifespan(app: FastAPI):
    initialize_database()
    yield


app = FastAPI(
    title="Clinical Trial Matching Agent API",
    description="API for matching MIMIC-IV-style patient records to ClinicalTrials.gov studies.",
    version="0.1.0",
    lifespan=lifespan,
)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "trial-agent-backend"}


@app.get("/db/health")
def database_health(db: Session = Depends(get_db)) -> dict[str, str]:
    version = db.execute(text("SELECT version()")).scalar_one()
    vector_extension = db.execute(
        text("SELECT extversion FROM pg_extension WHERE extname = 'vector'")
    ).scalar_one_or_none()

    return {
        "status": "ok",
        "postgres": version,
        "pgvector": vector_extension or "not-installed",
    }


@app.get("/matching/status")
def matching_status() -> dict[str, str]:
    return {
        "status": "ready",
        "next_step": "Add MIMIC-IV patient ingestion and ClinicalTrials.gov trial indexing.",
    }


@app.get("/api/trials")
def list_trials(
    limit: int = Query(default=25, ge=1, le=100),
    db: Session = Depends(get_db),
) -> list[dict]:
    rows = db.execute(
        text(
            """
            SELECT
                nct_id,
                title,
                condition,
                min_age_years,
                max_age_years,
                gender_restriction,
                healthy_volunteers_accepted
            FROM clinical_trials
            ORDER BY nct_id
            LIMIT :limit
            """
        ),
        {"limit": limit},
    ).mappings()
    return [dict(row) for row in rows]


@app.get("/api/patients/{subject_id}")
def get_patient_detail(
    subject_id: int,
    diagnosis_limit: int = Query(default=100, ge=1, le=500),
    lab_limit: int = Query(default=75, ge=1, le=500),
    prescription_limit: int = Query(default=75, ge=1, le=500),
    db: Session = Depends(get_db),
) -> dict:
    subject_id_text = str(subject_id)
    patient = db.execute(
        text(
            """
            SELECT
                subject_id,
                gender,
                anchor_age,
                anchor_year,
                anchor_year_group,
                dod
            FROM mimiciv_hosp.patients
            WHERE subject_id = :subject_id
            """
        ),
        {"subject_id": subject_id_text},
    ).mappings().one_or_none()

    if patient is None:
        raise HTTPException(status_code=404, detail=f"Patient {subject_id} not found")

    embedding = db.execute(
        text(
            """
            SELECT clinical_summary
            FROM patient_embeddings
            WHERE subject_id = :subject_id
            """
        ),
        {"subject_id": subject_id},
    ).mappings().one_or_none()

    diagnoses = db.execute(
        text(
            """
            SELECT
                dx.hadm_id,
                dx.seq_num,
                dx.icd_code,
                dx.icd_version,
                d.long_title
            FROM mimiciv_hosp.diagnoses_icd dx
            LEFT JOIN mimiciv_hosp.d_icd_diagnoses d
                ON d.icd_code = dx.icd_code
                AND d.icd_version = dx.icd_version
            WHERE dx.subject_id = :subject_id
            ORDER BY
                CASE WHEN dx.seq_num ~ '^[0-9]+$' THEN dx.seq_num::integer ELSE 9999 END,
                d.long_title NULLS LAST,
                dx.icd_code
            LIMIT :limit
            """
        ),
        {"subject_id": subject_id_text, "limit": diagnosis_limit},
    ).mappings()

    labs = db.execute(
        text(
            """
            SELECT
                labs.hadm_id,
                labs.charttime,
                labs.itemid,
                items.label,
                items.fluid,
                items.category,
                labs.value,
                labs.valuenum,
                labs.valueuom,
                labs.ref_range_lower,
                labs.ref_range_upper,
                labs.flag,
                labs.priority,
                labs.comments
            FROM mimiciv_hosp.labevents labs
            LEFT JOIN mimiciv_hosp.d_labitems items
                ON items.itemid = labs.itemid
            WHERE labs.subject_id = :subject_id
            ORDER BY labs.charttime DESC NULLS LAST
            LIMIT :limit
            """
        ),
        {"subject_id": subject_id_text, "limit": lab_limit},
    ).mappings()

    prescriptions = db.execute(
        text(
            """
            SELECT
                hadm_id,
                starttime,
                stoptime,
                drug_type,
                drug,
                formulary_drug_cd,
                prod_strength,
                dose_val_rx,
                dose_unit_rx,
                form_val_disp,
                form_unit_disp,
                route
            FROM mimiciv_hosp.prescriptions
            WHERE subject_id = :subject_id
            ORDER BY starttime DESC NULLS LAST, drug
            LIMIT :limit
            """
        ),
        {"subject_id": subject_id_text, "limit": prescription_limit},
    ).mappings()

    diagnosis_rows = [dict(row) for row in diagnoses]
    lab_rows = [dict(row) for row in labs]
    prescription_rows = [dict(row) for row in prescriptions]
    searchable_text = " ".join(
        str(value or "")
        for row in [*diagnosis_rows, *lab_rows, *prescription_rows]
        for value in row.values()
    ).lower()

    return {
        "patient": dict(patient),
        "clinical_summary": dict(embedding)["clinical_summary"] if embedding else None,
        "diagnoses": diagnosis_rows,
        "labs": lab_rows,
        "prescriptions": prescription_rows,
        "source_counts": {
            "diagnoses": len(diagnosis_rows),
            "labs": len(lab_rows),
            "prescriptions": len(prescription_rows),
        },
        "source_signals": {
            "mentions_diabetes": "diabetes" in searchable_text
            or "diabetic" in searchable_text,
            "mentions_insulin": "insulin" in searchable_text,
            "mentions_glucose": "glucose" in searchable_text,
            "has_abnormal_labs": any(row.get("flag") for row in lab_rows),
        },
    }


@app.get("/api/trials/{trial_id}/match")
def match_trial_get(
    trial_id: str,
    top_n: int = Query(default=5, ge=1, le=25),
    db: Session = Depends(get_db),
) -> dict:
    return evaluate_trial_eligibility(trial_id=trial_id, db_session=db, top_n=top_n)


@app.post("/api/trials/{trial_id}/match")
def match_trial_post(
    trial_id: str,
    top_n: int = Query(default=5, ge=1, le=25),
    db: Session = Depends(get_db),
) -> dict:
    return evaluate_trial_eligibility(trial_id=trial_id, db_session=db, top_n=top_n)
