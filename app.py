from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, StringConstraints

from index_manual import REFERENCE
from rag import ModelUnavailable, make_assistant, model_file


WEB_DIR = Path(__file__).resolve().parent / "web"
assistant = make_assistant()
sections_by_url = {section["url"]: section for section in assistant.index.sections}

app = FastAPI(title="VersionDesk")
app.mount("/static", StaticFiles(directory=WEB_DIR), name="static")


class AskRequest(BaseModel):
    question: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
    version: Literal["4.2", "4.5"] | None = None


class Citation(BaseModel):
    title: str
    version: str | None
    url: str


class AskResponse(BaseModel):
    action: Literal["answer", "clarify_version", "abstain"]
    text: str
    citations: list[Citation]


@app.get("/", include_in_schema=False)
def home() -> FileResponse:
    return FileResponse(WEB_DIR / "index.html")


@app.get("/healthz", include_in_schema=False)
def health() -> dict[str, str]:
    try:
        model_file()
    except ModelUnavailable as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
    return {"status": "ok"}


@app.post("/ask")
def ask(request: AskRequest) -> AskResponse:
    try:
        reply = assistant.respond(request.question, request.version)
    except ModelUnavailable as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
    sources = [sections_by_url[url] for url in reply.sources]
    citations = [
        Citation(title=source["title"],
                 version=None if source["version"] == REFERENCE else source["version"],
                 url=source["url"])
        for source in sources
    ]
    return AskResponse(action=reply.action, text=reply.text, citations=citations)
