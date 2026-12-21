from datetime import datetime
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field

class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)
class CandidateIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    email: str | None = None
    location: str | None = None
class CandidatePatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    email: str | None = None
    location: str | None = None
class CVListItem(BaseModel):
    id: int
    candidate_id: int
    candidate_name: str
    filename: str
    uploaded_at: datetime
class CandidateOut(ORMModel):
    id: int
    name: str
    email: str | None
    location: str | None
    cv_count: int = 0
    cvs: list[CVListItem] = []
class CandidateDetail(CandidateOut):
    cvs: list[CVListItem] = Field(default_factory=list)
class StructuredItem(ORMModel):
    id: int
    name: str | None = None
    evidence: str | None = None
    text: str | None = None
    status: str | None = None
    degree: str | None = None
    institution: str | None = None
    year: str | None = None
    position: str | None = None
    organization: str | None = None
    period: str | None = None
    description: str | None = None
class CVListOut(BaseModel):
    """Forme attendue par l'interface : liste des CV et réponse d'import."""
    id: int
    candidate_name: str
    filename: str
    uploaded_at: datetime
    name_status: Literal["extracted", "needs_confirmation"]
    skills_count: int = 0
class CVRename(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    candidate_name: str = Field(min_length=2, max_length=200)
class CVOut(BaseModel):
    id: int
    candidate_id: int
    candidate_name: str
    name_status: Literal["extracted", "needs_confirmation"] = "extracted"
    filename: str
    content_type: str
    uploaded_at: datetime
    extracted_text: str
    target_title: str | None = None
    skills: list[StructuredItem]
    education: list[StructuredItem]
    experience: list[StructuredItem]
class RequirementIn(BaseModel):
    skill: str = Field(min_length=1, max_length=150)
    required: bool = True
    expected_level: str | None = None
class RequirementOut(ORMModel):
    id: int
    skill: str
    required: bool
    expected_level: str | None
class OfferIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str = ""
    location: str | None = None
    requirements: list[RequirementIn] = []
class OfferPatch(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    location: str | None = None
class OfferOut(ORMModel):
    id: int
    title: str
    description: str
    location: str | None
    requirements: list[RequirementOut] = []
class RequirementsPut(BaseModel):
    requirements: list[RequirementIn]
class BatchIn(BaseModel):
    offer_id: int
    cv_ids: list[int] = Field(min_length=1)
class BatchItemAccepted(BaseModel):
    id: int
    cv_id: int
    status: str
class BatchAccepted(BaseModel):
    batch_id: int
    offer_id: int
    items: list[BatchItemAccepted]
class AnalysisItemOut(BaseModel):
    id: int
    cv_id: int
    candidate_name: str | None = None
    filename: str | None = None
    status: str
    error: str | None
    result_count: int = 0
    results: list[dict] = []
class BatchOut(BaseModel):
    id: int
    offer_id: int
    created_at: datetime
    status: str
    items: list[AnalysisItemOut]
class MatchResultOut(BaseModel):
    result_id: int
    requirement_id: int
    skill: str
    required: bool
    status: str
    method: str
    evidence: str | None
    explanation: str
    similarity: float | None
    review_status: str
    initial_status: str
class ComparativeCV(BaseModel):
    cv_id: int
    candidate_id: int
    candidate_name: str
    filename: str
    item_id: int
    item_status: str
    results: list[MatchResultOut]
class ComparativeResponse(BaseModel):
    batch_id: int
    offer: dict
    requirements: list[RequirementOut]
    cvs: list[ComparativeCV]
class ReviewIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    action: Literal["CONFIRM", "REMOVE", "ADD", "SET_STATUS"]
    evidence_text: str | None = None
    note: str | None = Field(default=None, min_length=3, max_length=2000)
    final_status: Literal["found", "partial", "not_found"] | None = None

class ExtractionCorrectionIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    field: Literal["skills", "education", "experience"]
    action: Literal["ADD", "UPDATE", "REMOVE"]
    item_id: int | None = None
    value: str = Field(min_length=1, max_length=2000)
    evidence: str | None = None
    note: str = Field(min_length=1, max_length=2000)
    fields: dict[str, str] | None = None

class SkillCandidateReviewIn(BaseModel):
    action: Literal["confirm", "reject"]
class ErrorOut(BaseModel):
    error: dict
