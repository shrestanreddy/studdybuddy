"""Helper utilities for StudyBuddy."""

import json
import os
from fpdf import FPDF


def clean_text(text: str) -> str:
    """Return trimmed text with surrounding whitespace removed."""
    return text.strip()


def strip_code_fences(raw_text: str) -> str:
    """Remove optional markdown code fences (e.g. ```json ... ```) around JSON."""
    text = raw_text.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        # Drop opening ``` or ```json line.
        if lines:
            lines = lines[1:]
        # Drop closing ``` line if present.
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    return text


def parse_study_material(
    raw_text: str,
    require_mcqs: bool = True,
    require_written: bool = False,
) -> dict:
    """Parse and validate the JSON study material returned by Gemini."""
    cleaned = strip_code_fences(raw_text)
    data = json.loads(cleaned)

    if not isinstance(data, dict):
        raise ValueError("Expected a JSON object from the AI.")

    summary = data.get("summary")
    key_terms = data.get("key_terms")
    quiz = data.get("quiz")
    practice_questions = data.get("practice_questions")

    if not isinstance(summary, str) or not summary.strip():
        raise ValueError("Response is missing a valid 'summary'.")

    if not isinstance(key_terms, list) or len(key_terms) < 6:
        raise ValueError("Expected at least 6 items in 'key_terms'.")

    for item in key_terms:
        if (
            not isinstance(item, dict)
            or not str(item.get("term", "")).strip()
            or not str(item.get("meaning", "")).strip()
        ):
            raise ValueError("Each key term must include 'term' and 'meaning'.")

    if require_mcqs:
        if not isinstance(quiz, list) or len(quiz) != 5:
            raise ValueError("Expected exactly 5 questions in 'quiz'.")

        for idx, q in enumerate(quiz, start=1):
            if not isinstance(q, dict) or not str(q.get("question", "")).strip():
                raise ValueError(f"Question {idx} is missing 'question' text.")

            raw_options = q.get("options")
            if not isinstance(raw_options, list) or len(raw_options) != 4:
                raise ValueError(f"Question {idx} must have exactly 4 options.")

            options = [str(opt).strip() for opt in raw_options]
            if any(not opt for opt in options):
                raise ValueError(f"Question {idx} has an empty option.")

            answer = str(q.get("answer", "")).strip()
            if answer not in options:
                raise ValueError(
                    f"Question {idx} answer '{answer}' does not match any of its 4 options."
                )

            # Normalize trimmed options and answer on the returned dict.
            q["options"] = options
            q["answer"] = answer
    else:
        data["quiz"] = []

    if require_written:
        if not isinstance(practice_questions, list) or len(practice_questions) < 3:
            raise ValueError("Expected at least 3 items in 'practice_questions'.")
        for idx, pq in enumerate(practice_questions, start=1):
            if (
                not isinstance(pq, dict)
                or not str(pq.get("question", "")).strip()
                or not str(pq.get("answer", "")).strip()
            ):
                raise ValueError(f"Practice question {idx} must include 'question' and 'answer'.")
            pq["type"] = str(pq.get("type", "Short Answer")).strip() or "Short Answer"
            pq["question"] = str(pq["question"]).strip()
            pq["answer"] = str(pq["answer"]).strip()
    else:
        data["practice_questions"] = []

    return data


def parse_chapter_summary(raw_text: str) -> dict:
    """Parse and validate the JSON full-chapter summary returned by Gemini."""
    cleaned = strip_code_fences(raw_text)
    data = json.loads(cleaned)

    if not isinstance(data, dict):
        raise ValueError("Expected a JSON object for the chapter summary.")

    title = str(data.get("title", "")).strip()
    overview = str(data.get("overview", "")).strip()
    sections = data.get("sections")
    key_takeaways = data.get("key_takeaways", [])
    formulas_and_terms = data.get("formulas_and_terms", [])
    common_mistakes = data.get("common_mistakes", [])

    if not title or not overview:
        raise ValueError("Chapter summary must include 'title' and 'overview'.")

    if not isinstance(sections, list) or len(sections) < 3:
        raise ValueError("Chapter summary must include at least 3 sections.")

    cleaned_sections = []
    for sec in sections:
        if isinstance(sec, dict):
            heading = str(sec.get("heading", "")).strip()
            content = str(sec.get("content", "")).strip()
            raw_points = sec.get("key_points", [])
            key_points = (
                [str(p).strip() for p in raw_points if str(p).strip()]
                if isinstance(raw_points, list)
                else []
            )
            worked_example = str(sec.get("worked_example", "")).strip()
            if heading and content:
                cleaned_sections.append(
                    {
                        "heading": heading,
                        "content": content,
                        "key_points": key_points,
                        "worked_example": worked_example,
                    }
                )
    if len(cleaned_sections) < 3:
        raise ValueError("Chapter summary sections must have non-empty 'heading' and 'content'.")

    data["title"] = title
    data["overview"] = overview
    data["sections"] = cleaned_sections
    data["key_takeaways"] = (
        [str(t).strip() for t in key_takeaways if str(t).strip()]
        if isinstance(key_takeaways, list)
        else []
    )
    data["common_mistakes"] = (
        [str(m).strip() for m in common_mistakes if str(m).strip()]
        if isinstance(common_mistakes, list)
        else []
    )
    data["formulas_and_terms"] = (
        [
            {"term": str(item.get("term", "")).strip(), "meaning": str(item.get("meaning", "")).strip()}
            for item in formulas_and_terms
            if isinstance(item, dict) and str(item.get("term", "")).strip() and str(item.get("meaning", "")).strip()
        ]
        if isinstance(formulas_and_terms, list)
        else []
    )

    return data


def parse_pyqs(raw_text: str) -> dict:
    """Parse and validate the JSON Previous Year Questions (PYQs) returned by Gemini."""
    cleaned = strip_code_fences(raw_text)
    data = json.loads(cleaned)

    if not isinstance(data, dict):
        raise ValueError("Expected a JSON object for PYQs.")

    title = str(data.get("title", "")).strip()
    exam_focus = str(data.get("exam_focus", "")).strip()
    questions = data.get("questions")

    if not title:
        raise ValueError("PYQs response is missing 'title'.")

    if not isinstance(questions, list) or len(questions) < 5:
        raise ValueError("Expected at least 5 questions in 'questions'.")

    cleaned_questions = []
    for idx, q in enumerate(questions, start=1):
        if not isinstance(q, dict):
            raise ValueError(f"PYQ {idx} must be an object.")
        q_text = str(q.get("question", "")).strip()
        sol_text = str(q.get("solution", "")).strip()
        if not q_text or not sol_text:
            raise ValueError(f"PYQ {idx} must include 'question' and 'solution'.")
        cleaned_questions.append(
            {
                "section": str(q.get("section", "Exam Question")).strip() or "Exam Question",
                "pattern": str(q.get("pattern", "Board / Exam Pattern")).strip() or "Board / Exam Pattern",
                "question": q_text,
                "solution": sol_text,
            }
        )

    data["title"] = title
    data["exam_focus"] = exam_focus
    data["questions"] = cleaned_questions
    return data


def _sanitize_latin1(text: str) -> str:
    """Replace common Unicode punctuation/symbols so core PDF fonts never fail."""
    replacements = {
        "\u2013": "-",
        "\u2014": "--",
        "\u2018": "'",
        "\u2019": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u2022": "-",
        "\u2192": "->",
        "\u2264": "<=",
        "\u2265": ">=",
        "\u2248": "~=",
        "\u00d7": "x",
        "\u00f7": "/",
        "\u00b1": "+/-",
    }
    for src, dst in replacements.items():
        text = text.replace(src, dst)
    return text.encode("latin-1", errors="replace").decode("latin-1")


class _StudyPDF(FPDF):
    """FPDF subclass with a clean page-numbered footer."""

    def __init__(self, font_family: str = "Helvetica"):
        super().__init__()
        self._footer_font = font_family

    def footer(self) -> None:
        self.set_y(-12)
        self.set_font(self._footer_font, "", 9)
        self.set_text_color(120, 130, 145)
        self.cell(0, 8, f"StudyBuddy  |  Page {self.page_no()}", align="C")
        self.set_text_color(0, 0, 0)


def _create_pdf() -> tuple[_StudyPDF, str, bool]:
    """Initialize a PDF document with Windows Unicode font support when available."""
    arial_regular = r"C:\Windows\Fonts\arial.ttf"
    arial_bold = r"C:\Windows\Fonts\arialbd.ttf"
    unicode_font_loaded = os.path.exists(arial_regular) and os.path.exists(arial_bold)
    font_family = "ArialUni" if unicode_font_loaded else "Helvetica"

    pdf = _StudyPDF(font_family=font_family)
    pdf.set_margins(15, 15, 15)
    pdf.set_auto_page_break(auto=True, margin=16)
    if unicode_font_loaded:
        pdf.add_font("ArialUni", "", arial_regular)
        pdf.add_font("ArialUni", "B", arial_bold)
    pdf.add_page()
    return pdf, font_family, unicode_font_loaded


def _render_pdf_header(
    pdf: _StudyPDF,
    font_family: str,
    clean,
    title: str,
    subtitle: str,
) -> None:
    """Render a clean navy header banner at the top of the PDF."""
    pdf.set_fill_color(24, 49, 83)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font(font_family, "B", 16)
    pdf.multi_cell(pdf.epw, 9, clean(title), fill=True, padding=(4, 5, 2, 5), new_x="LMARGIN", new_y="NEXT")
    if subtitle:
        pdf.set_font(font_family, "", 10)
        pdf.set_text_color(210, 224, 240)
        pdf.multi_cell(pdf.epw, 6, clean(subtitle), fill=True, padding=(0, 5, 4, 5), new_x="LMARGIN", new_y="NEXT")
    pdf.set_text_color(0, 0, 0)
    pdf.ln(5)


def _render_section_heading(pdf: _StudyPDF, font_family: str, clean, heading: str) -> None:
    """Render an accented section heading with a subtle bottom rule."""
    pdf.set_font(font_family, "B", 13)
    pdf.set_text_color(24, 49, 83)
    pdf.multi_cell(pdf.epw, 7, clean(heading), new_x="LMARGIN", new_y="NEXT")
    y = pdf.get_y()
    pdf.set_draw_color(203, 213, 225)
    pdf.line(pdf.l_margin, y, pdf.w - pdf.r_margin, y)
    pdf.set_text_color(0, 0, 0)
    pdf.ln(2.5)


def build_chapter_pdf(
    chapter_data: dict,
    academic_level: str = "",
    difficulty: str = "",
) -> bytes:
    """Render a structured full-chapter summary dictionary into polished PDF bytes."""
    pdf, font_family, unicode_font_loaded = _create_pdf()
    clean = (lambda t: t) if unicode_font_loaded else _sanitize_latin1

    meta = " | ".join(
        part
        for part in ("Chapter Summary", academic_level, f"{difficulty} Difficulty" if difficulty else "")
        if part
    )
    _render_pdf_header(pdf, font_family, clean, chapter_data["title"], meta)

    # Overview
    _render_section_heading(pdf, font_family, clean, "Chapter Overview")
    pdf.set_font(font_family, "", 10.5)
    pdf.multi_cell(pdf.epw, 5.8, clean(chapter_data["overview"]), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)

    # Detailed Sections
    for idx, sec in enumerate(chapter_data["sections"], start=1):
        _render_section_heading(pdf, font_family, clean, f"{idx}. {sec['heading']}")
        pdf.set_font(font_family, "", 10.5)
        pdf.multi_cell(pdf.epw, 5.8, clean(sec["content"]), new_x="LMARGIN", new_y="NEXT")

        if sec.get("key_points"):
            pdf.ln(1.5)
            for pt in sec["key_points"]:
                pdf.set_x(pdf.l_margin + 4)
                pdf.multi_cell(pdf.epw - 4, 5.5, clean(f"- {pt}"), new_x="LMARGIN", new_y="NEXT")

        if sec.get("worked_example"):
            pdf.ln(2)
            pdf.set_fill_color(241, 245, 249)
            pdf.set_font(font_family, "B", 10)
            pdf.multi_cell(
                pdf.epw,
                5.5,
                clean("Worked Example / Illustration:"),
                fill=True,
                padding=(2.5, 4, 0.5, 4),
                new_x="LMARGIN",
                new_y="NEXT",
            )
            pdf.set_font(font_family, "", 10)
            pdf.multi_cell(
                pdf.epw,
                5.5,
                clean(sec["worked_example"]),
                fill=True,
                padding=(0.5, 4, 2.5, 4),
                new_x="LMARGIN",
                new_y="NEXT",
            )

        pdf.ln(4)

    # Key Terms & Formulas
    if chapter_data.get("formulas_and_terms"):
        _render_section_heading(pdf, font_family, clean, "Key Terms & Formulas")
        for item in chapter_data["formulas_and_terms"]:
            pdf.set_font(font_family, "B", 10.5)
            pdf.multi_cell(pdf.epw, 5.5, clean(f"- {item['term']}"), new_x="LMARGIN", new_y="NEXT")
            pdf.set_font(font_family, "", 10)
            pdf.set_x(pdf.l_margin + 5)
            pdf.multi_cell(pdf.epw - 5, 5.3, clean(item["meaning"]), new_x="LMARGIN", new_y="NEXT")
            pdf.ln(1)
        pdf.ln(3)

    # Common Mistakes to Avoid
    if chapter_data.get("common_mistakes"):
        _render_section_heading(pdf, font_family, clean, "Common Mistakes to Avoid")
        pdf.set_font(font_family, "", 10.5)
        for mistake in chapter_data["common_mistakes"]:
            pdf.multi_cell(pdf.epw, 5.6, clean(f"- {mistake}"), new_x="LMARGIN", new_y="NEXT")
        pdf.ln(3)

    # Key Takeaways
    if chapter_data.get("key_takeaways"):
        _render_section_heading(pdf, font_family, clean, "Key Takeaways")
        pdf.set_font(font_family, "", 10.5)
        for takeaway in chapter_data["key_takeaways"]:
            pdf.multi_cell(pdf.epw, 5.6, clean(f"- {takeaway}"), new_x="LMARGIN", new_y="NEXT")

    return bytes(pdf.output())


def build_pyq_data_from_material(
    material: dict,
    topic: str = "",
    academic_level: str = "",
) -> dict:
    """Assemble a PYQ-style question paper locally from already-generated study material (0 API calls)."""
    questions: list[dict] = []

    for q in material.get("quiz") or []:
        opts = q.get("options") or []
        opts_text = "\n".join(f"   ({chr(65 + i)}) {opt}" for i, opt in enumerate(opts))
        questions.append(
            {
                "section": "1-Mark / Objective",
                "pattern": q.get("topic") or "Board Exam Pattern",
                "question": f"{q['question']}\n{opts_text}" if opts_text else q["question"],
                "solution": f"Correct Option: {q['answer']}",
            }
        )

    for pq in material.get("practice_questions") or []:
        questions.append(
            {
                "section": pq.get("type") or "Short / Long Answer",
                "pattern": "Exam Pattern",
                "question": pq["question"],
                "solution": pq["answer"],
            }
        )

    # Supplement with 2-Mark concept/formula questions derived from key_terms (up to 10 total).
    for item in material.get("key_terms") or []:
        if len(questions) >= 10:
            break
        term = item.get("term", "").strip()
        meaning = item.get("meaning", "").strip()
        if term and meaning:
            questions.append(
                {
                    "section": "2-Mark / Concept & Formula",
                    "pattern": "High-Yield Exam Pattern",
                    "question": f"Define and explain '{term}'. Include any relevant formula, law, or unit.",
                    "solution": f"{term}: {meaning}",
                }
            )

    clean_topic = topic.strip() or "Study Topic"
    return {
        "title": f"{clean_topic} - Question Paper (PYQ Pattern)",
        "exam_focus": (
            f"Structured exam-style question paper for {academic_level or 'High School'} "
            f"covering core concepts, formulas, and problem-solving from {clean_topic}."
        ),
        "questions": questions,
    }


def build_pyq_pdf(
    pyq_data: dict,
    academic_level: str = "",
    difficulty: str = "",
) -> bytes:
    """Render Previous Year Questions (PYQs) and separate solutions into PDF bytes."""
    pdf, font_family, unicode_font_loaded = _create_pdf()
    clean = (lambda t: t) if unicode_font_loaded else _sanitize_latin1

    meta = " | ".join(
        part
        for part in ("Previous Year Questions (PYQs)", academic_level, f"{difficulty} Difficulty" if difficulty else "")
        if part
    )
    _render_pdf_header(pdf, font_family, clean, pyq_data["title"], meta)

    if pyq_data.get("exam_focus"):
        pdf.set_fill_color(241, 245, 249)
        pdf.set_font(font_family, "B", 10.5)
        pdf.multi_cell(
            pdf.epw,
            5.5,
            clean("Exam Focus & High-Yield Areas"),
            fill=True,
            padding=(2.5, 4, 0.5, 4),
            new_x="LMARGIN",
            new_y="NEXT",
        )
        pdf.set_font(font_family, "", 10)
        pdf.multi_cell(
            pdf.epw,
            5.5,
            clean(pyq_data["exam_focus"]),
            fill=True,
            padding=(0.5, 4, 2.5, 4),
            new_x="LMARGIN",
            new_y="NEXT",
        )
        pdf.ln(5)

    # Part 1: Questions
    _render_section_heading(pdf, font_family, clean, "Practice Questions")
    for idx, q in enumerate(pyq_data["questions"], start=1):
        pdf.set_font(font_family, "B", 10.5)
        pdf.set_text_color(24, 49, 83)
        pdf.multi_cell(
            pdf.epw,
            5.8,
            clean(f"Q{idx}. [{q['section']} | {q['pattern']}]"),
            new_x="LMARGIN",
            new_y="NEXT",
        )
        pdf.set_text_color(0, 0, 0)
        pdf.set_font(font_family, "", 10.5)
        pdf.multi_cell(pdf.epw, 5.8, clean(q["question"]), new_x="LMARGIN", new_y="NEXT")
        pdf.ln(3)

    # Part 2: Solutions on a fresh page
    pdf.add_page()
    _render_section_heading(pdf, font_family, clean, "Detailed Solutions & Marking Scheme")
    for idx, q in enumerate(pyq_data["questions"], start=1):
        pdf.set_font(font_family, "B", 10.5)
        pdf.set_text_color(24, 49, 83)
        pdf.multi_cell(
            pdf.epw,
            5.8,
            clean(f"Solution {idx} ({q['section']}):"),
            new_x="LMARGIN",
            new_y="NEXT",
        )
        pdf.set_text_color(0, 0, 0)
        pdf.set_font(font_family, "", 10.2)
        pdf.multi_cell(pdf.epw, 5.6, clean(q["solution"]), new_x="LMARGIN", new_y="NEXT")
        pdf.ln(3)

    return bytes(pdf.output())


_VALID_PLAN_ACTIVITIES = {"learn": "Learn", "practice": "Practice", "revise": "Revise", "quiz": "Quiz"}


def parse_study_plan(raw_text: str) -> dict:
    """Parse and validate the JSON study plan returned by Gemini."""
    cleaned = strip_code_fences(raw_text)
    data = json.loads(cleaned)

    if not isinstance(data, dict):
        raise ValueError("Expected a JSON object for the study plan.")

    summary = str(data.get("summary", "")).strip()
    days = data.get("days")
    raw_tips = data.get("tips", [])

    if not summary:
        raise ValueError("Study plan is missing 'summary'.")
    if not isinstance(days, list) or not days:
        raise ValueError("Study plan must include at least one day in 'days'.")

    cleaned_days = []
    for day in days:
        if not isinstance(day, dict):
            continue
        date_str = str(day.get("date", "")).strip()
        raw_sessions = day.get("sessions")
        if not date_str or not isinstance(raw_sessions, list):
            continue

        cleaned_sessions = []
        for sess in raw_sessions:
            if not isinstance(sess, dict):
                continue
            time_str = str(sess.get("time", "")).strip() or "Flexible"
            subject = str(sess.get("subject", "")).strip()
            topic = str(sess.get("topic", "")).strip()
            tip = str(sess.get("tip", "")).strip()
            try:
                duration_min = max(10, int(sess.get("duration_min", 45)))
            except (TypeError, ValueError):
                duration_min = 45
            raw_act = str(sess.get("activity", "Learn")).strip().lower()
            activity = _VALID_PLAN_ACTIVITIES.get(raw_act, "Learn")

            if subject or topic:
                cleaned_sessions.append(
                    {
                        "time": time_str,
                        "subject": subject or "Study Session",
                        "topic": topic or subject,
                        "duration_min": duration_min,
                        "activity": activity,
                        "tip": tip,
                    }
                )

        if cleaned_sessions:
            cleaned_days.append({"date": date_str, "sessions": cleaned_sessions})

    if not cleaned_days:
        raise ValueError("Study plan 'days' did not contain any valid sessions.")

    tips = (
        [str(t).strip() for t in raw_tips if str(t).strip()]
        if isinstance(raw_tips, list)
        else []
    )
    return {"summary": summary, "days": cleaned_days, "tips": tips}


def build_study_plan_pdf(
    plan_data: dict,
    academic_level: str = "",
    difficulty: str = "",
    exam_date: str = "",
) -> bytes:
    """Render a structured study plan dictionary into PDF bytes using the shared font fallback."""
    pdf, font_family, unicode_font_loaded = _create_pdf()
    clean = (lambda t: t) if unicode_font_loaded else _sanitize_latin1

    meta = " | ".join(
        part
        for part in (
            "Study Plan",
            academic_level,
            f"{difficulty} Difficulty" if difficulty else "",
            f"Target: {exam_date}" if exam_date else "",
        )
        if part
    )
    _render_pdf_header(pdf, font_family, clean, "Personalized Study Plan", meta)

    _render_section_heading(pdf, font_family, clean, "Plan Summary")
    pdf.set_font(font_family, "", 10.5)
    pdf.multi_cell(pdf.epw, 5.8, clean(plan_data.get("summary", "")), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(3)

    tips = plan_data.get("tips") or []
    if tips:
        pdf.set_font(font_family, "B", 10.5)
        pdf.multi_cell(pdf.epw, 5.8, clean("Key Study Tips:"), new_x="LMARGIN", new_y="NEXT")
        pdf.set_font(font_family, "", 10)
        for tip in tips:
            pdf.set_x(pdf.l_margin + 4)
            pdf.multi_cell(pdf.epw - 4, 5.5, clean(f"- {tip}"), new_x="LMARGIN", new_y="NEXT")
        pdf.ln(4)

    _render_section_heading(pdf, font_family, clean, "Day-by-Day Schedule")
    for day in plan_data.get("days", []):
        pdf.set_font(font_family, "B", 11)
        pdf.set_text_color(24, 49, 83)
        pdf.multi_cell(pdf.epw, 6.2, clean(day.get("date", "")), new_x="LMARGIN", new_y="NEXT")
        pdf.set_text_color(0, 0, 0)
        for sess in day.get("sessions", []):
            line = (
                f"[{sess.get('activity', 'Learn')}] {sess.get('time', '')} - "
                f"{sess.get('subject', '')}: {sess.get('topic', '')} ({sess.get('duration_min', 45)} min)"
            )
            pdf.set_font(font_family, "B", 9.8)
            pdf.set_x(pdf.l_margin + 4)
            pdf.multi_cell(pdf.epw - 4, 5.2, clean(line), new_x="LMARGIN", new_y="NEXT")
            if sess.get("tip"):
                pdf.set_font(font_family, "", 9.5)
                pdf.set_x(pdf.l_margin + 8)
                pdf.multi_cell(pdf.epw - 8, 5.0, clean(f"Tip: {sess['tip']}"), new_x="LMARGIN", new_y="NEXT")
        pdf.ln(2.5)

    return bytes(pdf.output())


def collect_student_activity(session_state) -> dict:
    """Collect the student's recent Learn, AI Chat, Quiz, and Study Planner activity from session_state."""
    learn_topics = list(session_state.get("learn_history", []))[-5:]

    chat_messages = session_state.get("chat_messages", [])
    chat_questions = [
        str(msg.get("content", "")).strip()
        for msg in chat_messages
        if isinstance(msg, dict) and msg.get("role") == "user" and str(msg.get("content", "")).strip()
    ][-10:]

    quiz_history = session_state.get("quiz_history", [])
    topic_scores: dict[str, list[int]] = {}
    for entry in quiz_history:
        topic_name = str(entry.get("topic", "")).strip()
        if topic_name:
            topic_scores.setdefault(topic_name, []).append(int(entry.get("score", 0)))

    lowest_accuracy_topics = sorted(
        [
            {"topic": t, "accuracy": round(sum(sc) / len(sc))}
            for t, sc in topic_scores.items()
        ],
        key=lambda item: item["accuracy"],
    )[:5]

    wrong_questions = list(session_state.get("wrong_quiz_questions", []))[-10:]
    planner_subjects = list(
        (session_state.get("study_plan_inputs") or {}).get("subjects") or []
    )

    academic_level = (
        (session_state.get("last_inputs") or {}).get("academic_level")
        or session_state.get("chat_academic_level")
        or (session_state.get("study_plan_inputs") or {}).get("academic_level")
        or "Grades 11–12"
    )

    return {
        "academic_level": academic_level,
        "learn_topics": learn_topics,
        "chat_questions": chat_questions,
        "lowest_accuracy_topics": lowest_accuracy_topics,
        "wrong_questions": wrong_questions,
        "planner_subjects": planner_subjects,
    }


def has_student_activity(activity: dict) -> bool:
    """Return True if the student has any recorded Learn, Chat, Quiz, or Study Planner activity."""
    return bool(
        activity.get("learn_topics")
        or activity.get("chat_questions")
        or activity.get("lowest_accuracy_topics")
        or activity.get("wrong_questions")
        or activity.get("planner_subjects")
    )


_VALID_TIP_TECHNIQUES = {
    "memory trick": "Memory trick",
    "analogy": "Analogy",
    "practice": "Practice",
    "revision": "Revision",
    "break it down": "Break it down",
}


def parse_personal_tips(raw_text: str) -> dict:
    """Parse and validate personalized study tips JSON returned by Gemini."""
    cleaned = strip_code_fences(raw_text)
    data = json.loads(cleaned)

    if not isinstance(data, dict):
        raise ValueError("Expected a JSON object for personalized tips.")

    focus_topic = str(data.get("focus_topic", "")).strip()
    raw_tips = data.get("tips")
    if not focus_topic:
        raise ValueError("Personalized tips response is missing 'focus_topic'.")
    if not isinstance(raw_tips, list) or not raw_tips:
        raise ValueError("Personalized tips response is missing 'tips'.")

    cleaned_tips = []
    for item in raw_tips:
        if not isinstance(item, dict):
            continue
        topic = str(item.get("topic", "")).strip()
        title = str(item.get("title", "")).strip()
        tip = str(item.get("tip", "")).strip()
        example = str(item.get("example", "")).strip()
        raw_tech = str(item.get("technique", "Revision")).strip().lower()
        technique = _VALID_TIP_TECHNIQUES.get(raw_tech, "Revision")
        if topic and title and tip:
            cleaned_tips.append(
                {
                    "topic": topic,
                    "title": title,
                    "tip": tip,
                    "example": example,
                    "technique": technique,
                }
            )

    if not cleaned_tips:
        raise ValueError("No valid tips were found in the response.")

    return {"focus_topic": focus_topic, "tips": cleaned_tips}
