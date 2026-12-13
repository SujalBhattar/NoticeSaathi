from __future__ import annotations

import csv
import hashlib
import io
import json
import re
from datetime import date

from utils.safety import escape_html_text

import streamlit as st
from dotenv import load_dotenv

load_dotenv()

from utils.ai import AIError, OLLAMA_MODEL, ask_notice_ai
from utils.database import (
    add_task, delete_task, get_notice, init_db, list_all_tasks, list_notices, list_tasks,
    save_notice, set_task_completed,
)
from utils.documents import read_pdf, validate_deadline_evidence, validate_task_evidence

st.set_page_config(
    page_title="NoticeSaathi | Student notice workspace",
    page_icon="📢",
    layout="wide",
    initial_sidebar_state="expanded",
)

init_db()

# ------------------------------- Design --------------------------------
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700;800&display=swap');
:root { --ink:#18352a; --muted:#718078; --green:#246b4b; --mint:#e9f4ed; }
html, body, [class*="css"] { font-family:'DM Sans',sans-serif; }
.stApp { background:#f5f7f4; color:var(--ink); }
[data-testid="stSidebar"] { background:#102e25; }
[data-testid="stSidebar"] * { color:#edf5ef; }
[data-testid="stSidebar"] [data-testid="stRadio"] label { padding:.3rem 0; }
.hero { padding:2rem 2.2rem; border-radius:22px; color:white;
        background:linear-gradient(115deg,#102e25 0%,#1d6044 70%,#39805c 100%);
        margin-bottom:1.4rem; }
.hero .eyebrow { color:#b8dfc5; font-size:.72rem; font-weight:800; letter-spacing:.16em; }
.hero h1 { color:white; font-size:clamp(2rem,4vw,2.8rem); font-weight:800; margin:.35rem 0; }
.hero p { color:#d8eadf; margin:0; font-size:1rem; }
.kicker { color:#397052; text-transform:uppercase; font-size:.72rem; letter-spacing:.12em; font-weight:800; }
.panel { background:white; border:1px solid #e5ebe5; border-radius:16px; padding:1rem 1.15rem; }
div.stButton > button { border-radius:10px; font-weight:650; min-height:2.65rem; }
div.stButton > button[kind="primary"] { background:#246b4b; border-color:#246b4b; }
[data-testid="stMetric"] { background:white; border:1px solid #e5ebe5; padding:1rem; border-radius:13px; }
.small-muted { color:#718078; font-size:.88rem; }
div[data-testid="stChatMessage"] { background:white; border:1px solid #e8eee8; border-radius:14px; }
hr { border-color:#e4eae4; }
</style>
""", unsafe_allow_html=True)

LANGUAGES = ["English", "Hindi", "Bengali"]
NAV = ["Overview", "Analyze a notice", "Ask NoticeSaathi", "My action list", "Notice library"]

def set_active_notice(notice_id: int):
    row = get_notice(int(notice_id))
    if row:
        st.session_state.active_notice_id = int(row["id"])
        st.session_state.chat_history = []
        st.session_state.ai_summary = ""
        st.session_state.ai_plan = ""

def current_notice():
    notice_id = st.session_state.get("active_notice_id")
    return get_notice(int(notice_id)) if notice_id else None

def open_notice_in_workspace(notice_id: int):
    set_active_notice(notice_id)
    st.session_state.nav_page = "Analyze a notice"

def ai_call(instruction: str, language: str, history=None):
    notice = current_notice()
    if not notice:
        st.warning("Upload or select a notice first.")
        return None
    try:
        with st.spinner("NoticeSaathi is reading the notice..."):
            return ask_notice_ai(notice["extracted_text"], instruction, language, history)
    except (AIError, ValueError) as exc:
        st.error(str(exc))
    except Exception as exc:
        st.error(f"Unexpected AI error: {exc}")
    return None

# ------------------------------ Sidebar --------------------------------
with st.sidebar:
    st.markdown("## 📢 NoticeSaathi")
    st.caption("Your academic notice workspace")
    st.divider()
    page = st.radio("WORKSPACE", NAV, label_visibility="collapsed", key="nav_page")
    st.divider()
    language = st.selectbox("AI response language", LANGUAGES, index=0)
    st.caption("LOCAL AI ENGINE")
    st.markdown(f"**{OLLAMA_MODEL}**")
    st.caption("Private local inference through Ollama")
    active = current_notice()
    st.divider()
    if active:
        st.success("Active notice")
        st.caption(active["filename"])
    else:
        st.info("No notice selected")

# -------------------------------- Header --------------------------------
st.markdown("""
<section class="hero">
  <div class="eyebrow">YOUR CAMPUS, MADE CLEARER</div>
  <h1>NoticeSaathi</h1>
  <p>Understand the notice. Find what matters. Keep every next step in sight.</p>
</section>
""", unsafe_allow_html=True)

# -------------------------------- Overview ------------------------------
if page == "Overview":
    st.markdown('<div class="kicker">Your workspace</div>', unsafe_allow_html=True)
    st.subheader("A calmer way to handle campus notices")
    notices = list_notices()
    selected = current_notice()
    all_tasks = list_all_tasks()
    today = date.today().isoformat()
    overdue = [task for task in all_tasks if task["due_date"] and task["due_date"] < today and not task["completed"]]
    upcoming = [task for task in all_tasks if task["due_date"] and today <= task["due_date"] <= date.fromordinal(date.today().toordinal() + 7).isoformat() and not task["completed"]]
    tasks = list_tasks(selected["id"]) if selected else []
    done = sum(int(t["completed"]) for t in tasks)
    a, b, c, d = st.columns(4)
    a.metric("Saved notices", len(notices))
    b.metric("Current notice pages", selected["page_count"] if selected else 0)
    c.metric("Action items", len(tasks))
    d.metric("Completed", f"{done}/{len(tasks)}")
    e, f = st.columns(2)
    e.metric("Overdue across library", len(overdue))
    f.metric("Due in next 7 days", len(upcoming))
    if overdue:
        st.error(f"{len(overdue)} unfinished task(s) are past their due date.")
    if upcoming:
        with st.expander("Upcoming deadlines"):
            for task in upcoming:
                title = escape_html_text(task["title"])
                filename = escape_html_text(task["filename"])
                st.markdown(f"- **{title}** · {task['due_date']}  \n  <span class='small-muted'>{filename}</span>", unsafe_allow_html=True)
    st.write("")
    left, right = st.columns([1.2, 1])
    with left:
        st.markdown("### Start here")
        st.markdown("""
        <div class="panel">
        <b>📄 Read a notice</b><br><span class="small-muted">Upload a PDF and extract its text with page markers.</span><br><br>
        <b>✨ Understand it</b><br><span class="small-muted">Get a plain-language explanation grounded in the document.</span><br><br>
        <b>🧭 Ask with context</b><br><span class="small-muted">Ask questions and see which page supports the answer.</span><br><br>
        <b>✅ Track the follow-through</b><br><span class="small-muted">Save tasks, due dates and evidence in your local workspace.</span>
        </div>
        """, unsafe_allow_html=True)
    with right:
        st.markdown("### Current notice")
        if selected:
            st.markdown(f"**{selected['filename']}**")
            st.caption(f"{selected['page_count']} pages · Added {selected['created_at'][:10]}")
            st.button("Open current notice", type="primary", use_container_width=True, on_click=open_notice_in_workspace, args=(selected["id"],))
        else:
            st.info("Your workspace is ready. Upload your first notice from **Analyze a notice**.")
        st.markdown("### Important")
        st.caption("AI can miss details. Confirm important dates, eligibility and payments against the original notice.")

# ---------------------------- Analyze notice -----------------------------
elif page == "Analyze a notice":
    st.subheader("Upload and understand a notice")
    st.write("Upload a text-based or scanned PDF from your school, college, examination board, scholarship office or event team. Files are limited to 20 MB by default; scanned pages use optional OCR.")
    uploaded = st.file_uploader("Choose a PDF notice", type=["pdf"], help="Scanned pages are OCR-processed when optional OCR support is installed.")
    if st.button("✨ Load a sample college notice", help="Adds a clearly labelled fictional sample so you can explore the workflow without uploading a file."):
        sample_text = """[Page 1]
NORTHSTAR INSTITUTE OF TECHNOLOGY
STUDENT AFFAIRS OFFICE
NOTICE: Merit Scholarship Applications 2027

Eligible undergraduate students may apply for the Northstar Merit Scholarship for the 2027 academic year.
Applicants must submit the completed application form, latest semester marksheet, and family income certificate.
The last date to submit the application is 15 January 2027.
Applications must be submitted to the Student Affairs Office.

[Page 2]
SELECTION AND CONTACT

Shortlisted applicants will be contacted by the institute after document verification.
Incomplete applications may not be considered.
For clarification, contact the Student Affairs Office during regular working hours.
The scholarship amount and final selection date are not specified in this sample notice.
"""
        digest = hashlib.sha256(sample_text.encode("utf-8")).hexdigest()
        sample_id = save_notice(digest, "DEMO - Northstar Merit Scholarship 2027 (fictional).txt", sample_text, 2)
        set_active_notice(sample_id)
        st.success("Fictional sample loaded. You can now test dates, Q&A, and action tracking.")
        st.rerun()

    if uploaded:
        raw = uploaded.getvalue()
        try:
            with st.spinner("Extracting pages and checking dates..."):
                parsed = read_pdf(raw)
                notice_id = save_notice(parsed["sha256"], uploaded.name, parsed["text"], parsed["page_count"])
            if st.session_state.get("active_notice_id") != notice_id:
                set_active_notice(notice_id)
            st.success(f"Saved {uploaded.name} to your notice library.")
            st.caption(f"{parsed['page_count']} pages · {len(parsed['text']):,} characters extracted")
        except Exception as exc:
            st.error(f"Could not process this PDF: {exc}")

    notice = current_notice()
    if notice:
        st.divider()
        x, y, z = st.columns(3)
        x.metric("Pages", notice["page_count"])
        y.metric("Characters", f"{len(notice['extracted_text']):,}")
        z.metric("Explicit dates found", len(__import__("utils.documents", fromlist=["extract_dates"]).extract_dates(notice["extracted_text"])))
        st.download_button(
            "⬇ Download extracted notice text",
            data=notice["extracted_text"],
            file_name=f"{notice['filename'].rsplit('.', 1)[0]}_extracted.txt",
            mime="text/plain",
        )
        with st.expander("Preview extracted text with page markers"):
            st.text(notice["extracted_text"][:14000])
        st.markdown("### Plain-language explanation")
        if st.button("✨ Explain this notice", type="primary", use_container_width=True):
            answer = ai_call(
                "Explain this notice for a student. Use headings: What this notice is about; Who it affects; What students need to do; Important dates and conditions; What is unclear or not specified. Cite page markers for key facts.",
                language,
            )
            if answer:
                st.session_state.ai_summary = answer
        if st.session_state.get("ai_summary"):
            st.markdown(st.session_state.ai_summary)
        st.markdown("### Dates found in the document")
        from utils.documents import extract_dates
        dates = extract_dates(notice["extracted_text"])
        if dates:
            for item in dates:
                label = "Possible deadline" if item["possibly_deadline"] else "Date mentioned"
                evidence = escape_html_text(item["evidence"])
                st.markdown(f"- **{item['date']}** · {label}  \n  <span class='small-muted'>{evidence}</span>", unsafe_allow_html=True)
        else:
            st.info("No unambiguous calendar dates were detected. Check the original notice manually.")

# ------------------------------- Q&A ------------------------------------
elif page == "Ask NoticeSaathi":
    st.subheader("Ask questions about your notice")
    notice = current_notice()
    if not notice:
        st.info("Upload a PDF in **Analyze a notice** or select one from your Notice library.")
    else:
        st.caption(f"Answering from **{notice['filename']}**. Answers should cite page markers.")
        for message in st.session_state.get("chat_history", []):
            with st.chat_message(message["role"]):
                st.markdown(message["content"])
        question = st.chat_input("Ask about deadlines, eligibility, fees, documents...")
        if question:
            st.session_state.chat_history.append({"role": "user", "content": question})
            with st.chat_message("user"):
                st.markdown(question)
            with st.chat_message("assistant"):
                answer = ai_call(
                    "Answer the student's question using only the notice. If the answer is absent, explicitly say it is not specified. Include page markers for supporting facts.\n\nQUESTION: " + question,
                    language,
                    st.session_state.chat_history[:-1],
                )
                if answer:
                    st.markdown(answer)
                    st.session_state.chat_history.append({"role": "assistant", "content": answer})

# ---------------------------- Action list -------------------------------
elif page == "My action list":
    st.subheader("Your action list")
    notice = current_notice()
    if not notice:
        st.info("Select or upload a notice before creating tasks.")
    else:
        st.caption(f"Tasks linked to **{notice['filename']}**")
        st.warning("AI suggestions are drafts. Check every task and due date against the original notice.")
        if st.button("✨ Draft action items from this notice", type="primary", use_container_width=True):
            draft_text = ai_call(
                "Extract only concrete actions a student must take. Return ONLY a JSON array. "
                "Each item must have keys: title (short action), due_date (YYYY-MM-DD only when "
                "the notice explicitly states a deadline or last date for completing that exact "
                "action, otherwise null), evidence (short exact supporting sentence and page marker). "
                "Do NOT use an exam, event, orientation, opening, publication, or announcement date "
                "as a task deadline. If the relationship between a date and the action is unclear, "
                "set due_date to null. Do not create generic advice. If there are no clear actions, "
                "return []. Do not infer dates.",
                language,
            )
            if draft_text:
                try:
                    cleaned = re.sub(r"^\s*```(?:json)?|\`\`\`\s*$", "", draft_text.strip(), flags=re.I)
                    start, end = cleaned.find("["), cleaned.rfind("]")
                    if start < 0 or end < start:
                        raise ValueError("The model did not return a JSON task list.")
                    suggestions = json.loads(cleaned[start:end + 1])
                    if not isinstance(suggestions, list):
                        raise ValueError("The model response was not a task list.")
                    saved = 0
                    rejected = 0
                    for item in suggestions[:15]:
                        if not isinstance(item, dict) or not str(item.get("title", "")).strip():
                            rejected += 1
                            continue
                        evidence_text = str(item.get("evidence", ""))[:500]
                        if not validate_task_evidence(evidence_text, notice["extracted_text"]):
                            rejected += 1
                            continue
                        due_value = item.get("due_date")
                        if not isinstance(due_value, str) or not re.fullmatch(r"\\d{4}-\\d{2}-\\d{2}", due_value):
                            due_value = None
                        elif not validate_deadline_evidence(
                            due_value, evidence_text, notice["extracted_text"]
                        ):
                            due_value = None
                        add_task(
                            notice["id"],
                            str(item["title"])[:240],
                            due_value,
                            evidence_text,
                        )
                        saved += 1
                    if saved:
                        message = f"Added {saved} suggested action item(s)."
                        if rejected:
                            message += f" Skipped {rejected} suggestion(s) without verifiable page evidence."
                        st.success(message + " Review them below.")
                        st.rerun()
                    elif rejected:
                        st.warning(
                            f"Skipped {rejected} suggestion(s) because their supporting quote "
                            "could not be verified on the cited page. You can add tasks manually."
                        )
                    else:
                        st.info("No concrete student actions were found in this notice.")
                except (ValueError, json.JSONDecodeError) as exc:
                    st.error(f"Could not safely read the suggested tasks: {exc}")
        with st.form("new_task_form", clear_on_submit=True):
            title = st.text_input("Action to complete", placeholder="e.g. Submit the scholarship application")
            has_due_date = st.checkbox("Set a due date")
            due = st.date_input("Due date", value=date.today()) if has_due_date else None
            evidence = st.text_input("Evidence / page reference (optional)", placeholder="e.g. Page 2, paragraph 3")
            submitted = st.form_submit_button("＋ Add action item", type="primary", use_container_width=True)
            if submitted:
                if title.strip():
                    add_task(notice["id"], title, due.isoformat() if isinstance(due, date) else None, evidence)
                    st.success("Action item saved.")
                    st.rerun()
                else:
                    st.warning("Enter an action before saving.")
        tasks = list_tasks(notice["id"])
        if tasks:
            csv_buffer = io.StringIO()
            writer = csv.writer(csv_buffer)
            writer.writerow(["Task", "Due date", "Completed", "Evidence"])
            for task in tasks:
                writer.writerow([task["title"], task["due_date"] or "", "Yes" if task["completed"] else "No", task["evidence"]])
            st.download_button(
                "⬇ Export action list (CSV)",
                data=csv_buffer.getvalue().encode("utf-8-sig"),
                file_name="noticesaathi_action_list.csv",
                mime="text/csv",
                use_container_width=True,
            )
        total = len(tasks)
        completed = sum(int(t["completed"]) for t in tasks)
        st.progress(completed / total if total else 0)
        st.caption(f"{completed} of {total} completed")
        if not tasks:
            st.info("No action items yet. Add them above after reviewing the notice.")
        for task in tasks:
            cols = st.columns([0.08, 0.68, 0.16, 0.08])
            checked = cols[0].checkbox("Done", value=bool(task["completed"]), key=f"task_{task['id']}", label_visibility="collapsed")
            if checked != bool(task["completed"]):
                set_task_completed(task["id"], checked)
                st.rerun()
            with cols[1]:
                st.markdown(("~~" + task["title"] + "~~") if task["completed"] else f"**{task['title']}**")
                if task["evidence"]:
                    st.caption(task["evidence"])
            cols[2].caption(task["due_date"] or "No due date")
            if cols[3].button("✕", key=f"delete_{task['id']}", help="Delete task"):
                delete_task(task["id"])
                st.rerun()

# ----------------------------- Notice library ---------------------------
elif page == "Notice library":
    st.subheader("Your saved notices")
    notices = list_notices()
    if not notices:
        st.info("Your library is empty. Upload a notice to get started.")
    else:
        for item in notices:
            with st.container(border=True):
                c1, c2, c3 = st.columns([0.62, 0.2, 0.18])
                c1.markdown(f"**{item['filename']}**")
                c1.caption(f"{item['page_count']} pages · Added {item['created_at'][:10]}")
                if st.session_state.get("active_notice_id") == item["id"]:
                    c2.success("Active")
                else:
                    c2.caption("Saved")
                c3.button("Open", key=f"open_notice_{item['id']}", use_container_width=True, on_click=open_notice_in_workspace, args=(item["id"],))

# -------------------------------- Footer --------------------------------
st.divider()
st.caption("NoticeSaathi · Streamlit · pypdf · SQLite · Ollama | Your uploaded notice text and task list stay in the local app database.")
