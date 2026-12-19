"""Stage 3 LaTeX Scientific Studio API routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from fastapi.responses import Response
from pydantic import BaseModel, Field

from app.api.deps import get_current_user
from app.core.security import sanitize_filename
from app.db.models import User
from app.services import latex_engine

router = APIRouter(prefix="/latex", tags=["LaTeX Scientific Studio"])


class CompileLatexRequest(BaseModel):
    tex_source: str = Field(min_length=1)
    bib_source: str = ""


class GenerateTableRequest(BaseModel):
    headers: list[str]
    rows: list[list[str]]
    caption: str = "Experimental Results"


class ExportZipRequest(BaseModel):
    title: str = "latex_project"
    tex_source: str
    bib_source: str = ""


@router.get("/templates")
def list_latex_templates(current_user: User = Depends(get_current_user)):
    return {
        key: {"name": val["name"], "license": val["license"], "tex": val["tex"], "bib": val["bib"]}
        for key, val in latex_engine.LATEX_TEMPLATES.items()
    }


@router.post("/compile")
def compile_latex_route(
    payload: CompileLatexRequest,
    current_user: User = Depends(get_current_user),
):
    result = latex_engine.compile_latex(payload.tex_source, payload.bib_source)
    refs = latex_engine.extract_tex_symbols_and_refs(payload.tex_source, payload.bib_source)
    return {**result, "symbols": refs}


@router.post("/debug")
def debug_latex_route(
    payload: CompileLatexRequest,
    current_user: User = Depends(get_current_user),
):
    return {
        "diagnostics": latex_engine.lint_and_debug_tex(payload.tex_source),
        "safety_violations": latex_engine.validate_tex_safety(payload.tex_source),
        "symbols": latex_engine.extract_tex_symbols_and_refs(payload.tex_source, payload.bib_source),
    }


@router.post("/table")
def generate_latex_table_route(
    payload: GenerateTableRequest,
    current_user: User = Depends(get_current_user),
):
    return {"latex": latex_engine.generate_latex_table(payload.headers, payload.rows, payload.caption)}


@router.post("/export-zip")
def export_latex_zip_route(
    payload: ExportZipRequest,
    current_user: User = Depends(get_current_user),
):
    archive = latex_engine.export_latex_project_zip(payload.title, payload.tex_source, payload.bib_source)
    return Response(
        content=archive,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{sanitize_filename(payload.title)}.zip"'},
    )
