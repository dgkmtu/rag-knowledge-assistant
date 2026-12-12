from uuid import UUID
from datetime import datetime

from pydantic import BaseModel

class DocumentRegistrationResponse(BaseModel):
	document_id: UUID
	version_id: UUID
	job_id: UUID
	status: str

class DocumentResponse(BaseModel):
	document_id: UUID
	name: str
	category: str | None
	document_type: str | None

	active_version_id: UUID | None
	active_version_no: int | None

	latest_version_id: UUID | None
	latest_version_no: int | None
	latest_version_status: str | None

	created_by: UUID
	created_at: datetime
	updated_at: datetime

class DocumentVersionResponse(BaseModel):
	version_id: UUID
	document_id: UUID
	version_no: int
	file_name: str
	file_type: str
	file_size: int
	status: str
	is_active: bool
	created_by: UUID
	created_at: datetime
	updated_at: datetime

class IndexingJobResponse(BaseModel):
	job_id: UUID
	version_id: UUID
	status: str
	attempt_count: int
	error_code: str | None
	error_message: str | None
	created_at: datetime
	started_at: datetime | None
	finished_at: datetime | None
	updated_at: datetime

class DocumentUpdateRequest(BaseModel):
	name: str | None = None
	category: str | None = None
	document_type: str | None = None
