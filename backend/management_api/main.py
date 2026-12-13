from uuid import UUID

from fastapi import (
	FastAPI,
	File,
	Form,
	HTTPException,
	Query,
	UploadFile,
	Response,
)

from backend.common.config import get_settings
from backend.management_api.schemas import (
	DocumentRegistrationResponse,
	DocumentResponse,
	DocumentVersionResponse,
	IndexingJobResponse,
	DocumentUpdateRequest,
)
from backend.management_api.document_service import (
	DocumentRegistrationError,
	register_document,
	list_documents,
	get_document,
	list_document_versions,
	get_indexing_job,
	update_document,
	register_document_version,
	delete_document,
)

app = FastAPI(title="Management API")

@app.get("/health")
def health():
	return {"status": "ok", "service": "management-api"}

@app.post(
	"/documents",
	response_model = DocumentRegistrationResponse,
	status_code = 202
)
def create_document(
	user_id: UUID = Form(...),
	name: str = Form(...),
	category: str | None = Form(None),
	document_type: str | None = Form(None),
	file: UploadFile = File(...),
):
	settings = get_settings()

	content = file.file.read(settings.max_document_bytes + 1)

	try:
		return register_document(
			user_id = user_id,
			name = name,
			category = category,
			document_type = document_type,
			file_name = file.filename or "",
			content = content,
		)
	except DocumentRegistrationError as error:
		raise HTTPException(
			status_code = error.status_code,
			detail = str(error),
		) from error

@app.get(
	"/documents", 
	response_model=list[DocumentResponse],
)
def read_documents(
	user_id: UUID = Query(...),
):
	try:
		return list_documents(user_id)
	except DocumentRegistrationError as error:
		raise HTTPException(
			status_code = error.status_code,
			detail = str(error),
		) from error

@app.get(
	"/documents/{document_id}", 
	response_model=DocumentResponse,
)
def read_document(
	document_id: UUID,
	user_id: UUID = Query(...),
):
	try:
		return get_document(user_id, document_id)
	except DocumentRegistrationError as error:
		raise HTTPException(
			status_code = error.status_code,
			detail = str(error)
		) from error

@app.get(
	"/documents/{document_id}/versions", 
	response_model=list[DocumentVersionResponse],
)
def read_document_versions(
	document_id: UUID,
	user_id: UUID = Query(...),
):
	try:
		return list_document_versions(user_id, document_id)
	except DocumentRegistrationError as error:
		raise HTTPException(
			status_code = error.status_code,
			detail = str(error),
		) from error

@app.get(
	"/indexing-jobs/{job_id}",
	response_model=IndexingJobResponse,
)
def read_indexing_job(
	job_id: UUID,
	user_id: UUID = Query(...),
):
	try:
		return get_indexing_job(user_id, job_id)
	except DocumentRegistrationError as error:
		raise HTTPException(
			status_code = error.status_code,
			detail= str(error),
		) from error

@app.patch(
	"/documents/{document_id}",
	response_model=DocumentResponse
)
def patch_document(
	document_id: UUID,
	request: DocumentUpdateRequest,
	user_id: UUID = Query(...),
):
	try:
		return update_document(
		user_id = user_id,
		document_id = document_id,
		updates = request.model_dump(
			exclude_unset=True
			),
		)

	except DocumentRegistrationError as error:
		raise HTTPException(
			status_code = error.status_code,
			detail = str(error),
		) from error

@app.post(
	"/documents/{document_id}/versions",
	response_model=DocumentRegistrationResponse,
	status_code=202,
)
def create_document_version(
	document_id: UUID,
	user_id: UUID = Form(...),
	file: UploadFile = File(...),
):
	settings = get_settings()

	content = file.file.read(
		settings.max_document_bytes + 1
	)

	try:
		return register_document_version(
			user_id=user_id,
			document_id=document_id,
			file_name=file.filename or "",
			content=content
		)

	except DocumentRegistrationError as error:
		raise HTTPException(
			status_code=error.status_code,
			detail=str(error),
		) from error

@app.delete(
	"/documents/{document_id}",
	status_code=204,
	response_class=Response,
)
def remove_document(
	document_id: UUID,
	user_id: UUID = Query(...),
):
	try:
		delete_document(
			user_id=user_id,
			document_id=document_id,
		)

		return Response(status_code=204)

	except DocumentRegistrationError as error:
		raise HTTPException(
			status_code=error.status_code,
			detail=str(error),
		) from error

