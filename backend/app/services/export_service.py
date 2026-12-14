"""
Exports (Milestone 13): the ranked-applicants Excel file and the data behind the PDF scorecard.

Everything that comes out of the database is converted to plain dataclasses first
(`ApplicantRow`, `ScorecardData`), and the file builders work only on those. That keeps
the formatting code testable without a database.

Spreadsheet safety
-------------------
Candidate names and emails come from signup forms, i.e. from strangers. A cell that
starts with "=", "+", "-" or "@" can be interpreted as a formula when the file is
opened (formula injection), and openpyxl stores any string starting with "=" as a
real formula cell. So every text value passes through `sanitize_cell`: characters
that are invalid in an .xlsx file are removed, and a value that starts with a
formula character gets a leading apostrophe (the standard OWASP mitigation). The
apostrophe is visible in the cell; that is the accepted trade-off.

Known limits
-------------
- At most `settings.EXPORT_MAX_ROWS` applicants are exported, best-ranked first; the
  file says so when it truncates.
- Only applications that have a stored score are exported (every application is
  scored when it is created).
"""

import io
import re
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.models.application import Application
from app.models.resume import Resume
from app.models.score import Score
from app.services.scorecard_pdf import FACTORS, ScorecardData

# Control characters that are not allowed in XML 1.0, and therefore not in an .xlsx cell.
_ILLEGAL_XML_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")
FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")

EXPORT_HEADERS = [
    "Rank", "Candidate", "Email", "Status", "Overall score", "Skills match", "Experience",
    "Education", "Semantic similarity", "ATS", "Resume quality", "Certifications", "Projects",
    "Years of experience", "Education level", "Matched required skills",
    "Matched preferred skills", "Missing required skills", "Applied on", "Resume file",
]
_SCORE_COLUMNS = range(5, 14)  # columns E..M: the overall score and the eight factor scores
_COLUMN_WIDTHS = {1: 6, 2: 24, 3: 30, 4: 14, 14: 12, 15: 14, 16: 30, 17: 30, 18: 30, 19: 12, 20: 28}


@dataclass(frozen=True)
class ApplicantRow:
    rank: int
    candidate_name: str
    candidate_email: str
    status: str
    overall: float
    skills: float
    experience: float
    education: float
    semantic: float
    ats: float
    quality: float
    certifications: float
    projects: float
    years_experience: float | None
    education_level: str | None
    matched_required: list[str] = field(default_factory=list)
    matched_preferred: list[str] = field(default_factory=list)
    missing_required: list[str] = field(default_factory=list)
    applied_on: str = ""
    resume_filename: str = ""


def sanitize_cell(value):
    """Makes a value safe to write into a spreadsheet cell (see the module docstring)."""
    if not isinstance(value, str):
        return value
    value = _ILLEGAL_XML_CHARS.sub("", value)
    if value.startswith(FORMULA_PREFIXES):
        return "'" + value
    return value


def _iso_date(value: datetime) -> str:
    if value.tzinfo is not None:
        value = value.astimezone(timezone.utc)
    return value.date().isoformat()


def _skills_block(explanation) -> dict:
    if isinstance(explanation, dict):
        block = explanation.get("skills_match")
        if isinstance(block, dict):
            return block
    return {}


def _names(block: dict, key: str) -> list[str]:
    values = block.get(key)
    return [str(value) for value in values] if isinstance(values, list) else []


def fetch_ranked_applicants(db: Session, job_id: uuid.UUID, limit: int) -> tuple[list[ApplicantRow], int]:
    """The job's scored applicants, best first (ties broken by id so the order is stable), and the total count."""
    total = (
        db.scalar(
            select(func.count())
            .select_from(Application)
            .join(Score, Score.application_id == Application.id)
            .where(Application.job_id == job_id)
        )
        or 0
    )
    applications = (
        db.execute(
            select(Application)
            .join(Score, Score.application_id == Application.id)
            .where(Application.job_id == job_id)
            .options(
                selectinload(Application.score),
                selectinload(Application.resume).selectinload(Resume.candidate),
            )
            .order_by(Score.overall_score.desc(), Application.id)
            .limit(limit)
        )
        .scalars()
        .all()
    )

    rows = []
    for rank, application in enumerate(applications, start=1):
        score = application.score
        resume = application.resume
        skills = _skills_block(score.explanation)
        level = resume.extracted_education_level
        rows.append(
            ApplicantRow(
                rank=rank,
                candidate_name=resume.candidate.full_name,
                candidate_email=resume.candidate.email,
                status=application.status.value,
                overall=score.overall_score,
                skills=score.skills_match_score,
                experience=score.experience_match_score,
                education=score.education_match_score,
                semantic=score.semantic_similarity_score,
                ats=score.ats_score,
                quality=score.resume_quality_score,
                certifications=score.certification_score,
                projects=score.project_score,
                years_experience=resume.extracted_years_experience,
                education_level=level.value if level is not None else None,
                matched_required=_names(skills, "matched_required_skills"),
                matched_preferred=_names(skills, "matched_preferred_skills"),
                missing_required=_names(skills, "missing_required_skills"),
                applied_on=_iso_date(application.created_at),
                resume_filename=resume.original_filename,
            )
        )
    return rows, total


def fetch_scorecard_data(application: Application) -> ScorecardData:
    """Plain data for the PDF. The caller has checked that the application has a score."""
    score = application.score
    resume = application.resume
    candidate = resume.candidate
    return ScorecardData(
        job_title=application.job.title,
        candidate_name=candidate.full_name,
        candidate_email=candidate.email,
        resume_filename=resume.original_filename,
        status=application.status.value,
        applied_on=_iso_date(application.created_at),
        overall=score.overall_score,
        scores={factor[1]: getattr(score, factor[1]) for factor in FACTORS},
        explanation=score.explanation if isinstance(score.explanation, dict) else {},
    )


def _row_values(row: ApplicantRow) -> list:
    return [
        row.rank, row.candidate_name, row.candidate_email, row.status, row.overall, row.skills,
        row.experience, row.education, row.semantic, row.ats, row.quality, row.certifications,
        row.projects, row.years_experience, row.education_level, ", ".join(row.matched_required),
        ", ".join(row.matched_preferred), ", ".join(row.missing_required), row.applied_on,
        row.resume_filename,
    ]


def build_applicants_workbook(rows: list[ApplicantRow], total: int) -> bytes:
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Ranked applicants"

    sheet.append(EXPORT_HEADERS)
    for cell in sheet[1]:
        cell.font = Font(bold=True)
        cell.fill = PatternFill("solid", fgColor="DDE6F3")
        cell.alignment = Alignment(wrap_text=True, vertical="top")

    for row in rows:
        sheet.append([sanitize_cell(value) for value in _row_values(row)])
        for column in _SCORE_COLUMNS:
            sheet.cell(row=sheet.max_row, column=column).number_format = "0.00"

    if total > len(rows):
        sheet.append([None])
        sheet.append(
            [
                sanitize_cell("Note"),
                sanitize_cell(f"Export limited to the best {len(rows)} of {total} applicants."),
            ]
        )

    for column, width in _COLUMN_WIDTHS.items():
        sheet.column_dimensions[sheet.cell(row=1, column=column).column_letter].width = width
    sheet.freeze_panes = "A2"

    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()
