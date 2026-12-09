import json
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, StringConstraints

from assistant import respond
from search import SECTIONS_FILE


WEB_DIR = Path(__file__).resolve().parent / "web"
sections = json.loads(SECTIONS_FILE.read_text(encoding="utf-8"))
sections_by_url = {section["url"]: section for section in sections}

app = FastAPI(title="VersionDesk")
app.mount("/static", StaticFiles(directory=WEB_DIR), name="static")


class AskRequest(BaseModel):
    question: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
    version: Literal["4.2", "4.5"] | None = None


class Citation(BaseModel):
    title: str
    version: str
    url: str


class AskResponse(BaseModel):
    action: Literal["answer", "clarify_version", "abstain"]
    text: str
    citations: list[Citation]


@app.get("/", include_in_schema=False)
def home() -> FileResponse:
    return FileResponse(WEB_DIR / "index.html")


@app.post("/ask")
def ask(request: AskRequest) -> AskResponse:
    reply = respond(sections, request.question, request.version)
    citations = [
        Citation(title=sections_by_url[url]["title"], version=sections_by_url[url]["version"], url=url)
        for url in reply.sources
    ]
    return AskResponse(action=reply.action, text=reply.text, citations=citations)
