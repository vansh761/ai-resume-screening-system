"""
PDF scorecard for one application (Milestone 13): why this candidate got this score.

The table shows, for each of the eight factors, the stored 0-100 score, the weight
that was stored WITH that score, and their product. The contribution total is
computed from those parts and printed next to the stored overall score, so a reader
can check the arithmetic. If a score predates stored weights, the weight columns
say "n/a" instead of guessing.

Known limits
-------------
- The built-in PDF fonts cover Latin-1 only. Any other character (for example a
  Chinese or Arabic name) is printed as "?" in the PDF. The Excel export keeps
  full Unicode. Bundling a Unicode font is the fix.
- Very long unbroken strings are split every 60 characters so they can wrap.
"""

import re
from dataclasses import dataclass, field

from fpdf import FPDF

# label, Score column, key in the stored weights, key in the stored explanation, basis
FACTORS = (
    ("Skills match", "skills_match_score", "skills_match", "skills_match", "extracted data"),
    ("Semantic similarity", "semantic_similarity_score", "semantic_similarity", "semantic_similarity", "embeddings"),
    ("Experience", "experience_match_score", "experience_match", "experience_match", "extracted data"),
    ("Education", "education_match_score", "education_match", "education_match", "extracted data"),
    ("ATS compatibility", "ats_score", "ats_score", "ats_compatibility", "heuristic"),
    ("Resume quality", "resume_quality_score", "resume_quality", "resume_quality", "heuristic"),
    ("Certifications", "certification_score", "certifications", "certifications", "keyword count"),
    ("Projects", "project_score", "projects", "projects", "keyword count"),
)

_CONTROL_CHARS = re.compile(r"[\x00-\x09\x0b-\x1f\x7f]")
_LONG_TOKEN = re.compile(r"(\S{60})(?=\S)")


@dataclass(frozen=True)
class ScorecardData:
    job_title: str
    candidate_name: str
    candidate_email: str
    resume_filename: str
    status: str
    applied_on: str
    overall: float
    scores: dict
    explanation: dict = field(default_factory=dict)


def pdf_text(value) -> str:
    """Makes any value safe for the built-in PDF fonts (Latin-1, no control characters, wrappable)."""
    text = _CONTROL_CHARS.sub("", str(value))
    text = _LONG_TOKEN.sub(r"\1 ", text)
    return text.encode("latin-1", "replace").decode("latin-1")


def _list_text(values) -> str:
    return ", ".join(str(v) for v in values) if isinstance(values, list) and values else "none"


def _yes_no(value) -> str:
    return "yes" if value else "no"


def _detail_text(block_key: str, block) -> str:
    if not isinstance(block, dict) or not block:
        return "No detail was stored for this factor."
    if block_key == "skills_match":
        return (
            f"Matched required skills: {_list_text(block.get('matched_required_skills'))}. "
            f"Matched preferred skills: {_list_text(block.get('matched_preferred_skills'))}. "
            f"Missing required skills: {_list_text(block.get('missing_required_skills'))}."
        )
    if "note" in block:
        return str(block["note"])
    if block_key == "experience_match":
        return (
            f"The resume shows {block.get('resume_years_experience')} years of experience; "
            f"the job requires {block.get('job_min_years_required')}."
        )
    if block_key == "education_match":
        return (
            f"Highest education found: {block.get('resume_education_level')}; "
            f"the job requires: {block.get('job_min_education_level')}."
        )
    if block_key == "semantic_similarity":
        return f"Cosine similarity between the resume and job embeddings: {block.get('cosine_similarity')}."
    if block_key == "ats_compatibility":
        return (
            f"Section headers found: {_list_text(block.get('section_headers_found'))}. "
            f"Email present: {_yes_no(block.get('has_email'))}. Phone present: {_yes_no(block.get('has_phone'))}. "
            f"Word count: {block.get('word_count')}."
        )
    if block_key == "resume_quality":
        return f"Bullet points: {block.get('bullet_point_count')}; words: {block.get('word_count')}."
    if block_key in ("certifications", "projects"):
        return f"Keyword mentions found: {block.get('mention_count')}."
    return "; ".join(f"{key}: {value}" for key, value in block.items())


def build_scorecard_pdf(data: ScorecardData) -> bytes:
    explanation = data.explanation if isinstance(data.explanation, dict) else {}
    stored_weights = explanation.get("weights_used")
    weights = stored_weights if isinstance(stored_weights, dict) else {}

    pdf = FPDF(format="A4")
    pdf.set_margins(15, 15, 15)
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    pdf.set_font("Helvetica", "B", 18)
    pdf.cell(0, 10, "Candidate scorecard", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 10)
    for line in (
        f"Job: {data.job_title}",
        f"Candidate: {data.candidate_name} ({data.candidate_email})",
        f"Resume file: {data.resume_filename}",
        f"Application status: {data.status}    Applied on: {data.applied_on}",
    ):
        pdf.multi_cell(0, 6, pdf_text(line), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)

    pdf.set_font("Helvetica", "B", 14)
    pdf.cell(0, 10, f"Overall score: {data.overall:.2f} / 100", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(1)

    widths = (58, 26, 26, 34, 36)
    pdf.set_font("Helvetica", "B", 9)
    pdf.set_fill_color(221, 230, 243)
    for width, title in zip(widths, ("Factor", "Score (0-100)", "Weight", "Contribution", "Basis")):
        pdf.cell(width, 7, title, border=1, fill=True)
    pdf.ln(7)

    pdf.set_font("Helvetica", "", 9)
    contribution_total = 0.0
    have_all_weights = True
    for label, score_attr, weight_key, _block_key, basis in FACTORS:
        raw = float(data.scores.get(score_attr, 0.0))
        weight = weights.get(weight_key)
        if isinstance(weight, (int, float)) and not isinstance(weight, bool):
            contribution = raw * weight
            contribution_total += contribution
            weight_text, contribution_text = f"{weight:.3f}", f"{contribution:.2f}"
        else:
            have_all_weights = False
            weight_text, contribution_text = "n/a", "n/a"
        pdf.cell(widths[0], 7, label, border=1)
        pdf.cell(widths[1], 7, f"{raw:.2f}", border=1)
        pdf.cell(widths[2], 7, weight_text, border=1)
        pdf.cell(widths[3], 7, contribution_text, border=1)
        pdf.cell(widths[4], 7, basis, border=1, new_x="LMARGIN", new_y="NEXT")

    pdf.set_font("Helvetica", "B", 9)
    total_text = f"{contribution_total:.2f}" if have_all_weights else "n/a"
    pdf.cell(sum(widths[:3]), 7, "Total of contributions", border=1)
    pdf.cell(widths[3], 7, total_text, border=1)
    pdf.cell(widths[4], 7, "", border=1, new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 9)
    pdf.cell(0, 7, f"Stored overall score: {data.overall:.2f}", new_x="LMARGIN", new_y="NEXT")
    if not have_all_weights:
        pdf.multi_cell(
            0, 5,
            "Weights were not stored with this score, so contributions cannot be shown.",
            new_x="LMARGIN", new_y="NEXT",
        )
    pdf.multi_cell(
        0, 5,
        "Contributions use the stored, rounded factor scores, so the total can differ from the overall score by a few hundredths.",
        new_x="LMARGIN", new_y="NEXT",
    )
    pdf.ln(3)

    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 8, "How each factor was scored", new_x="LMARGIN", new_y="NEXT")
    for label, _score_attr, _weight_key, block_key, _basis in FACTORS:
        pdf.set_font("Helvetica", "B", 10)
        pdf.cell(0, 6, label, new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", "", 9)
        pdf.multi_cell(
            0, 5, pdf_text(_detail_text(block_key, explanation.get(block_key))), new_x="LMARGIN", new_y="NEXT"
        )
        pdf.ln(1)

    pdf.ln(2)
    pdf.set_font("Helvetica", "I", 8)
    pdf.multi_cell(
        0, 4,
        "ATS compatibility and resume quality are structural heuristics; certifications and projects are keyword counts "
        "(placeholders with low weight). Skills, experience, education and semantic similarity use extracted or computed data.",
        new_x="LMARGIN", new_y="NEXT",
    )
    return bytes(pdf.output())
