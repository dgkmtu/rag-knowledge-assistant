from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

SearchType = Literal["keyword", "vector", "hybrid"]

class SearchRequest(BaseModel):
    user_id: UUID
    query: str = Field(min_length=1, max_length=1000)
    search_type: SearchType = "hybrid"

    @field_validator("query")
    @classmethod
    def validate_query(cls, value: str) -> str:
        value = value.strip()

        if not value:
            raise ValueError("Query must not be empty")

        return value

class SearchResult(BaseModel):
    rank: int
    document_id: UUID
    version_id: UUID
    name: str
    chunk_id: str
    heading: str
    content: str
    score: float

class SearchResponse(BaseModel):
    search_id: UUID
    query: str
    search_type: SearchType
    elapsed_ms: int
    results: list[SearchResult]

class DocumentContentResponse(BaseModel):
    document_id: UUID
    version_id: UUID
    version_no: int
    name: str
    file_name: str
    file_type: str
    status: str
    is_active: bool
    content: str