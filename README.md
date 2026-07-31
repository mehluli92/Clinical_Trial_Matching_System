# AI Clinical Trial Matching Agent

Dockerized starter stack for matching patient records from MIMIC-IV-style datasets to ClinicalTrials.gov trials.

## Services

- `frontend`: Next.js and TypeScript UI at `http://localhost:3000`
- `backend`: FastAPI service at `http://localhost:8000`
- `db`: PostgreSQL 16 with `pgvector`
- `minio`: local S3-compatible object storage at `http://localhost:9001`

## Start

```bash
docker compose up --build
```

## Useful URLs

- Frontend: `http://localhost:3000`
- Backend health: `http://localhost:8000/health`
- Backend database check: `http://localhost:8000/db/health`
- MinIO console: `http://localhost:9001`

Default MinIO credentials:

- Username: `minioadmin`
- Password: `minioadmin123`

## Backend Layout

The FastAPI app initializes the `vector` extension on startup and exposes health endpoints. This gives the project a clean base for adding ingestion, embeddings, patient normalization, trial eligibility parsing, and matching APIs.

## Import MIMIC-IV Demo Data

The Compose stack mounts `./mimic_data` into the database and backend containers at `/mimic_data`.

After changing backend dependencies, rebuild and restart the backend:

```bash
docker compose build backend
docker compose up -d backend
```

Run the importer:

```bash
docker compose exec backend python import_mimic.py
```

Verify the loaded demo patients:

```bash
docker exec clinical_trial_db psql -U postgres -d clinical_trials_db -c "SELECT COUNT(*) FROM mimiciv_hosp.patients;"
```

## Import ClinicalTrials.gov Studies

Fetch active diabetes studies from the ClinicalTrials.gov v2 API and upsert them into `public.clinical_trials`:

```bash
docker compose build backend
docker compose up -d backend
docker compose exec backend python import_trials.py
```

Use a different disease family or page size:

```bash
docker compose exec -e TRIAL_CONDITION="type 2 diabetes" -e TRIAL_PAGE_SIZE=25 backend python import_trials.py
```

Inspect imported trials:

```bash
docker exec clinical_trial_db psql -U postgres -d clinical_trials_db -c "SELECT nct_id, LEFT(title, 70) AS title, min_age_years, max_age_years, gender_restriction, healthy_volunteers_accepted FROM clinical_trials ORDER BY nct_id LIMIT 10;"
```

## Embed MIMIC-IV Patients

Build patient summaries from MIMIC-IV diagnoses, labs, and prescriptions, then store 1024-dimensional vectors in `public.patient_embeddings`.

```bash
docker compose build backend
docker compose up -d backend
docker compose exec backend python embed_patients.py
```

Switch to MedEmbed:

```bash
docker compose exec -e EMBEDDING_MODEL_NAME="abhinand/MedEmbed-large-v0.1" backend python embed_patients.py
```

Verify embeddings were loaded:

```bash
docker exec clinical_trial_db psql -U postgres -d clinical_trials_db -c "SELECT COUNT(*) FROM patient_embeddings;"
```

Run a cosine similarity search from a trial-style sentence:

```bash
docker compose exec backend python -c "from sentence_transformers import SentenceTransformer; from sqlalchemy import create_engine, text; import os; model=SentenceTransformer(os.getenv('EMBEDDING_MODEL_NAME','zeroentropy/zembed-1-embedding'), trust_remote_code=True); query=model.encode('adult patient with diabetes and elevated hemoglobin A1c treated with metformin', normalize_embeddings=True).tolist()[:1024]; engine=create_engine(os.getenv('DATABASE_URL')); rows=engine.connect().execute(text('SELECT subject_id, clinical_summary, embedding <=> CAST(:query AS vector) AS cosine_distance FROM patient_embeddings ORDER BY embedding <=> CAST(:query AS vector) LIMIT 5'), {'query': str(query)}).fetchall(); [print(row.subject_id, round(row.cosine_distance, 4), row.clinical_summary[:180]) for row in rows]"
```

## Run Hybrid Trial Matching

The matching endpoint uses deterministic SQL filtering, pgvector semantic reranking, and an LLM explanation layer. The default explanation provider is `mock`; set `LLM_PROVIDER=ollama` to call a local Ollama Mistral-compatible model.

Prepare the backend and patient vectors:

```bash
docker compose build backend
docker compose up -d backend
docker compose exec backend python embed_patients.py
```

Call the matching endpoint:

```bash
curl "http://localhost:8000/api/trials/NCT05081037/match?top_n=5"
```

Use Ollama for local Mistral-style explanations:

```bash
docker compose exec -e LLM_PROVIDER=ollama -e OLLAMA_MODEL=mistral backend python -c "from app.db import SessionLocal; from app.services.matching_agent import evaluate_trial_eligibility; db=SessionLocal(); print(evaluate_trial_eligibility('NCT05081037', db)); db.close()"
```
