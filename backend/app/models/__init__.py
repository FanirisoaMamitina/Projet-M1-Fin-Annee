from datetime import datetime, timezone
from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.db.session import Base

def utcnow(): return datetime.now(timezone.utc)

class Candidate(Base):
    __tablename__ = "candidates"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200), index=True)
    email: Mapped[str | None] = mapped_column(String(320), nullable=True)
    location: Mapped[str | None] = mapped_column(String(200), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    cvs: Mapped[list["CV"]] = relationship(back_populates="candidate", cascade="all, delete-orphan")

class CV(Base):
    __tablename__ = "cvs"
    id: Mapped[int] = mapped_column(primary_key=True)
    candidate_id: Mapped[int] = mapped_column(ForeignKey("candidates.id", ondelete="CASCADE"), index=True)
    filename: Mapped[str] = mapped_column(String(255))
    stored_name: Mapped[str] = mapped_column(String(255), unique=True)
    content_type: Mapped[str] = mapped_column(String(100))
    uploaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    extracted_text: Mapped[str] = mapped_column(Text, default="")
    target_title: Mapped[str | None] = mapped_column(String(200), nullable=True)
    # "extracted" : nom retrouvé dans le CV (ou confirmé par une personne) ; "needs_confirmation" : nom incertain.
    name_status: Mapped[str] = mapped_column(String(24), default="extracted", server_default="extracted")
    skills: Mapped[list["CVSkill"]] = relationship(back_populates="cv", cascade="all, delete-orphan")
    auto_skills: Mapped[list["CVSkillAuto"]] = relationship(cascade="all, delete-orphan")
    education: Mapped[list["CVEducation"]] = relationship(back_populates="cv", cascade="all, delete-orphan")
    experience: Mapped[list["CVExperience"]] = relationship(back_populates="cv", cascade="all, delete-orphan")
    auto_education: Mapped[list["CVEducationAuto"]] = relationship(cascade="all, delete-orphan")
    auto_experience: Mapped[list["CVExperienceAuto"]] = relationship(cascade="all, delete-orphan")
    candidate: Mapped[Candidate] = relationship(back_populates="cvs")

class CVSkill(Base):
    __tablename__ = "cv_skills"
    id: Mapped[int] = mapped_column(primary_key=True)
    cv_id: Mapped[int] = mapped_column(ForeignKey("cvs.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(150))
    evidence: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="confirmed", server_default="confirmed")
    cv: Mapped[CV] = relationship(back_populates="skills")

class CVSkillAuto(Base):
    """Compétences extraites à l'import, conservées indépendamment des corrections humaines."""
    __tablename__ = "cv_skills_auto"
    id: Mapped[int] = mapped_column(primary_key=True)
    cv_id: Mapped[int] = mapped_column(ForeignKey("cvs.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(150))
    evidence: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="confirmed", server_default="confirmed")

class CVEducation(Base):
    __tablename__ = "cv_education"
    id: Mapped[int] = mapped_column(primary_key=True)
    cv_id: Mapped[int] = mapped_column(ForeignKey("cvs.id", ondelete="CASCADE"), index=True)
    text: Mapped[str] = mapped_column(Text)
    cv: Mapped[CV] = relationship(back_populates="education")

class CVExperience(Base):
    __tablename__ = "cv_experience"
    id: Mapped[int] = mapped_column(primary_key=True)
    cv_id: Mapped[int] = mapped_column(ForeignKey("cvs.id", ondelete="CASCADE"), index=True)
    text: Mapped[str] = mapped_column(Text)
    cv: Mapped[CV] = relationship(back_populates="experience")

class CVEducationAuto(Base):
    """Formations extraites à l'import, indépendantes des corrections humaines."""
    __tablename__ = "cv_education_auto"
    id: Mapped[int] = mapped_column(primary_key=True)
    cv_id: Mapped[int] = mapped_column(ForeignKey("cvs.id", ondelete="CASCADE"), index=True)
    text: Mapped[str] = mapped_column(Text)

class CVExperienceAuto(Base):
    """Expériences extraites à l'import, indépendantes des corrections humaines."""
    __tablename__ = "cv_experience_auto"
    id: Mapped[int] = mapped_column(primary_key=True)
    cv_id: Mapped[int] = mapped_column(ForeignKey("cvs.id", ondelete="CASCADE"), index=True)
    text: Mapped[str] = mapped_column(Text)

class ExtractionCorrection(Base):
    __tablename__ = "extraction_corrections"
    id: Mapped[int] = mapped_column(primary_key=True)
    cv_id: Mapped[int] = mapped_column(ForeignKey("cvs.id", ondelete="CASCADE"), index=True)
    field: Mapped[str] = mapped_column(String(20))
    action: Mapped[str] = mapped_column(String(10))
    item_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    value: Mapped[str | None] = mapped_column(Text, nullable=True)
    evidence: Mapped[str | None] = mapped_column(Text, nullable=True)
    note: Mapped[str] = mapped_column(Text)
    corrected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

class Offer(Base):
    __tablename__ = "offers"
    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200), index=True)
    description: Mapped[str] = mapped_column(Text, default="")
    location: Mapped[str | None] = mapped_column(String(200), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    requirements: Mapped[list["Requirement"]] = relationship(back_populates="offer", cascade="all, delete-orphan")

class Requirement(Base):
    __tablename__ = "requirements"
    id: Mapped[int] = mapped_column(primary_key=True)
    offer_id: Mapped[int] = mapped_column(ForeignKey("offers.id", ondelete="CASCADE"), index=True)
    skill: Mapped[str] = mapped_column(String(150))
    required: Mapped[bool] = mapped_column(Boolean, default=True)
    expected_level: Mapped[str | None] = mapped_column(String(80), nullable=True)
    offer: Mapped[Offer] = relationship(back_populates="requirements")

class SkillAlias(Base):
    __tablename__ = "skill_aliases"
    id: Mapped[int] = mapped_column(primary_key=True)
    skill: Mapped[str] = mapped_column(String(150), index=True)
    alias: Mapped[str] = mapped_column(String(150), unique=True, index=True)

class AnalysisBatch(Base):
    __tablename__ = "analysis_batches"
    id: Mapped[int] = mapped_column(primary_key=True)
    offer_id: Mapped[int] = mapped_column(ForeignKey("offers.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    items: Mapped[list["AnalysisItem"]] = relationship(back_populates="batch", cascade="all, delete-orphan")

class AnalysisItem(Base):
    __tablename__ = "analysis_items"
    id: Mapped[int] = mapped_column(primary_key=True)
    batch_id: Mapped[int] = mapped_column(ForeignKey("analysis_batches.id", ondelete="CASCADE"), index=True)
    cv_id: Mapped[int] = mapped_column(ForeignKey("cvs.id"), index=True)
    status: Mapped[str] = mapped_column(String(20), default="pending")
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    batch: Mapped[AnalysisBatch] = relationship(back_populates="items")
    cv: Mapped[CV] = relationship()
    results: Mapped[list["MatchResult"]] = relationship(back_populates="item", cascade="all, delete-orphan")

class MatchResult(Base):
    __tablename__ = "match_results"
    __table_args__ = (UniqueConstraint("item_id", "requirement_id", name="uq_result_item_requirement"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    item_id: Mapped[int] = mapped_column(ForeignKey("analysis_items.id", ondelete="CASCADE"), index=True)
    requirement_id: Mapped[int] = mapped_column(ForeignKey("requirements.id"), index=True)
    status: Mapped[str] = mapped_column(String(20))
    method: Mapped[str] = mapped_column(String(20))
    initial_method: Mapped[str] = mapped_column(String(20), default="keyword", server_default="keyword")
    evidence: Mapped[str | None] = mapped_column(Text, nullable=True)
    explanation: Mapped[str] = mapped_column(Text)
    similarity: Mapped[float | None] = mapped_column(Float, nullable=True)
    initial_status: Mapped[str] = mapped_column(String(20))
    review_status: Mapped[str] = mapped_column(String(20), default="unreviewed")
    reviewed_by_human: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    item: Mapped[AnalysisItem] = relationship(back_populates="results")
    requirement: Mapped[Requirement] = relationship()
    corrections: Mapped[list["ReviewCorrection"]] = relationship(back_populates="result", cascade="all, delete-orphan")

class ReviewCorrection(Base):
    __tablename__ = "review_corrections"
    id: Mapped[int] = mapped_column(primary_key=True)
    result_id: Mapped[int] = mapped_column(ForeignKey("match_results.id", ondelete="CASCADE"), index=True)
    action: Mapped[str] = mapped_column(String(10))
    evidence_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    truth_match: Mapped[bool] = mapped_column(Boolean)
    corrected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    result: Mapped[MatchResult] = relationship(back_populates="corrections")
