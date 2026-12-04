"""StudyBuddy - Generative AI study assistant built with Streamlit and Gemini."""

import datetime
import hashlib
import hmac
import html
import json
import os
from pathlib import Path
import re
import secrets
import sqlite3
import time
import pandas as pd
import streamlit as st

from ai import (
    AI_BUSY_MESSAGE,
    AIBusyError,
    chat_with_tutor,
    generate_chapter_summary,
    generate_personal_tips,
    generate_study_material,
    generate_study_plan,
    retry_questions_part,
)
from sample_data import SAMPLE_PYQS, SAMPLE_STUDY_MATERIAL
from utils import (
    build_chapter_pdf,
    build_pyq_data_from_material,
    build_pyq_pdf,
    build_study_plan_pdf,
    clean_text,
    collect_student_activity,
    has_student_activity,
)

# Number of multiple-choice questions in each generated quiz.
QUIZ_LENGTH = 5

USERS_DB_PATH = Path(__file__).with_name("users.db")
PBKDF2_ITERATIONS = 200_000
MAX_LOGIN_ATTEMPTS = 5
LOCKOUT_SECONDS = 60

NAV_PAGES = [
    ("Dashboard", "🏠 Dashboard"),
    ("Learn", "📚 Learn"),
    ("Practice", "📝 Practice"),
    ("AI Chat", "💬 AI Chat"),
    ("Study Planner", "📅 Study Planner"),
    ("Progress", "📈 Progress"),
    ("Tips", "💡 Tips"),
]


def clear_quiz_state(clear_material: bool = False) -> None:
    """Reset quiz and written-question selections, submission status, and optionally the generated material."""
    st.session_state["quiz_submitted"] = False
    st.session_state["written_submitted"] = False
    for idx in range(QUIZ_LENGTH):
        st.session_state.pop(f"quiz_q_{idx}", None)
    for idx in range(1, 11):
        st.session_state.pop(f"written_q_{idx}", None)
    if clear_material:
        st.session_state.pop("study_material", None)
        st.session_state.pop("chapter_pdf", None)
        st.session_state.pop("chapter_pdf_name", None)
        st.session_state.pop("chapter_pdf_error", None)
        st.session_state.pop("pyq_pdf", None)
        st.session_state.pop("pyq_pdf_name", None)
        st.session_state.pop("pyq_pdf_error", None)


def _create_chapter_pdf(inputs: dict) -> None:
    """Generate and store the chapter summary PDF in session state, or record an error."""
    st.session_state.pop("chapter_pdf_error", None)
    try:
        with st.spinner("Creating full chapter summary PDF..."):
            chapter_data = generate_chapter_summary(
                inputs["notes"],
                inputs["topic"],
                inputs["level"],
                academic_level=inputs["academic_level"],
            )
        pdf_bytes = build_chapter_pdf(
            chapter_data,
            academic_level=inputs["academic_level"],
            difficulty=inputs["level"],
        )
        safe_name = re.sub(r"[^a-zA-Z0-9_-]+", "_", chapter_data["title"]).strip("_") or "chapter_summary"
        st.session_state["chapter_pdf"] = pdf_bytes
        st.session_state["chapter_pdf_name"] = f"{safe_name[:50]}.pdf"
    except AIBusyError as err:
        st.session_state["chapter_pdf_error"] = str(err)
    except Exception as err:
        print(f"[StudyBuddy] Chapter Summary PDF error: {err}", flush=True)
        st.session_state["chapter_pdf_error"] = AI_BUSY_MESSAGE


def _create_pyq_pdf(inputs: dict) -> None:
    """Build the Practice Question Papers PDF locally from the generated study material (0 Gemini calls)."""
    st.session_state.pop("pyq_pdf_error", None)
    material = st.session_state.get("study_material") or {}
    if material.get("is_sample"):
        pyq_data = SAMPLE_PYQS
    else:
        pyq_data = build_pyq_data_from_material(
            material,
            topic=inputs.get("topic", ""),
            academic_level=inputs.get("academic_level", ""),
        )
        if not pyq_data.get("questions"):
            pyq_data = SAMPLE_PYQS

    pyq_bytes = build_pyq_pdf(
        pyq_data,
        academic_level=inputs.get("academic_level", ""),
        difficulty=inputs.get("level", ""),
    )
    safe_pyq_name = re.sub(r"[^a-zA-Z0-9_-]+", "_", pyq_data["title"]).strip("_") or "practice_question_papers"
    st.session_state["pyq_pdf"] = pyq_bytes
    st.session_state["pyq_pdf_name"] = f"{safe_pyq_name[:45]}_Paper.pdf"


def _record_activity(topic: str, activity_type: str, score: str = "—") -> None:
    """Update study streak and prepend an entry to the recent_activity list (max 5)."""
    today = datetime.date.today()
    last_date = st.session_state.get("last_study_date")
    streak = st.session_state.get("streak_days", 0)

    if last_date is None:
        streak = 1
    elif last_date == today - datetime.timedelta(days=1):
        streak += 1
    elif last_date < today - datetime.timedelta(days=1):
        streak = 1

    st.session_state["streak_days"] = streak
    st.session_state["last_study_date"] = today

    activities = st.session_state.get("recent_activity", [])
    activities.insert(
        0,
        {
            "topic": topic or "From Lecture Notes",
            "type": activity_type,
            "score": score,
            "ts": time.time(),
        },
    )
    st.session_state["recent_activity"] = activities[:5]


def _format_time_ago(ts: float) -> str:
    """Format a Unix timestamp as a short relative time string."""
    elapsed = max(0, int(time.time() - ts))
    if elapsed < 60:
        return "Just now"
    if elapsed < 3600:
        return f"{elapsed // 60}m ago"
    if elapsed < 86400:
        return f"{elapsed // 3600}h ago"
    return f"{elapsed // 86400}d ago"


def _load_css() -> None:
    """Load external styles.css and inject into the Streamlit app."""
    css_path = Path(__file__).with_name("styles.css")
    if css_path.exists():
        css = css_path.read_text(encoding="utf-8")
        st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)


def _get_app_url() -> str:
    """Return APP_URL from st.secrets or environment variables, or empty string if unset."""
    try:
        secret_url = st.secrets.get("APP_URL", "")
        if secret_url and str(secret_url).strip():
            return str(secret_url).strip()
    except Exception:
        pass
    return (os.getenv("APP_URL") or "").strip()


def _init_users_db() -> None:
    """Create the local SQLite users table if it does not already exist."""
    with sqlite3.connect(USERS_DB_PATH) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                salt TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.commit()


def _hash_password(password: str, salt: bytes) -> str:
    """Derive a hex PBKDF2-HMAC-SHA256 digest using at least 200,000 iterations."""
    return hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        PBKDF2_ITERATIONS,
    ).hex()


def _is_valid_email(email: str) -> bool:
    """Return True if email matches a standard email format."""
    return bool(re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email.strip()))


def _create_user(name: str, email: str, password: str) -> tuple[bool, str]:
    """Create a new user account in users.db using parameterized SQL."""
    _init_users_db()
    norm_email = email.strip().lower()
    salt = secrets.token_bytes(16)
    pw_hash = _hash_password(password, salt)
    created_at = datetime.datetime.now(datetime.timezone.utc).isoformat()

    try:
        with sqlite3.connect(USERS_DB_PATH) as conn:
            existing = conn.execute(
                "SELECT 1 FROM users WHERE email = ?",
                (norm_email,),
            ).fetchone()
            if existing:
                return False, "An account with this email is already registered."
            conn.execute(
                "INSERT INTO users (name, email, password_hash, salt, created_at) VALUES (?, ?, ?, ?, ?)",
                (name.strip(), norm_email, pw_hash, salt.hex(), created_at),
            )
            conn.commit()
        return True, ""
    except sqlite3.IntegrityError:
        return False, "An account with this email is already registered."


def _authenticate_user(email: str, password: str) -> tuple[bool, str]:
    """Verify email and password against users.db using constant-time hmac.compare_digest."""
    _init_users_db()
    norm_email = email.strip().lower()
    with sqlite3.connect(USERS_DB_PATH) as conn:
        row = conn.execute(
            "SELECT name, password_hash, salt FROM users WHERE email = ?",
            (norm_email,),
        ).fetchone()

    if not row:
        return False, ""

    user_name, stored_hash, salt_hex = row
    candidate_hash = _hash_password(password, bytes.fromhex(salt_hex))
    if hmac.compare_digest(candidate_hash, stored_hash):
        return True, user_name
    return False, ""


def _render_login_screen() -> None:
    """Display either the Sign in or Create account view and Continue as Guest option."""
    auth_mode = st.session_state.setdefault("auth_mode", "signin")

    _, col_center, _ = st.columns([1, 2.5, 1])
    with col_center:
        with st.container(border=True):
            st.markdown(
                """
                <div style="text-align: center; padding: 0.35rem 0 0.65rem;">
                    <div style="font-size: 2.3rem; line-height: 1.1;">📖</div>
                    <h2 style="margin: 0.35rem 0 0.2rem;">StudyBuddy</h2>
                    <p style="margin: 0; color: #9FB0C5; font-size: 0.95rem;">Your AI study assistant</p>
                </div>
                """,
                unsafe_allow_html=True,
            )

            if auth_mode == "signin":
                locked_until = st.session_state.get("login_locked_until", 0.0)
                remaining = int(locked_until - time.time())
                is_locked = remaining > 0

                if is_locked:
                    st.error(f"Too many wrong attempts. Sign-in is locked for {remaining} seconds.")

                si_email = st.text_input(
                    "Email",
                    value=st.session_state.get("auth_email_draft", ""),
                    key="signin_email",
                    placeholder="you@example.com",
                )
                si_password = st.text_input(
                    "Password",
                    type="password",
                    key="signin_password",
                    placeholder="Enter your password",
                )

                if st.button("Sign in", type="primary", key="login_signin_btn", disabled=is_locked):
                    if not si_email.strip() or not si_password:
                        st.error("Incorrect email or password")
                    else:
                        ok, found_name = _authenticate_user(si_email, si_password)
                        if ok:
                            st.session_state.pop("failed_login_attempts", None)
                            st.session_state.pop("login_locked_until", None)
                            st.session_state.pop("auth_email_draft", None)
                            st.session_state.pop("auth_name_draft", None)
                            st.session_state["name"] = found_name
                            st.session_state["email"] = si_email.strip().lower()
                            st.session_state["logged_in"] = True
                            st.session_state["active_page"] = "Dashboard"
                            st.rerun()
                        else:
                            attempts = st.session_state.get("failed_login_attempts", 0) + 1
                            if attempts >= MAX_LOGIN_ATTEMPTS:
                                st.session_state["failed_login_attempts"] = 0
                                st.session_state["login_locked_until"] = time.time() + LOCKOUT_SECONDS
                                st.rerun()
                            else:
                                st.session_state["failed_login_attempts"] = attempts
                                st.error("Incorrect email or password")

                sw_left, sw_right = st.columns([1.2, 1], vertical_alignment="center")
                with sw_left:
                    st.markdown('<p class="sb-auth-switch-text">New to StudyBuddy?</p>', unsafe_allow_html=True)
                with sw_right:
                    if st.button("Create account", key="switch_to_signup_btn"):
                        st.session_state["auth_email_draft"] = si_email
                        st.session_state["auth_mode"] = "signup"
                        st.rerun()
            else:
                su_name = st.text_input(
                    "Name",
                    value=st.session_state.get("auth_name_draft", ""),
                    key="signup_name",
                    placeholder="Enter your name",
                )
                su_email = st.text_input(
                    "Email",
                    value=st.session_state.get("auth_email_draft", ""),
                    key="signup_email",
                    placeholder="you@example.com",
                )
                su_password = st.text_input(
                    "Password",
                    type="password",
                    key="signup_password",
                    placeholder="At least 8 characters",
                )
                su_confirm = st.text_input(
                    "Confirm password",
                    type="password",
                    key="signup_confirm",
                    placeholder="Re-enter your password",
                )

                if st.button("Create account", type="primary", key="login_signup_btn"):
                    if not su_name.strip():
                        st.error("Please enter your name.")
                    elif not _is_valid_email(su_email):
                        st.error("Please enter a valid email address.")
                    elif len(su_password) < 8:
                        st.error("Password must be at least 8 characters long.")
                    elif su_password != su_confirm:
                        st.error("Passwords do not match.")
                    else:
                        created, err_msg = _create_user(su_name, su_email, su_password)
                        if not created:
                            st.error(err_msg)
                        else:
                            st.session_state.pop("auth_email_draft", None)
                            st.session_state.pop("auth_name_draft", None)
                            st.session_state["name"] = su_name.strip()
                            st.session_state["email"] = su_email.strip().lower()
                            st.session_state["logged_in"] = True
                            st.session_state["active_page"] = "Dashboard"
                            st.rerun()

                sw_left, sw_right = st.columns([1.3, 1], vertical_alignment="center")
                with sw_left:
                    st.markdown('<p class="sb-auth-switch-text">Already have an account?</p>', unsafe_allow_html=True)
                with sw_right:
                    if st.button("Sign in", key="switch_to_signin_btn"):
                        st.session_state["auth_name_draft"] = su_name
                        st.session_state["auth_email_draft"] = su_email
                        st.session_state["auth_mode"] = "signin"
                        st.rerun()

            st.divider()
            if st.button("Continue as Guest", key="login_guest_btn"):
                st.session_state["name"] = "Guest"
                st.session_state["email"] = ""
                st.session_state["logged_in"] = True
                st.session_state["active_page"] = "Dashboard"
                st.rerun()

        st.markdown(
            '<div class="sb-disclaimer">This is a demo sign-in for a school project. '
            "Please use a password you do not use anywhere else. Accounts may be reset when the app restarts.</div>",
            unsafe_allow_html=True,
        )


def _render_welcome_banner(user_name: str) -> None:
    """Render the glass welcome banner at the top of every page."""
    safe_name = html.escape(user_name)
    st.markdown(
        f"""
        <div class="sb-welcome-banner">
            <div class="sb-welcome-title">Welcome back, {safe_name}!</div>
            <p class="sb-welcome-sub">Ready to continue your learning journey? Let's make today productive.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


# Configure browser tab metadata and responsive sidebar layout.
st.set_page_config(
    page_title="StudyBuddy",
    page_icon="📖",
    layout="centered",
    initial_sidebar_state="expanded",
)
_load_css()

if not st.session_state.get("logged_in", False):
    _render_login_screen()
    st.stop()

user_name = st.session_state.get("name", "Guest")
if "active_page" not in st.session_state:
    st.session_state["active_page"] = "Dashboard"

# Left sidebar with logo, title, navigation menu, share link, and bottom user/plan/sign-out footer.
with st.sidebar:
    st.markdown(
        """
        <div style="display:flex; align-items:center; gap:0.65rem; margin-bottom:0.9rem;">
            <span style="font-size:1.75rem; line-height:1;">📖</span>
            <div>
                <div style="font-size:1.15rem; font-weight:700; line-height:1.15;">StudyBuddy</div>
                <div style="font-size:0.8rem; color:#9FB0C5;">AI Study Assistant</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    for page_key, page_label in NAV_PAGES:
        is_active = st.session_state["active_page"] == page_key
        if st.button(
            page_label,
            key=f"nav_{page_key}",
            type="primary" if is_active else "secondary",
        ):
            st.session_state["active_page"] = page_key
            st.rerun()

    st.divider()
    st.markdown(
        f"""
        <div class="sb-user-box">
            <div class="sb-user-name">{html.escape(user_name)}</div>
            <span class="sb-plan-badge">Free Plan</span>
        </div>
        """,
        unsafe_allow_html=True,
    )
    app_url = _get_app_url()
    if app_url:
        st.markdown("**Share** · Copy app link")
        st.code(app_url, language=None)
    if st.button("Sign out", key="sidebar_signout_btn"):
        st.session_state.clear()
        st.rerun()

# Top welcome banner on every page.
_render_welcome_banner(user_name)

active_page = st.session_state["active_page"]

# ==============================================================================
# PAGE 1: DASHBOARD
# ==============================================================================
if active_page == "Dashboard":
    study_sessions = st.session_state.get("study_sessions", 0)
    quizzes_completed = st.session_state.get("quizzes_completed", 0)
    quiz_scores = st.session_state.get("quiz_scores", [])
    avg_score = round(sum(quiz_scores) / len(quiz_scores)) if quiz_scores else 0
    streak_days = st.session_state.get("streak_days", 0)

    # 1. Row of 4 real-data stat cards
    s_col1, s_col2, s_col3, s_col4 = st.columns(4)
    stat_items = [
        (s_col1, "📚", str(study_sessions), "Study Sessions"),
        (s_col2, "✅", str(quizzes_completed), "Quizzes Completed"),
        (s_col3, "🎯", f"{avg_score}%", "Average Score"),
        (s_col4, "🔥", f"{streak_days}d" if streak_days else "0", "Study Streak"),
    ]
    for col, icon, val, label in stat_items:
        with col:
            st.markdown(
                f"""
                <div class="sb-stat-card">
                    <div class="sb-stat-icon">{icon}</div>
                    <div class="sb-stat-value">{val}</div>
                    <div class="sb-stat-label">{label}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    # 2. Quick Actions row with 4 colored-tile cards
    st.subheader("Quick Actions")
    qa_cols = st.columns(4)
    quick_actions = [
        ("tile-blue", "✨", "Generate Study Material", "Summarize topics & extract key formulas.", "Learn", "qa_learn"),
        ("tile-green", "📝", "Take a Quiz", "Test yourself with MCQs & written questions.", "Practice", "qa_quiz"),
        ("tile-purple", "📖", "Chapter Guide", "Create a textbook-grade chapter summary PDF.", "Learn", "qa_guide"),
        ("tile-orange", "📄", "Exam PYQs", "Build a practice question paper PDF.", "Learn", "qa_pyq"),
    ]
    for col, (tile_cls, icon, title, desc, target_page, btn_key) in zip(qa_cols, quick_actions):
        with col:
            st.markdown(
                f"""
                <div class="sb-action-card">
                    <div class="sb-tile-icon {tile_cls}">{icon}</div>
                    <div class="sb-action-title">{title}</div>
                    <p class="sb-action-desc">{desc}</p>
                </div>
                """,
                unsafe_allow_html=True,
            )
            if st.button("Get started →", key=btn_key):
                st.session_state["active_page"] = target_page
                st.rerun()

    # 3. Recent Activity list (last 5 actions) or friendly empty-state
    st.subheader("Recent Activity")
    with st.container(border=True):
        activities = st.session_state.get("recent_activity", [])
        if not activities:
            st.markdown(
                """
                <div class="sb-empty-state">
                    <div class="sb-empty-icon">🧭</div>
                    <div>No activity yet. Generate your first quiz!</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
        else:
            rows_html = []
            for act in activities[:5]:
                topic_safe = html.escape(act["topic"])
                type_safe = html.escape(act["type"])
                score_safe = html.escape(str(act["score"]))
                ago_safe = html.escape(_format_time_ago(act["ts"]))
                rows_html.append(
                    f"""
                    <div class="sb-activity-row">
                        <div>
                            <div class="sb-activity-topic">{topic_safe}</div>
                            <div class="sb-activity-meta">{type_safe} · {ago_safe}</div>
                        </div>
                        <span class="sb-activity-score">{score_safe}</span>
                    </div>
                    """
                )
            st.markdown("".join(rows_html), unsafe_allow_html=True)

# ==============================================================================
# PAGE 2: LEARN (Study Setup form + Summary, PDFs, and Key Terms results)
# ==============================================================================
elif active_page == "Learn":
    with st.container(border=True):
        st.markdown('<span class="sb-tag sb-tag-blue">Study Setup</span>', unsafe_allow_html=True)
        topic_input = st.text_input(
            "Topic",
            placeholder="e.g., Chemical Equilibrium, Integration by Parts, Macroeconomics, Electromagnetism...",
        )
        notes_input = st.text_area(
            "Notes",
            placeholder="Paste your lecture notes or textbook excerpts here (optional if a topic is entered above)...",
            height=160,
        )

        col_level, col_diff = st.columns(2)
        with col_level:
            academic_level = st.selectbox(
                "Academic Level",
                options=["Grades 6–8", "Grades 9–10", "Grades 11–12"],
                index=2,
            )
        with col_diff:
            level = (
                st.segmented_control(
                    "Difficulty Level",
                    options=["Easy", "Medium", "Hard"],
                    default="Easy",
                )
                or "Easy"
            )

        col_qmode, col_pdf = st.columns(2)
        with col_qmode:
            question_mode = st.selectbox(
                "Practice Questions",
                options=["MCQs Only", "Written Questions", "Mixed (MCQs + Written)", "None"],
                index=0,
            )
        with col_pdf:
            st.write("")
            generate_pdf = st.toggle("Full Chapter Summary (PDF)", value=False)
            generate_pyq_pdf = st.toggle("Practice Question Papers (PDF)", value=False)

        if st.button("Generate", type="primary"):
            cleaned_notes = clean_text(notes_input)
            cleaned_topic = clean_text(topic_input)

            if not cleaned_notes and not cleaned_topic:
                st.warning("Please enter a topic or paste some notes first.")
            else:
                clear_quiz_state(clear_material=False)
                inputs = {
                    "notes": cleaned_notes,
                    "topic": cleaned_topic,
                    "level": level,
                    "academic_level": academic_level,
                    "question_mode": question_mode,
                }
                st.session_state["last_inputs"] = inputs
                st.session_state.pop("chapter_pdf", None)
                st.session_state.pop("chapter_pdf_name", None)
                st.session_state.pop("chapter_pdf_error", None)
                st.session_state.pop("pyq_pdf", None)
                st.session_state.pop("pyq_pdf_name", None)
                st.session_state.pop("pyq_pdf_error", None)

                # 1. Generate summary, key terms, and practice questions (sequentially).
                try:
                    with st.spinner("Generating study material with Gemini..."):
                        material = generate_study_material(
                            cleaned_notes,
                            cleaned_topic,
                            level,
                            academic_level=academic_level,
                            question_mode=question_mode,
                        )
                    st.session_state["study_material"] = material
                except (AIBusyError, json.JSONDecodeError, ValueError, Exception) as err:
                    print(f"[StudyBuddy] Falling back to sample data due to error: {err}", flush=True)
                    st.session_state["study_material"] = dict(SAMPLE_STUDY_MATERIAL)

                st.session_state["study_sessions"] = st.session_state.get("study_sessions", 0) + 1
                learn_hist = st.session_state.get("learn_history", [])
                learn_hist.append(
                    {
                        "topic": cleaned_topic or "From Lecture Notes",
                        "academic_level": academic_level,
                        "difficulty": level,
                    }
                )
                st.session_state["learn_history"] = learn_hist[-5:]
                _record_activity(
                    cleaned_topic or "From Lecture Notes",
                    "Study Material",
                    f"{level} · {academic_level}",
                )

                # 2. Generate Chapter Summary PDF sequentially (only if toggled).
                if generate_pdf:
                    _create_chapter_pdf(inputs)

                # 3. Build Practice Question Papers PDF locally if toggled (0 extra Gemini calls).
                if generate_pyq_pdf:
                    _create_pyq_pdf(inputs)

    material = st.session_state.get("study_material")
    if material:
        if material.get("is_sample"):
            st.info("Showing a sample because the AI is busy.")

        active_inputs = st.session_state.get("last_inputs") or {
            "level": level,
            "academic_level": academic_level,
            "question_mode": question_mode,
        }
        q_count = len(material.get("quiz") or []) + len(material.get("practice_questions") or [])
        est_minutes = max(5, q_count * 2) if q_count else 5
        st.markdown(
            f"""
            <div class="sb-chips-row">
                <span class="sb-chip">🎓 {html.escape(active_inputs["academic_level"])}</span>
                <span class="sb-chip">🎯 {html.escape(active_inputs["level"])}</span>
                <span class="sb-chip">📝 {q_count} Questions</span>
                <span class="sb-chip">⏱️ ~{est_minutes} min</span>
            </div>
            """,
            unsafe_allow_html=True,
        )

        # Summary card with pastel tag and PDF controls
        with st.container(border=True):
            st.markdown('<span class="sb-tag sb-tag-blue">Summary</span>', unsafe_allow_html=True)
            st.subheader("Topic Overview")
            st.write(material["summary"])

            pdf_col1, pdf_col2 = st.columns(2)
            with pdf_col1:
                pdf_bytes = st.session_state.get("chapter_pdf")
                chapter_err = st.session_state.get("chapter_pdf_error")
                if pdf_bytes:
                    st.download_button(
                        label="Download Chapter Summary (PDF)",
                        data=pdf_bytes,
                        file_name=st.session_state.get("chapter_pdf_name", "chapter_summary.pdf"),
                        mime="application/pdf",
                    )
                elif chapter_err:
                    st.error(chapter_err)
                    if st.session_state.get("last_inputs") and st.button("Retry", key="retry_chapter_pdf"):
                        _create_chapter_pdf(st.session_state["last_inputs"])
                        st.rerun()
                elif st.session_state.get("last_inputs"):
                    if st.button("Create Chapter Summary (PDF)"):
                        _create_chapter_pdf(st.session_state["last_inputs"])
                        st.rerun()

            with pdf_col2:
                pyq_bytes = st.session_state.get("pyq_pdf")
                pyq_err = st.session_state.get("pyq_pdf_error")
                if pyq_bytes:
                    st.download_button(
                        label="Download Practice Question Papers (PDF)",
                        data=pyq_bytes,
                        file_name=st.session_state.get("pyq_pdf_name", "practice_question_papers.pdf"),
                        mime="application/pdf",
                    )
                elif pyq_err:
                    st.error(pyq_err)
                    if st.session_state.get("last_inputs") and st.button("Retry", key="retry_pyq_pdf"):
                        _create_pyq_pdf(st.session_state["last_inputs"])
                        st.rerun()
                elif st.session_state.get("last_inputs"):
                    if st.button("Create Practice Question Papers (PDF)"):
                        _create_pyq_pdf(st.session_state["last_inputs"])
                        st.rerun()

        # Key Terms card with colored pills
        with st.container(border=True):
            st.markdown('<span class="sb-tag sb-tag-orange">Key Concepts</span>', unsafe_allow_html=True)
            st.subheader("Key Terms & Formulas")
            pill_classes = ("pill-blue", "pill-orange", "pill-purple")
            pills_html = ['<div class="sb-pills-grid">']
            for idx, item in enumerate(material["key_terms"]):
                cls = pill_classes[idx % len(pill_classes)]
                term_safe = html.escape(str(item["term"]))
                meaning_safe = html.escape(str(item["meaning"]))
                pills_html.append(
                    f'<div class="sb-term-pill {cls}">'
                    f'<span class="sb-term-title">{term_safe}</span>'
                    f'<span class="sb-term-meaning">{meaning_safe}</span>'
                    f"</div>"
                )
            pills_html.append("</div>")
            st.markdown("".join(pills_html), unsafe_allow_html=True)

# ==============================================================================
# PAGE 3: PRACTICE (Written questions + numbered MCQ cards + step progress bar)
# ==============================================================================
elif active_page == "Practice":
    material = st.session_state.get("study_material")
    if not material:
        with st.container(border=True):
            st.markdown('<span class="sb-tag sb-tag-purple">Practice Arena</span>', unsafe_allow_html=True)
            st.write("Generate study material on the **Learn** page first to unlock practice questions and quizzes.")
            if st.button("Go to Learn", type="primary", key="practice_go_learn"):
                st.session_state["active_page"] = "Learn"
                st.rerun()
    else:
        if material.get("quiz_error"):
            with st.container(border=True):
                q_err_col1, q_err_col2 = st.columns([4, 1])
                with q_err_col1:
                    st.error(material["quiz_error"])
                with q_err_col2:
                    if st.session_state.get("last_inputs") and st.button("Retry", key="retry_questions_btn"):
                        inputs = st.session_state["last_inputs"]
                        try:
                            with st.spinner("Retrying practice questions..."):
                                q_res = retry_questions_part(
                                    inputs["notes"],
                                    inputs["topic"],
                                    inputs["level"],
                                    inputs["academic_level"],
                                    inputs["question_mode"],
                                    material["summary"],
                                    material["key_terms"],
                                )
                            material["quiz"] = q_res["quiz"]
                            material["practice_questions"] = q_res["practice_questions"]
                            material["quiz_error"] = None
                            st.rerun()
                        except AIBusyError as err:
                            material["quiz_error"] = str(err)
                            st.rerun()
                        except Exception as err:
                            print(f"[StudyBuddy] Retry questions error: {err}", flush=True)
                            material["quiz_error"] = AI_BUSY_MESSAGE
                            st.rerun()

        # Written / Short & Long Answer practice questions
        written_questions = material.get("practice_questions") or []
        if written_questions:
            st.subheader("Practice Questions (Written)")
            written_submitted = st.session_state.get("written_submitted", False)
            for idx, pq in enumerate(written_questions, start=1):
                with st.container(border=True):
                    st.markdown(
                        f'<span class="sb-tag sb-tag-orange">{html.escape(pq["type"])}</span>',
                        unsafe_allow_html=True,
                    )
                    st.markdown(f"**Q{idx}. {pq['question']}**")
                    st.text_area(
                        f"Your answer for Q{idx}",
                        key=f"written_q_{idx}",
                        placeholder="Write your working or answer here...",
                        height=90,
                        label_visibility="collapsed",
                        disabled=written_submitted,
                    )
                    if written_submitted:
                        with st.expander("Model Answer", expanded=True):
                            st.write(pq["answer"])

            if not written_submitted:
                if st.button("Submit Written Answers", type="primary", key="submit_written_btn"):
                    st.session_state["written_submitted"] = True
                    inputs = st.session_state.get("last_inputs") or {}
                    _record_activity(
                        inputs.get("topic") or "From Lecture Notes",
                        "Written Practice",
                        f"{len(written_questions)} Qs",
                    )
                    st.rerun()
            else:
                st.button("Submit Written Answers", disabled=True, key="submit_written_disabled")

        # Interactive 5-question multiple-choice quiz
        quiz = material.get("quiz") or []
        if quiz:
            st.subheader("Practice Quiz")
            user_choices = []
            total_q = len(quiz)

            for idx, q in enumerate(quiz):
                with st.container(border=True):
                    st.markdown(
                        f'<div class="sb-step-badge">Question {idx + 1} of {total_q}</div>',
                        unsafe_allow_html=True,
                    )
                    st.markdown(f"**{q['question']}**")
                    choice = st.radio(
                        label=f"Question {idx + 1} options",
                        options=q["options"],
                        index=None,
                        key=f"quiz_q_{idx}",
                        label_visibility="collapsed",
                        disabled=st.session_state.get("quiz_submitted", False),
                    )
                    user_choices.append(choice)

            # Step progress bar at the bottom of the quiz
            answered_count = sum(1 for c in user_choices if c is not None)
            pct = int((answered_count / total_q) * 100) if total_q else 0
            current_step = min(answered_count + 1, total_q) if answered_count < total_q else total_q
            st.markdown(
                f"""
                <div class="sb-progress-wrap">
                    <div class="sb-progress-label">
                        <span>Question {current_step} of {total_q}</span>
                        <span>{answered_count} / {total_q} answered ({pct}%)</span>
                    </div>
                    <div class="sb-progress-track">
                        <div class="sb-progress-fill" style="width: {pct}%;"></div>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

            col1, col2 = st.columns(2)
            with col1:
                if not st.session_state.get("quiz_submitted", False):
                    if st.button("Submit Answers", type="primary"):
                        st.session_state["quiz_submitted"] = True
                        score = sum(
                            1 for choice, q in zip(user_choices, quiz) if choice == q["answer"]
                        )
                        pct_score = round((score / len(quiz)) * 100) if quiz else 0
                        st.session_state["quizzes_completed"] = (
                            st.session_state.get("quizzes_completed", 0) + 1
                        )
                        scores_list = st.session_state.get("quiz_scores", [])
                        scores_list.append(pct_score)
                        st.session_state["quiz_scores"] = scores_list
                        inputs = st.session_state.get("last_inputs") or {}
                        topic_label = inputs.get("topic") or "From Lecture Notes"
                        history = st.session_state.get("quiz_history", [])
                        history.append(
                            {
                                "attempt": len(history) + 1,
                                "topic": topic_label,
                                "score": pct_score,
                                "difficulty": inputs.get("level", "Medium"),
                                "time": datetime.datetime.now().strftime("%H:%M"),
                            }
                        )
                        st.session_state["quiz_history"] = history
                        wrong_list = st.session_state.get("wrong_quiz_questions", [])
                        for choice, q in zip(user_choices, quiz):
                            if choice != q["answer"]:
                                wrong_list.append(
                                    {
                                        "topic": q.get("topic") or topic_label,
                                        "question": q["question"],
                                        "correct_answer": q["answer"],
                                        "user_answer": choice or "Unanswered",
                                    }
                                )
                        st.session_state["wrong_quiz_questions"] = wrong_list[-20:]
                        _record_activity(
                            topic_label,
                            "MCQ Quiz",
                            f"{score}/{len(quiz)} ({pct_score}%)",
                        )
                        st.rerun()
                else:
                    st.button("Submit Answers", disabled=True)
            with col2:
                if st.button("Generate New Quiz"):
                    clear_quiz_state(clear_material=True)
                    st.session_state["active_page"] = "Learn"
                    st.rerun()

            # Score and full answer breakdown below the quiz after submission
            if st.session_state.get("quiz_submitted", False):
                score = sum(1 for choice, q in zip(user_choices, quiz) if choice == q["answer"])
                with st.container(border=True):
                    st.markdown('<span class="sb-tag sb-tag-purple">Quiz Results</span>', unsafe_allow_html=True)
                    st.subheader(f"Score: {score} / {len(quiz)}")
                    topic_label = (st.session_state.get("last_inputs") or {}).get("topic") or "my study notes"
                    share_url = _get_app_url()
                    share_msg = (
                        f"I scored {score}/{len(quiz)} on {topic_label} with StudyBuddy! Try it: {share_url}"
                        if share_url
                        else f"I scored {score}/{len(quiz)} on {topic_label} with StudyBuddy!"
                    )
                    st.text_input("Copy my result", value=share_msg, key="copy_quiz_result_box")
                    for idx, (choice, q) in enumerate(zip(user_choices, quiz), start=1):
                        if choice == q["answer"]:
                            st.success(f"Q{idx}: Correct! — **{q['answer']}**")
                        else:
                            st.error(f"Q{idx}: Wrong. Correct answer: **{q['answer']}**")

# ==============================================================================
# PAGE 4: AI CHAT
# ==============================================================================
elif active_page == "AI Chat":
    academic_level = (
        (st.session_state.get("last_inputs") or {}).get("academic_level")
        or st.session_state.get("chat_academic_level")
    )

    if not academic_level:
        with st.container(border=True):
            st.markdown('<span class="sb-tag sb-tag-blue">Quick Setup</span>', unsafe_allow_html=True)
            st.subheader("What is your academic level?")
            st.write("Pick your grade level once so StudyBuddy can tailor explanations for you.")
            chosen_level = st.selectbox(
                "Academic Level",
                ["Grades 6–8", "Grades 9–10", "Grades 11–12"],
                index=None,
                placeholder="Choose your academic level...",
                key="chat_level_picker",
            )
            if chosen_level:
                st.session_state["chat_academic_level"] = chosen_level
                st.rerun()
    else:
        if "chat_messages" not in st.session_state or not st.session_state["chat_messages"]:
            st.session_state["chat_messages"] = [
                {
                    "role": "assistant",
                    "content": f"Hi {user_name}! Ask me any doubt about your studies.",
                }
            ]

        # Header controls: level info and Clear chat button
        hdr_col1, hdr_col2 = st.columns([3, 1])
        with hdr_col1:
            st.caption(f"Tutor Level: **{academic_level}**")
        with hdr_col2:
            if st.button("Clear chat", key="clear_chat_btn"):
                st.session_state["chat_messages"] = [
                    {
                        "role": "assistant",
                        "content": f"Hi {user_name}! Ask me any doubt about your studies.",
                    }
                ]
                st.rerun()

        # Render conversation history
        for msg in st.session_state["chat_messages"]:
            with st.chat_message(msg["role"]):
                st.markdown(msg["content"])

        user_input = st.chat_input("Ask any study doubt...")

        if user_input and user_input.strip():
            clean_q = user_input.strip()
            history_snapshot = list(st.session_state["chat_messages"])

            st.session_state["chat_messages"].append({"role": "user", "content": clean_q})

            with st.chat_message("user"):
                st.markdown(clean_q)

            with st.chat_message("assistant"):
                with st.spinner("Thinking..."):
                    try:
                        reply = chat_with_tutor(history_snapshot, clean_q, academic_level)
                    except AIBusyError as err:
                        reply = str(err)
                    except Exception as err:
                        print(f"[StudyBuddy] AI Chat error: {err}", flush=True)
                        reply = AI_BUSY_MESSAGE
                st.markdown(reply)

            st.session_state["chat_messages"].append({"role": "assistant", "content": reply})
            st.rerun()

        st.markdown(
            '<div class="sb-disclaimer">AI can make mistakes. Check important facts with your textbook.</div>',
            unsafe_allow_html=True,
        )

# ==============================================================================
# PAGE 5: STUDY PLANNER
# ==============================================================================
elif active_page == "Study Planner":
    saved_plan = st.session_state.get("study_plan")
    is_editing = st.session_state.get("study_plan_editing", False)

    if saved_plan and not is_editing:
        plan_inputs = st.session_state.get("study_plan_inputs") or {}
        done_map = st.session_state.setdefault("study_plan_done", {})

        # 1. Plan summary card on top
        with st.container(border=True):
            st.markdown('<span class="sb-tag sb-tag-blue">Plan Summary</span>', unsafe_allow_html=True)
            st.subheader("Your Personalized Study Plan")
            st.write(saved_plan["summary"])
            plan_tips = saved_plan.get("tips") or []
            if plan_tips:
                st.markdown("**Key Tips:**")
                for tip in plan_tips:
                    st.markdown(f"- {tip}")

        # 2. Overall completed-sessions progress bar
        all_keys = [
            f"{day_idx}_{sess_idx}"
            for day_idx, day in enumerate(saved_plan.get("days", []))
            for sess_idx, _ in enumerate(day.get("sessions", []))
        ]
        total_sessions = len(all_keys)
        completed_sessions = sum(1 for k in all_keys if done_map.get(k, False))
        plan_pct = round((completed_sessions / total_sessions) * 100) if total_sessions else 0

        st.markdown(
            f"""
            <div class="sb-progress-wrap">
                <div class="sb-progress-label">
                    <span>Completed Sessions</span>
                    <span>{completed_sessions} / {total_sessions} ({plan_pct}%)</span>
                </div>
                <div class="sb-progress-track">
                    <div class="sb-progress-fill" style="width: {plan_pct}%;"></div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        # 3. Action buttons: Regenerate, Download PDF, Edit inputs, Clear plan
        btn_col1, btn_col2, btn_col3, btn_col4 = st.columns(4)
        with btn_col1:
            if st.button("Regenerate plan", type="primary", key="plan_regen_btn"):
                try:
                    with st.spinner("Regenerating your study plan..."):
                        new_plan = generate_study_plan(plan_inputs)
                    st.session_state["study_plan"] = new_plan
                    st.session_state["study_plan_done"] = {}
                    st.session_state.pop("study_plan_pdf", None)
                    st.rerun()
                except AIBusyError as err:
                    st.error(str(err))
                except Exception as err:
                    print(f"[StudyBuddy] Study Planner regenerate error: {err}", flush=True)
                    st.error(AI_BUSY_MESSAGE)
        with btn_col2:
            if "study_plan_pdf" not in st.session_state:
                st.session_state["study_plan_pdf"] = build_study_plan_pdf(
                    saved_plan,
                    academic_level=plan_inputs.get("academic_level", ""),
                    difficulty=plan_inputs.get("level", ""),
                    exam_date=plan_inputs.get("exam_date", ""),
                )
            st.download_button(
                label="Download plan as PDF",
                data=st.session_state["study_plan_pdf"],
                file_name="StudyBuddy_Study_Plan.pdf",
                mime="application/pdf",
                key="plan_pdf_download",
            )
        with btn_col3:
            if st.button("Edit inputs", key="plan_edit_btn"):
                st.session_state["study_plan_editing"] = True
                st.rerun()
        with btn_col4:
            if st.button("Clear plan", key="plan_clear_btn"):
                st.session_state.pop("study_plan", None)
                st.session_state.pop("study_plan_done", None)
                st.session_state.pop("study_plan_pdf", None)
                st.session_state["study_plan_editing"] = False
                st.rerun()

        # 4. Day-by-day cards with session checkboxes and colored activity tags
        tag_class_map = {
            "Learn": "sb-tag-blue",
            "Practice": "sb-tag-green",
            "Revise": "sb-tag-orange",
            "Quiz": "sb-tag-purple",
        }
        for day_idx, day in enumerate(saved_plan.get("days", [])):
            raw_date = day.get("date", "")
            try:
                parsed_d = datetime.date.fromisoformat(raw_date)
                date_heading = parsed_d.strftime("%A, %b %d, %Y")
            except ValueError:
                date_heading = raw_date

            with st.container(border=True):
                st.subheader(date_heading)
                for sess_idx, sess in enumerate(day.get("sessions", [])):
                    sess_key = f"{day_idx}_{sess_idx}"
                    act = sess.get("activity", "Learn")
                    tag_cls = tag_class_map.get(act, "sb-tag-blue")

                    chk_col, info_col = st.columns([0.1, 0.9])
                    with chk_col:
                        checked = st.checkbox(
                            f"Done {sess_key}",
                            value=done_map.get(sess_key, False),
                            key=f"plan_chk_{sess_key}",
                            label_visibility="collapsed",
                        )
                        done_map[sess_key] = checked
                    with info_col:
                        time_safe = html.escape(str(sess.get("time", "")))
                        subj_safe = html.escape(str(sess.get("subject", "")))
                        topic_safe = html.escape(str(sess.get("topic", "")))
                        tip_safe = html.escape(str(sess.get("tip", "")))
                        dur_min = int(sess.get("duration_min", 45))
                        act_safe = html.escape(act)
                        tip_html = f'<div class="sb-plan-tip">{tip_safe}</div>' if tip_safe else ""
                        st.markdown(
                            f"""
                            <div class="sb-plan-session">
                                <div class="sb-plan-session-meta">
                                    <span class="sb-tag {tag_cls}" style="margin-bottom:0;">{act_safe}</span>
                                    <span class="sb-plan-time">{time_safe}</span>
                                    <span class="sb-plan-duration">{dur_min} min</span>
                                </div>
                                <div class="sb-plan-title">{subj_safe}: {topic_safe}</div>
                                {tip_html}
                            </div>
                            """,
                            unsafe_allow_html=True,
                        )

        st.markdown(
            '<div class="sb-disclaimer">This plan is a suggestion made by AI. Adjust it to your own schedule.</div>',
            unsafe_allow_html=True,
        )
    else:
        prior_inputs = st.session_state.get("study_plan_inputs") or {}
        last_learn = st.session_state.get("last_inputs") or {}

        default_weak = prior_inputs.get("weak_topics")
        if default_weak is None:
            quiz_history = st.session_state.get("quiz_history", [])
            topic_scores: dict[str, list[int]] = {}
            for entry in quiz_history:
                topic_scores.setdefault(entry["topic"], []).append(entry["score"])
            weak_list = [
                t for t, sc in topic_scores.items() if (sum(sc) / len(sc)) < 80
            ]
            default_weak = ", ".join(weak_list)

        default_subjects = "\n".join(prior_inputs.get("subjects", []))
        today = datetime.date.today()
        default_exam_date = today + datetime.timedelta(days=7)
        if prior_inputs.get("exam_date"):
            try:
                parsed_prior = datetime.date.fromisoformat(prior_inputs["exam_date"])
                if parsed_prior > today:
                    default_exam_date = parsed_prior
            except ValueError:
                pass

        academic_options = ["Grades 6–8", "Grades 9–10", "Grades 11–12"]
        default_acad = prior_inputs.get("academic_level") or last_learn.get("academic_level") or "Grades 11–12"
        acad_idx = academic_options.index(default_acad) if default_acad in academic_options else 2

        diff_options = ["Easy", "Medium", "Hard"]
        default_diff = prior_inputs.get("level") or last_learn.get("level") or "Medium"
        if default_diff not in diff_options:
            default_diff = "Medium"

        time_options = ["Morning", "Afternoon", "Evening", "Night"]
        default_time = prior_inputs.get("preferred_time", "Evening")
        time_idx = time_options.index(default_time) if default_time in time_options else 2

        with st.container(border=True):
            st.markdown('<span class="sb-tag sb-tag-blue">Study Planner</span>', unsafe_allow_html=True)
            st.subheader("Build Your Study Schedule")

            subjects_raw = st.text_area(
                "Subjects or topics to study (one per line)",
                value=default_subjects,
                placeholder="Physics - Electrostatics\nChemistry - Chemical Equilibrium\nMaths - Integration",
                height=110,
                key="plan_subjects_input",
            )

            col_date, col_pref = st.columns(2)
            with col_date:
                exam_date_val = st.date_input(
                    "Exam or target date",
                    value=default_exam_date,
                    key="plan_exam_date",
                )
            with col_pref:
                preferred_time = st.selectbox(
                    "Preferred study time",
                    options=time_options,
                    index=time_idx,
                    key="plan_pref_time",
                )

            col_wkday, col_wkend = st.columns(2)
            with col_wkday:
                weekday_hours = st.slider(
                    "Hours available on weekdays",
                    min_value=1,
                    max_value=8,
                    value=int(prior_inputs.get("weekday_hours", 2)),
                    key="plan_weekday_hours",
                )
            with col_wkend:
                weekend_hours = st.slider(
                    "Hours available on weekends",
                    min_value=1,
                    max_value=8,
                    value=int(prior_inputs.get("weekend_hours", 4)),
                    key="plan_weekend_hours",
                )

            col_acad, col_diff = st.columns(2)
            with col_acad:
                plan_academic_level = st.selectbox(
                    "Academic Level",
                    options=academic_options,
                    index=acad_idx,
                    key="plan_academic_level",
                )
            with col_diff:
                plan_difficulty = (
                    st.segmented_control(
                        "Difficulty Level",
                        options=diff_options,
                        default=default_diff,
                        key="plan_difficulty",
                    )
                    or default_diff
                )

            weak_topics_val = st.text_input(
                "Weak topics (optional)",
                value=default_weak,
                placeholder="e.g., Integration by Parts, Chemical Kinetics",
                key="plan_weak_topics",
            )
            notes_val = st.text_input(
                "Notes (optional)",
                value=prior_inputs.get("notes", ""),
                placeholder="e.g., I find maths hard, or I have tuition on Mondays",
                key="plan_notes",
            )

            act_col1, act_col2 = st.columns([2, 1])
            with act_col1:
                create_clicked = st.button("Create my study plan", type="primary", key="create_plan_btn")
            with act_col2:
                if saved_plan and is_editing:
                    if st.button("Cancel", key="cancel_plan_edit_btn"):
                        st.session_state["study_plan_editing"] = False
                        st.rerun()

            if create_clicked:
                subjects_list = [line.strip() for line in subjects_raw.splitlines() if line.strip()]
                days_diff = (exam_date_val - today).days

                if not subjects_list:
                    st.error("Please enter at least one subject or topic to study.")
                elif days_diff <= 0:
                    st.error("Exam or target date must be in the future.")
                elif days_diff > 30:
                    st.error("The study plan can be at most 30 days. Please pick a closer target date.")
                else:
                    new_inputs = {
                        "subjects": subjects_list,
                        "exam_date": exam_date_val.isoformat(),
                        "weekday_hours": weekday_hours,
                        "weekend_hours": weekend_hours,
                        "preferred_time": preferred_time,
                        "academic_level": plan_academic_level,
                        "level": plan_difficulty,
                        "weak_topics": weak_topics_val.strip(),
                        "notes": notes_val.strip(),
                    }
                    try:
                        with st.spinner("Creating your personalized study plan..."):
                            plan_result = generate_study_plan(new_inputs)
                        st.session_state["study_plan_inputs"] = new_inputs
                        st.session_state["study_plan"] = plan_result
                        st.session_state["study_plan_done"] = {}
                        st.session_state["study_plan_editing"] = False
                        st.session_state.pop("study_plan_pdf", None)
                        st.rerun()
                    except AIBusyError as err:
                        st.error(str(err))
                    except Exception as err:
                        print(f"[StudyBuddy] Study Planner error: {err}", flush=True)
                        st.error(AI_BUSY_MESSAGE)

# ==============================================================================
# PAGE 6: PROGRESS
# ==============================================================================
elif active_page == "Progress":
    quiz_history = st.session_state.get("quiz_history", [])

    if not quiz_history:
        with st.container(border=True):
            st.markdown('<span class="sb-tag sb-tag-purple">Learning Progress</span>', unsafe_allow_html=True)
            st.markdown(
                """
                <div class="sb-empty-state">
                    <div class="sb-empty-icon">📈</div>
                    <div>No quiz results yet. Complete a quiz in <strong>Practice</strong> to unlock your progress charts!</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            if st.button("Go to Practice", type="primary", key="progress_go_practice"):
                st.session_state["active_page"] = "Practice"
                st.rerun()
    else:
        scores = [entry["score"] for entry in quiz_history]
        avg_acc = round(sum(scores) / len(scores))
        best_acc = max(scores)

        p_col1, p_col2, p_col3 = st.columns(3)
        with p_col1:
            st.metric("Quizzes Completed", len(quiz_history))
        with p_col2:
            st.metric("Average Score", f"{avg_acc}%")
        with p_col3:
            st.metric("Best Score", f"{best_acc}%")

        # Aggregate accuracy per topic
        topic_totals: dict[str, list[int]] = {}
        for entry in quiz_history:
            topic_totals.setdefault(entry["topic"], []).append(entry["score"])

        topic_rows = []
        for t_name, t_scores in topic_totals.items():
            t_avg = round(sum(t_scores) / len(t_scores))
            status = "Weak" if t_avg < 60 else ("OK" if t_avg < 80 else "Strong")
            topic_rows.append({"Topic": t_name, "Accuracy %": t_avg, "Status": status})

        df_scores = pd.DataFrame(
            [{"Attempt": f"Quiz {e['attempt']} ({e['time']})", "Score (%)": e["score"]} for e in quiz_history]
        )
        df_topics = pd.DataFrame(topic_rows)

        chart_col1, chart_col2 = st.columns(2)
        with chart_col1:
            with st.container(border=True):
                st.markdown('<span class="sb-tag sb-tag-blue">Trend</span>', unsafe_allow_html=True)
                st.subheader("Quiz Scores Over Time")
                st.line_chart(df_scores.set_index("Attempt")["Score (%)"], color="#7AA7FF")

        with chart_col2:
            with st.container(border=True):
                st.markdown('<span class="sb-tag sb-tag-purple">By Topic</span>', unsafe_allow_html=True)
                st.subheader("Accuracy per Topic")
                st.bar_chart(df_topics.set_index("Topic")["Accuracy %"], color="#8BA8FF")

        with st.container(border=True):
            st.markdown('<span class="sb-tag sb-tag-blue">Performance Table</span>', unsafe_allow_html=True)
            st.subheader("Topic Breakdown")
            st.dataframe(df_topics, use_container_width=True, hide_index=True)

        # Study Tips card based on the weakest topic
        weakest = min(topic_rows, key=lambda r: r["Accuracy %"])
        weak_topic = weakest["Topic"]
        weak_acc = weakest["Accuracy %"]
        with st.container(border=True):
            st.markdown('<span class="sb-tag sb-tag-orange">Study Tips</span>', unsafe_allow_html=True)
            st.subheader(f"Focus Next on: {weak_topic} ({weak_acc}%)")
            st.markdown(
                f"- **Review Core Formulas & Definitions:** Re-read the **Summary** and **Key Terms & Formulas** pills for **{weak_topic}** before retrying.\n"
                f"- **Step Down Difficulty First:** Generate an **Easy** or **Medium** set on **{weak_topic}** to rebuild confidence on foundational concepts.\n"
                f"- **Practice Written Explanations:** Try **Written Questions** or the **Chapter Summary PDF** for **{weak_topic}** to catch subtle misconceptions."
            )

# ==============================================================================
# PAGE 7: TIPS (Personalised to the student's session activity)
# ==============================================================================
elif active_page == "Tips":
    activity = collect_student_activity(st.session_state)

    if not has_student_activity(activity):
        with st.container(border=True):
            st.markdown('<span class="sb-tag sb-tag-orange">Personalised Tips</span>', unsafe_allow_html=True)
            st.markdown(
                """
                <div class="sb-empty-state">
                    <div class="sb-empty-icon">💡</div>
                    <div>Ask a doubt in AI Chat, generate study material in Learn or take a quiz in Practice, and I will create personalised tips for you.</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            e_col1, e_col2, e_col3 = st.columns(3)
            with e_col1:
                if st.button("Go to AI Chat", type="primary", key="tips_empty_chat"):
                    st.session_state["active_page"] = "AI Chat"
                    st.rerun()
            with e_col2:
                if st.button("Go to Learn", key="tips_empty_learn"):
                    st.session_state["active_page"] = "Learn"
                    st.rerun()
            with e_col3:
                if st.button("Go to Practice", key="tips_empty_practice"):
                    st.session_state["active_page"] = "Practice"
                    st.rerun()
    else:
        activity_sig = json.dumps(activity, sort_keys=True)
        needs_fetch = (
            "personal_tips" not in st.session_state
            or st.session_state.get("personal_tips_sig") != activity_sig
            or st.session_state.pop("personal_tips_force_refresh", False)
        )

        if needs_fetch:
            try:
                with st.spinner("Creating personalised tips from your study activity..."):
                    tips_data = generate_personal_tips(
                        activity,
                        refresh_nonce=st.session_state.get("personal_tips_nonce", 0),
                    )
                st.session_state["personal_tips"] = tips_data
                st.session_state["personal_tips_sig"] = activity_sig
                st.session_state["personal_tips_error"] = False
            except Exception as err:
                print(f"[StudyBuddy] Personal Tips error: {err}", flush=True)
                st.session_state["personal_tips_error"] = True

        tips_data = st.session_state.get("personal_tips")
        if st.session_state.get("personal_tips_error") and not tips_data:
            recent_topic = ""
            if activity.get("learn_topics"):
                recent_topic = activity["learn_topics"][-1].get("topic", "")
            elif activity.get("lowest_accuracy_topics"):
                recent_topic = activity["lowest_accuracy_topics"][0].get("topic", "")
            elif activity.get("planner_subjects"):
                recent_topic = activity["planner_subjects"][0]
            topic_phrase = recent_topic or "your recent topic"

            with st.container(border=True):
                st.markdown('<span class="sb-tag sb-tag-orange">Quick Fallback Tips</span>', unsafe_allow_html=True)
                st.subheader(f"Study Suggestions for {topic_phrase}")
                st.markdown(
                    f"- **Revisit core ideas in {topic_phrase}:** Write down the 3 main definitions or formulas from memory, then check your notes for anything you missed.\n"
                    f"- **Fix one mistake at a time in {topic_phrase}:** Look back at any question you found tricky and trace the exact step where your reasoning changed.\n"
                    f"- **Test yourself briefly on {topic_phrase}:** Try 5 quick questions in Practice or ask StudyBuddy AI Chat to explain one confusing step simply."
                )
                if st.button("Retry", type="primary", key="tips_retry_btn"):
                    st.session_state["personal_tips_nonce"] = st.session_state.get("personal_tips_nonce", 0) + 1
                    st.session_state["personal_tips_force_refresh"] = True
                    st.rerun()
        elif tips_data:
            # Focus topic card at the top + Refresh tips button
            with st.container(border=True):
                f_col1, f_col2 = st.columns([3, 1])
                with f_col1:
                    st.markdown('<span class="sb-tag sb-tag-blue">Focus Topic</span>', unsafe_allow_html=True)
                    st.subheader(tips_data["focus_topic"])
                with f_col2:
                    if st.button("Refresh tips", key="refresh_tips_btn"):
                        st.session_state["personal_tips_nonce"] = st.session_state.get("personal_tips_nonce", 0) + 1
                        st.session_state["personal_tips_force_refresh"] = True
                        st.rerun()

            topic_pill_classes = ("sb-tag-blue", "sb-tag-green", "sb-tag-purple", "sb-tag-orange")
            for idx, item in enumerate(tips_data.get("tips", [])):
                pill_cls = topic_pill_classes[idx % len(topic_pill_classes)]
                topic_safe = html.escape(str(item.get("topic", "")))
                title_safe = html.escape(str(item.get("title", "")))
                tip_safe = html.escape(str(item.get("tip", "")))
                example_safe = html.escape(str(item.get("example", "")))
                tech_safe = html.escape(str(item.get("technique", "Revision")))

                with st.container(border=True):
                    st.markdown(
                        f'<div style="display:flex; flex-wrap:wrap; justify-content:space-between; align-items:center; gap:0.4rem; margin-bottom:0.45rem;">'
                        f'<span class="sb-tag {pill_cls}" style="margin-bottom:0;">{topic_safe}</span>'
                        f'<span class="sb-plan-duration">{tech_safe}</span>'
                        f"</div>",
                        unsafe_allow_html=True,
                    )
                    st.markdown(f"**{title_safe}**")
                    st.write(tip_safe)
                    if example_safe:
                        st.caption(f"Example: {example_safe}")

# Disclaimer at the bottom
if active_page == "Tips":
    st.markdown(
        '<div class="sb-disclaimer">AI can make mistakes. Check important facts with your textbook.</div>',
        unsafe_allow_html=True,
    )
elif active_page not in ("AI Chat", "Study Planner"):
    st.markdown(
        '<div class="sb-disclaimer">AI-generated content may contain errors. Verify key concepts and formulas against your course materials.</div>',
        unsafe_allow_html=True,
    )
