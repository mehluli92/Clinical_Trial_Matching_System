import json
import os
from typing import Any

import requests
from fastapi import HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.services.embedding import EMBEDDING_MODEL_NAME, embed_text

DEFAULT_TOP_N = int(os.getenv("MATCH_TOP_N", "5"))
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "mock").lower()
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://host.docker.internal:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "mistral")


def fetch_trial(trial_id: str, db_session: Session) -> dict[str, Any]:
    row = db_session.execute(
        text(
            """
            SELECT
                nct_id,
                title,
                condition,
                min_age_years,
                max_age_years,
                gender_restriction,
                healthy_volunteers_accepted,
                raw_eligibility_criteria
            FROM clinical_trials
            WHERE nct_id = :trial_id
            """
        ),
        {"trial_id": trial_id},
    ).mappings().one_or_none()

    if row is None:
        raise HTTPException(status_code=404, detail=f"Trial {trial_id} not found")

    return dict(row)


def deterministic_filter_count(trial: dict[str, Any], db_session: Session) -> int:
    return int(
        db_session.execute(
            text(
            """
            SELECT COUNT(*)
            FROM (
                SELECT
                    gender,
                    CASE
                        WHEN anchor_age ~ '^[0-9]+$' THEN anchor_age::integer
                        ELSE NULL
                    END AS anchor_age_years
                FROM mimiciv_hosp.patients
            ) p
            WHERE (:min_age_years IS NULL OR p.anchor_age_years >= :min_age_years)
                AND (:max_age_years IS NULL OR p.anchor_age_years <= :max_age_years)
                AND (
                    :gender_restriction = 'ALL'
                    OR (:gender_restriction = 'MALE' AND p.gender = 'M')
                        OR (:gender_restriction = 'FEMALE' AND p.gender = 'F')
                    )
                """
            ),
            {
                "min_age_years": trial["min_age_years"],
                "max_age_years": trial["max_age_years"],
                "gender_restriction": trial["gender_restriction"] or "ALL",
            },
        ).scalar_one()
    )


def fetch_semantic_candidates(
    trial: dict[str, Any],
    trial_embedding: list[float],
    db_session: Session,
    top_n: int,
) -> list[dict[str, Any]]:
    rows = db_session.execute(
        text(
            """
            SELECT
                p.subject_id_int AS subject_id,
                p.gender,
                p.anchor_age_years AS anchor_age,
                pe.clinical_summary,
                pe.embedding <=> CAST(:trial_embedding AS vector) AS cosine_distance
            FROM (
                SELECT
                    CASE
                        WHEN subject_id ~ '^[0-9]+$' THEN subject_id::integer
                        ELSE NULL
                    END AS subject_id_int,
                    gender,
                    CASE
                        WHEN anchor_age ~ '^[0-9]+$' THEN anchor_age::integer
                        ELSE NULL
                    END AS anchor_age_years
                FROM mimiciv_hosp.patients
            ) p
            JOIN patient_embeddings pe
                ON pe.subject_id = p.subject_id_int
            WHERE p.subject_id_int IS NOT NULL
                AND (:min_age_years IS NULL OR p.anchor_age_years >= :min_age_years)
                AND (:max_age_years IS NULL OR p.anchor_age_years <= :max_age_years)
                AND (
                    :gender_restriction = 'ALL'
                    OR (:gender_restriction = 'MALE' AND p.gender = 'M')
                    OR (:gender_restriction = 'FEMALE' AND p.gender = 'F')
                )
            ORDER BY pe.embedding <=> CAST(:trial_embedding AS vector)
            LIMIT :top_n
            """
        ),
        {
            "trial_embedding": str(trial_embedding),
            "min_age_years": trial["min_age_years"],
            "max_age_years": trial["max_age_years"],
            "gender_restriction": trial["gender_restriction"] or "ALL",
            "top_n": top_n,
        },
    ).mappings()
    return [dict(row) for row in rows]


def patient_embedding_count(db_session: Session) -> int:
    return int(
        db_session.execute(text("SELECT COUNT(*) FROM patient_embeddings")).scalar_one()
    )


def build_llm_prompt(trial: dict[str, Any], candidate: dict[str, Any]) -> str:
    criteria = trial.get("raw_eligibility_criteria") or "No eligibility criteria found."
    return f"""
You are a clinical trial screening assistant. Compare the patient summary against
the trial eligibility criteria. Return only valid JSON with this exact shape:
{{
  "eligibility_score": 0,
  "met_criteria": ["string"],
  "unmet_criteria": ["string"],
  "reasoning": "string"
}}

Trial NCT ID: {trial["nct_id"]}
Trial title: {trial.get("title") or "Untitled"}
Trial condition: {trial.get("condition") or "Unknown"}

Eligibility criteria:
{criteria}

Patient summary:
{candidate["clinical_summary"]}
""".strip()


def parse_llm_json(text_value: str) -> dict[str, Any]:
    try:
        parsed = json.loads(text_value)
    except json.JSONDecodeError:
        start = text_value.find("{")
        end = text_value.rfind("}")
        if start == -1 or end == -1 or end <= start:
            return fallback_explanation(0.0, "LLM returned non-JSON output.")
        parsed = json.loads(text_value[start : end + 1])

    return {
        "eligibility_score": max(
            0,
            min(100, int(parsed.get("eligibility_score", 0))),
        ),
        "met_criteria": list(parsed.get("met_criteria", [])),
        "unmet_criteria": list(parsed.get("unmet_criteria", [])),
        "reasoning": str(parsed.get("reasoning", "")),
    }


def fallback_explanation(
    vector_similarity_score: float,
    reason: str = "Mock LLM provider is active.",
) -> dict[str, Any]:
    score = max(0, min(100, int(round(vector_similarity_score * 100))))
    return {
        "eligibility_score": score,
        "met_criteria": ["Passed deterministic age and sex constraints."],
        "unmet_criteria": [],
        "reasoning": (
            f"{reason} Score is derived from normalized vector similarity and "
            "does not replace clinician review."
        ),
    }


def call_ollama(prompt: str) -> dict[str, Any]:
    response = requests.post(
        f"{OLLAMA_URL}/api/generate",
        json={
            "model": OLLAMA_MODEL,
            "prompt": prompt,
            "stream": False,
            "format": "json",
        },
        timeout=120,
    )
    response.raise_for_status()
    payload = response.json()
    return parse_llm_json(payload.get("response", ""))


def explain_candidate(
    trial: dict[str, Any],
    candidate: dict[str, Any],
    vector_similarity_score: float,
) -> dict[str, Any]:
    if LLM_PROVIDER == "ollama":
        try:
            return call_ollama(build_llm_prompt(trial, candidate))
        except requests.RequestException as exc:
            return fallback_explanation(
                vector_similarity_score,
                f"Ollama provider failed: {exc}",
            )

    return fallback_explanation(vector_similarity_score)


def evaluate_trial_eligibility(
    trial_id: str,
    db_session: Session,
    top_n: int = DEFAULT_TOP_N,
) -> dict[str, Any]:
    trial = fetch_trial(trial_id, db_session)
    semantic_text = "\n\n".join(
        value
        for value in [
            trial.get("title"),
            trial.get("condition"),
            trial.get("raw_eligibility_criteria"),
        ]
        if value
    )
    if not semantic_text:
        raise HTTPException(
            status_code=422,
            detail=f"Trial {trial_id} has no text available for semantic matching",
        )

    deterministic_count = deterministic_filter_count(trial, db_session)
    if patient_embedding_count(db_session) == 0:
        raise HTTPException(
            status_code=422,
            detail=(
                "No patient embeddings found. Run `docker compose exec backend "
                "python embed_patients.py` before matching trials."
            ),
        )

    trial_embedding = embed_text(semantic_text)
    candidates = fetch_semantic_candidates(
        trial=trial,
        trial_embedding=trial_embedding,
        db_session=db_session,
        top_n=top_n,
    )

    ranked_candidates: list[dict[str, Any]] = []
    for rank, candidate in enumerate(candidates, start=1):
        cosine_distance = float(candidate["cosine_distance"])
        vector_similarity_score = 1.0 - cosine_distance
        llm_breakdown = explain_candidate(
            trial=trial,
            candidate=candidate,
            vector_similarity_score=vector_similarity_score,
        )
        ranked_candidates.append(
            {
                "rank": rank,
                "subject_id": candidate["subject_id"],
                "deterministic_eligibility_status": "passed",
                "vector_similarity_score": round(vector_similarity_score, 6),
                "cosine_distance": round(cosine_distance, 6),
                "clinical_summary": candidate["clinical_summary"],
                "llm_breakdown": llm_breakdown,
            }
        )

    return {
        "trial": {
            "nct_id": trial["nct_id"],
            "title": trial.get("title"),
            "condition": trial.get("condition"),
            "min_age_years": trial.get("min_age_years"),
            "max_age_years": trial.get("max_age_years"),
            "gender_restriction": trial.get("gender_restriction") or "ALL",
            "healthy_volunteers_accepted": trial.get("healthy_volunteers_accepted"),
            "raw_eligibility_criteria": trial.get("raw_eligibility_criteria"),
        },
        "deterministic_candidate_count": deterministic_count,
        "returned_candidate_count": len(ranked_candidates),
        "embedding_model": EMBEDDING_MODEL_NAME,
        "llm_provider": LLM_PROVIDER,
        "candidates": ranked_candidates,
    }
