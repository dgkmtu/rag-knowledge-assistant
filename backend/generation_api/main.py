from fastapi import FastAPI

app = FastAPI(title="Generation API")

@app.get("/health")
def health():
	return {"status": "ok", "service": "generation-api"}
