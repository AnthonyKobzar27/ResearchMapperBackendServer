from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import uvicorn
from mapLocator import agenticMapper
import os

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "https://research-mapper-ecdvv7x3q-anthonykobzar27s-projects.vercel.app",
        "*"  # Keep wildcard as fallback
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/")
def root():
    return {"status": "ok", "message": "Research Mapper Backend API"}

@app.get("/search")
def search_papers(query: str):
    title = agenticMapper(query)
    return {"title": title}

if __name__ == "__main__":
    # Use Railway's PORT environment variable, default to 8000 for local dev
    port = int(os.environ.get("PORT", 8000))
    uvicorn.run(app, host="0.0.0.0", port=port)

