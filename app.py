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
    page_title="NoticeSaathi | Your campus, made clearer",
    page_icon="📢",
    layout="wide",
    initial_sidebar_state="expanded",
)

init_db()

# ------------------------------- Design --------------------------------
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700;800&family=Manrope:wght@500;600;700;800&display=swap');
:root {
  --ink:#172b24; --muted:#718078; --forest:#173e31; --green:#247452;
  --mint:#dff2e6; --lime:#c8f169; --paper:#f6f7f2; --line:#e4e9e1;
}
html, body, [class*="css"] { font-family:'DM Sans',sans-serif; }
.stApp { background:var(--paper); color:var(--ink); }
[data-testid="stHeader"] { background:rgba(246,247,242,.88); }
[data-testid="stAppViewContainer"] > .main .block-container {
  max-width:1440px; padding-top:2.1rem; padding-bottom:4rem;
}
[data-testid="stSidebar"] {
  background:linear-gradient(180deg,#153c30 0%,#102e25 100%);
  border-right:1px solid rgba(255,255,255,.08);
}
[data-testid="stSidebar"] > div:first-child { padding:1.5rem 1rem; }
[data-testid="stSidebar"] * { color:#edf5ef; }
[data-testid="stSidebar"] [data-testid="stRadio"] > label {
  color:#9eb8aa; font-size:.68rem; font-weight:800; letter-spacing:.16em;
}
[data-testid="stSidebar"] [data-testid="stRadio"] label {
  padding:.68rem .78rem; border-radius:11px; margin:.18rem 0;
  transition:background .18s ease;
}
[data-testid="stSidebar"] [data-testid="stRadio"] label:hover { background:rgba(255,255,255,.08); }
[data-testid="stSidebar"] [data-testid="stRadio"] label:has(input:checked) {
  background:rgba(200,241,105,.15); border:1px solid rgba(200,241,105,.22);
}
[data-testid="stSidebar"] [data-testid="stSelectbox"] > label {
  color:#b8cfc1; font-size:.78rem; font-weight:700;
}
[data-testid="stSidebar"] [data-testid="stCaptionContainer"] { color:#a9c0b2; }
.hero {
  position:relative; overflow:hidden; padding:2.45rem 2.7rem; border-radius:26px;
  color:white; background:linear-gradient(112deg,#12382c 0%,#1d6044 64%,#2b8059 100%);
  margin-bottom:2rem; box-shadow:0 18px 42px rgba(20,65,47,.13);
}
.hero:after {
  content:""; position:absolute; width:330px; height:330px; right:-85px; top:-175px;
  border:1px solid rgba(224,255,231,.22); border-radius:50%;
  box-shadow:0 0 0 32px rgba(224,255,231,.035),0 0 0 68px rgba(224,255,231,.025);
}
.hero .eyebrow { color:#c8f169; font-size:.69rem; font-weight:800; letter-spacing:.2em; }
.hero h1 { color:white; font-family:Manrope,sans-serif; font-size:clamp(2.2rem,4vw,3.2rem); font-weight:800; letter-spacing:-.055em; margin:.45rem 0 .35rem; }
.hero p { color:#d6e9dc; margin:0; font-size:1rem; max-width:640px; line-height:1.65; }
.kicker { color:#397052; text-transform:uppercase; font-size:.68rem; letter-spacing:.16em; font-weight:800; margin-bottom:.35rem; }
h1,h2,h3 { font-family:Manrope,'DM Sans',sans-serif; letter-spacing:-.035em; color:var(--ink); }
h2 { font-size:1.65rem !important; font-weight:800 !important; }
h3 { font-size:1.15rem !important; font-weight:800 !important; }
p, li { line-height:1.65; }
.panel {
  background:white; border:1px solid var(--line); border-radius:18px;
  padding:1.25rem 1.35rem; box-shadow:0 5px 18px rgba(29,55,40,.035);
}
div[data-testid="stMetric"] {
  background:#fff; border:1px solid var(--line); border-radius:17px;
  padding:1.05rem 1.15rem; box-shadow:0 5px 18px rgba(29,55,40,.035);
}
div[data-testid="stMetric"] label { color:#718078; font-size:.76rem; font-weight:700; }
div[data-testid="stMetric"] [data-testid="stMetricValue"] {
  color:var(--forest); font-family:Manrope,sans-serif; font-size:1.9rem; font-weight:800;
}
div.stButton > button, div.stDownloadButton > button, div[data-testid="stFormSubmitButton"] button {
  border-radius:11px; font-weight:750; min-height:2.75rem; border:1px solid #dce5dc;
  transition:transform .16s ease, box-shadow .16s ease, background .16s ease;
}
div.stButton > button:hover, div.stDownloadButton > button:hover {
  transform:translateY(-1px); box-shadow:0 7px 18px rgba(25,74,49,.10);
  border-color:#8eb89c;
}
div.stButton > button[kind="primary"], div[data-testid="stFormSubmitButton"] button[kind="primary"] {
  background:#1e6748; border-color:#1e6748; color:white;
}
div.stButton > button[kind="primary"]:hover { background:#174f38; border-color:#174f38; }
[data-testid="stFileUploader"] {
  background:#fff; border:1.5px dashed #a9c8b1; border-radius:18px; padding:.6rem;
}
[data-testid="stFileUploader"] section { background:#f7fbf7; border-radius:13px; }
[data-testid="stExpander"] {
  border:1px solid var(--line); border-radius:14px; background:white;
}
[data-testid="stChatMessage"] {
  background:white; border:1px solid var(--line); border-radius:16px; padding:.8rem 1rem;
}
[data-testid="stTextInput"] input, [data-testid="stDateInput"] input,
[data-testid="stSelectbox"] > div, [data-testid="stTextArea"] textarea {
  border-radius:10px;
}
[data-testid="stProgressBar"] > div > div { background:#2d8057; }
.small-muted { color:#718078; font-size:.84rem; }
hr { border-color:#e4eae4; margin:1.4rem 0; }
footer { visibility:hidden; }
@media (max-width: 800px) {
  [data-testid="stAppViewContainer"] > .main .block-container { padding:1rem 1rem 3rem; }
  .hero { padding:1.7rem; border-radius:20px; }
}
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
    st.markdown("""
    <div style="display:flex;align-items:center;gap:11px;margin:.2rem 0 .45rem">
      <div style="width:38px;height:38px;border-radius:12px;background:#c8f169;color:#173e31;
                  display:grid;place-items:center;font-size:20px;font-weight:900">N</div>
      <div>
        <div style="font-family:Manrope,sans-serif;font-size:1.18rem;font-weight:800;letter-spacing:-.04em;color:#fff">NoticeSaathi</div>
        <div style="font-size:.68rem;letter-spacing:.08em;color:#b6cdbd">CAMPUS NOTICE WORKSPACE</div>
      </div>
    </div>
    """, unsafe_allow_html=True)
    st.caption("A little less chaos. A lot more clarity.")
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
  <div class="eyebrow">YOUR CAMPUS, MADE CLEARER &nbsp;·&nbsp; PRIVATE BY DESIGN</div>
  <h1>Less notice chaos.<br>More clear next steps.</h1>
  <p>One calm workspace for campus PDFs, grounded answers, important dates and the actions that follow.</p>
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
                        if not isinstance(due_value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", due_value):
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
