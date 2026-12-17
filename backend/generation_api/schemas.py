from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

FeedbackType = Literal["GOOD", "BAD"]

class GenerationRequest(BaseModel):

    user_id: UUID
    search_id: UUID
    version_ids: list[UUID] = Field(
        min_length=1,
        max_length=3,
    )

    @field_validator("version_ids")
    @classmethod
    def validate_version_ids(
        cls, 
        values: list[UUID],
    ) -> list[UUID]:
        if len(values) != len(set(values)):
            raise ValueError(
                "Duplicate version IDs are not allowed"
            )

        return values

class GenerationReference(BaseModel):

    document_id: UUID
    version_id: UUID
    name: str
    excerpt: str

class GenerationResponse(BaseModel):

    generation_id: UUID
    search_id: UUID
    answer: str
    references: list[GenerationReference]
    missing_information: list[str]
    elapsed_ms: int

class FeedbackRequest(BaseModel):

    user_id: UUID
    feedback: FeedbackType

class FeedbackResponse(BaseModel):

    generation_id: UUID
    feedback: FeedbackType

class LLMGenerationOutput(BaseModel):

    answer: str
    references: list
    missing_information: list[str]

    @field_validator("answer")
    @classmethod
    def validate_answer(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Answer must not be empty")

        return value.strip()

class GenerationResponse(BaseModel):

    generation_id: UUID
    search_id: UUID
    answer: str
    references: list[GenerationReference]
    missing_information: list[str]
    warnings: list[str] = Field(
        default_factory=list
    )
    elapsed_ms: int