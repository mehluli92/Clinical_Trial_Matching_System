import os
import re
from typing import Any

import requests
from sqlalchemy import create_engine
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models import Base, ClinicalTrial


DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://postgres:local_secure_password@db:5432/clinical_trials_db",
)
CLINICALTRIALS_API_URL = "https://clinicaltrials.gov/api/v2/studies"
DEFAULT_ACTIVE_STATUSES = (
    "RECRUITING",
    "NOT_YET_RECRUITING",
    "ACTIVE_NOT_RECRUITING",
    "ENROLLING_BY_INVITATION",
)


def parse_age_to_years(value: str | None) -> int | None:
    if not value:
        return None

    normalized = value.strip()
    match = re.match(r"^(?P<number>\d+(?:\.\d+)?)\s+(?P<unit>[A-Za-z]+)$", normalized)
    if not match:
        return None

    amount = float(match.group("number"))
    unit = match.group("unit").lower()

    if unit.startswith("year"):
        return int(amount)
    if unit.startswith("month"):
        return int(amount // 12)
    if unit.startswith("week"):
        return int(amount // 52)
    if unit.startswith("day"):
        return int(amount // 365)
    if unit.startswith("hour") or unit.startswith("minute"):
        return 0

    return None


def normalize_gender(value: str | None) -> str:
    if not value:
        return "ALL"

    normalized = value.strip().upper()
    if normalized in {"MALE", "FEMALE", "ALL"}:
        return normalized
    if normalized in {"M", "MEN"}:
        return "MALE"
    if normalized in {"F", "WOMEN"}:
        return "FEMALE"

    return "ALL"


def normalize_healthy_volunteers(value: Any) -> bool | None:
    if isinstance(value, bool):
        return value
    if value is None:
        return None

    normalized = str(value).strip().lower()
    if normalized in {"true", "yes", "accepts healthy volunteers"}:
        return True
    if normalized in {"false", "no"}:
        return False

    return None


def extract_trial(study: dict[str, Any]) -> dict[str, Any] | None:
    protocol = study.get("protocolSection") or {}
    identification = protocol.get("identificationModule") or {}
    eligibility = protocol.get("eligibilityModule") or {}
    conditions_module = protocol.get("conditionsModule") or {}

    nct_id = identification.get("nctId")
    if not nct_id:
        return None

    conditions = conditions_module.get("conditions") or []
    condition = "; ".join(conditions) if conditions else None

    return {
        "nct_id": nct_id,
        "title": identification.get("officialTitle")
        or identification.get("briefTitle"),
        "condition": condition,
        "min_age_years": parse_age_to_years(eligibility.get("minimumAge")),
        "max_age_years": parse_age_to_years(eligibility.get("maximumAge")),
        "gender_restriction": normalize_gender(eligibility.get("sex")),
        "healthy_volunteers_accepted": normalize_healthy_volunteers(
            eligibility.get("healthyVolunteers")
        ),
        "raw_eligibility_criteria": eligibility.get("eligibilityCriteria"),
    }


def fetch_studies(condition: str, page_size: int) -> list[dict[str, Any]]:
    response = requests.get(
        CLINICALTRIALS_API_URL,
        params={
            "query.cond": condition,
            "filter.overallStatus": ",".join(DEFAULT_ACTIVE_STATUSES),
            "pageSize": page_size,
        },
        timeout=30,
    )
    response.raise_for_status()
    payload = response.json()
    return payload.get("studies", [])


def upsert_trials(session: Session, trials: list[dict[str, Any]]) -> int:
    if not trials:
        return 0

    statement = insert(ClinicalTrial).values(trials)
    update_columns = {
        column.name: getattr(statement.excluded, column.name)
        for column in ClinicalTrial.__table__.columns
        if column.name != "nct_id"
    }
    statement = statement.on_conflict_do_update(
        index_elements=[ClinicalTrial.nct_id],
        set_=update_columns,
    )
    session.execute(statement)
    session.commit()
    return len(trials)


def import_trials() -> None:
    condition = os.getenv("TRIAL_CONDITION", "diabetes")
    page_size = int(os.getenv("TRIAL_PAGE_SIZE", "10"))

    engine = create_engine(DATABASE_URL, pool_pre_ping=True)
    Base.metadata.create_all(bind=engine)

    studies = fetch_studies(condition=condition, page_size=page_size)
    trials = [trial for study in studies if (trial := extract_trial(study))]

    with Session(engine) as session:
        imported_count = upsert_trials(session, trials)

    print(f"Fetched {len(studies)} studies for condition={condition!r}.")
    print(f"Upserted {imported_count} rows into public.clinical_trials.")


if __name__ == "__main__":
    import_trials()
