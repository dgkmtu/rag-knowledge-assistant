from fastapi import FastAPI

app = FastAPI(title="Search API")

@app.get("/health")
def health():
	return {"status": "ok", "service": "search-api"}
