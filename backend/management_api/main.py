from fastapi import FastAPI

app = FastAPI(title="Management API")

@app.get("/health")
def health():
	return {"status": "ok", "service": "management-api"}
