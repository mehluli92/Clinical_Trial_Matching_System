from pgvector.sqlalchemy import Vector
from sqlalchemy import Boolean, Integer, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class ClinicalTrial(Base):
    __tablename__ = "clinical_trials"

    nct_id: Mapped[str] = mapped_column(String, primary_key=True)
    title: Mapped[str | None] = mapped_column(Text, nullable=True)
    condition: Mapped[str | None] = mapped_column(String, nullable=True)
    min_age_years: Mapped[int | None] = mapped_column(Integer, nullable=True)
    max_age_years: Mapped[int | None] = mapped_column(Integer, nullable=True)
    gender_restriction: Mapped[str | None] = mapped_column(String, nullable=True)
    healthy_volunteers_accepted: Mapped[bool | None] = mapped_column(
        Boolean, nullable=True
    )
    raw_eligibility_criteria: Mapped[str | None] = mapped_column(Text, nullable=True)


class PatientEmbedding(Base):
    __tablename__ = "patient_embeddings"

    subject_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    clinical_summary: Mapped[str] = mapped_column(Text, nullable=False)
    embedding: Mapped[list[float]] = mapped_column(Vector(1024), nullable=False)
