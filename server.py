from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import uvicorn
from mapLocator import agenticMapper

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/search")
def search_papers(query: str):
    title = agenticMapper(query)
    return {"title": title}

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)

