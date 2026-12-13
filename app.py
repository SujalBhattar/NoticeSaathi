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
    initial_sidebar_state="collapsed",
)

init_db()

# ------------------------------- Design --------------------------------
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Bodoni+Moda:ital,opsz,wght@0,6..96,500;1,6..96,500&family=DM+Mono&family=Outfit:wght@400;500;600&display=swap');
:root {
  --paper:#e9e3d6; --card:#f2eee4; --ink:#29382f; --muted:#646c61; --moss:#536d4c;
  --sage:#bcc5a4; --clay:#c58063; --butter:#e4d2ac; --blush:#ddc3b0; --line:#29382f2e;
}
html, body, [class*="css"], .stApp { font-family:'Outfit',sans-serif; }
.stApp { background:var(--paper); color:var(--ink); }
[data-testid="stHeader"] { background:transparent; }
[data-testid="stMainBlockContainer"] { max-width:100%; padding:3.5rem clamp(1rem,4vw,5rem) 4rem; position:relative; z-index:1; }
h1,h2,h3 { font-family:'Bodoni Moda',Georgia,serif !important; font-weight:500 !important; color:var(--ink); letter-spacing:-.025em; }
h2 { font-size:2.2rem !important; } h3 { font-size:1.5rem !important; }
p, li { line-height:1.7; }
.sky { position:fixed; inset:0; pointer-events:none; overflow:hidden; z-index:0; opacity:.75; }
.sky i { position:absolute; display:block; border-radius:50%; animation:drift ease-in-out infinite alternate; }
.ball.gold { background:radial-gradient(circle at 66% 28%,#fff8e6 0 4%,#ead9b4 25%,#d6c299 65%,#a89a7b); }
.ball.pink { background:radial-gradient(circle at 66% 28%,#fdeee6 0 4%,#dfc2ae 25%,#cba994 65%,#a08a7b); }
.ring { border:11px solid #c9c8ac; box-shadow:inset 2px 3px 4px #5a5d4040,2px 4px 5px #5a5d4040; }
@keyframes drift { to { transform:translate(14px,-30px) rotate(25deg); } }
.brand { font:600 1.5rem 'Outfit',sans-serif; letter-spacing:-.04em; }
.brand b { color:var(--clay); }
.hero { display:grid; grid-template-columns:1.25fr 1fr; gap:2rem; align-items:center; min-height:max(380px, calc(100vh - 290px)); border-top:1px solid var(--line); }
.hero h1 { font-size:clamp(2.6rem,5.6vw,7rem); line-height:1.02; padding:0; margin:0 0 1.2rem; }
.hero h1 em { color:var(--moss); }
.hero p { color:var(--muted); max-width:440px; margin:0; }
.stack { position:relative; height:300px; width:100%; max-width:640px; justify-self:end; }
.sheet { position:absolute; padding:1.3rem 1.5rem; box-shadow:0 20px 40px #29382f1f; font:500 1.8rem/1.2 'Bodoni Moda',Georgia,serif; }
.sheet.back { background:var(--sage); color:var(--moss); width:72%; height:220px; left:0; top:25px; transform:rotate(-6deg); }
.sheet.front { background:var(--card); width:70%; height:200px; right:0; top:115px; transform:rotate(2deg); }
.sheet em { color:var(--moss); }
.seal { position:absolute; right:-10px; bottom:-12px; width:100px; height:100px; border-radius:50%; background:var(--clay); color:#fff; display:grid; place-items:center; text-align:center; font:.75rem/1.5 'DM Mono',monospace; }
.band { display:flex; overflow:hidden; white-space:nowrap; background:var(--moss); color:var(--card); padding:.9rem 0; margin:1.5rem 0 2rem; font:.78rem 'DM Mono',monospace; text-transform:uppercase; letter-spacing:.06em; }
.band div { display:flex; flex:none; gap:2rem; padding-right:2rem; animation:roll 22s linear infinite; }
.band b { color:var(--butter); }
@keyframes roll { to { transform:translateX(-100%); } }
.steps { display:grid; gap:.7rem; }
.step { padding:1rem 1.2rem; border-radius:6px; }
.small-muted { color:#4c554a; font-size:.9rem; }
div[data-testid="stMetric"] { background:var(--card); border:1px solid var(--line); border-radius:6px; padding:1rem 1.15rem; }
[data-testid="stMetricValue"] { font-family:'Bodoni Moda',Georgia,serif; color:var(--moss); }
div.stButton > button, div.stDownloadButton > button, [data-testid="stFormSubmitButton"] button {
  border-radius:999px; min-height:2.9rem; border:1px solid var(--line); background:var(--card);
}
button[kind="primary"], button[kind="primaryFormSubmit"] { background:var(--moss) !important; border-color:var(--moss) !important; color:#fff !important; }
button[kind="primary"] p, button[kind="primaryFormSubmit"] p { color:#fff; }
button:focus-visible { outline:3px solid var(--clay); outline-offset:2px; }
[data-testid="stFileUploader"] { background:var(--card); border:1.5px dashed var(--moss); border-radius:10px; padding:.8rem; }
[data-testid="stExpander"] details, [data-testid="stChatMessage"] { background:var(--card); border:1px solid var(--line); border-radius:8px; }
[data-testid="stAlertContainer"] { background:#d9ddc6; }
[data-testid="stAlertContainer"] p { color:var(--ink); }
[data-testid="stSidebar"], [data-testid="stSidebarCollapsedControl"], [data-testid="stExpandSidebarButton"] { display:none; }
.st-key-topbar [role="radiogroup"] { justify-content:center; gap:.3rem; }
.st-key-topbar [role="radiogroup"] label { padding:.45rem .9rem; border-radius:999px; margin:0; }
.st-key-topbar [data-testid="stRadioOption"] > div > div:not([data-testid="stMarkdownContainer"]) { display:none; }
.st-key-topbar [role="radiogroup"] label:has(input:checked) { background:var(--sage); }
.st-key-topbar [role="radiogroup"] label:focus-within { outline:2px solid var(--clay); }
footer { visibility:hidden; }
@media (max-width:800px) { .hero { grid-template-columns:1fr; padding-top:1.5rem; } .stack { display:none; } .sky { opacity:.35; } }
@media (prefers-reduced-motion:reduce) { .sky i, .band div { animation:none; } }
</style>
<div class="sky" aria-hidden="true"><i class="ball gold" style="left:70vw;top:4vh;width:90px;height:90px;animation-duration:11s"></i><i class="ball pink" style="left:62vw;top:11vh;width:140px;height:140px;animation-duration:14s"></i><i class="ball gold" style="left:31vw;top:58vh;width:120px;height:120px;animation-duration:13s"></i><i class="ball pink" style="left:84vw;top:70vh;width:76px;height:76px;animation-duration:10s"></i><i class="ball gold" style="left:92vw;top:36vh;width:64px;height:64px;animation-duration:12s"></i><i class="ball pink" style="left:47vw;top:42vh;width:46px;height:46px;animation-duration:9s"></i><i class="ring" style="left:46vw;top:7vh;width:52px;height:150px;animation-duration:13s"></i><i class="ring" style="left:33vw;top:76vh;width:100px;height:66px;animation-duration:15s"></i><i class="ring" style="left:76vw;top:52vh;width:88px;height:88px;animation-duration:12s"></i><i class="ring" style="left:90vw;top:9vh;width:110px;height:46px;animation-duration:16s"></i><i class="ring" style="left:56vw;top:80vh;width:70px;height:70px;animation-duration:11s"></i></div>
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
with st.container(key="topbar"):
    brand, menu, lang = st.columns([1.2, 4, 1], vertical_alignment="center")
    brand.markdown('<div class="brand">noticesaathi<b>.</b></div>', unsafe_allow_html=True)
    page = menu.radio("Menu", NAV, horizontal=True, label_visibility="collapsed", key="nav_page")
    language = lang.selectbox("AI response language", LANGUAGES, index=0, label_visibility="collapsed", help="AI response language")
active = current_notice()
if active:
    st.caption(f"Active notice: {active['filename']}")

# -------------------------------- Header --------------------------------
if page == "Overview":
    st.markdown("""
<section class="hero">
  <div>
    <h1>Less notice chaos.<br>More <em>clear next steps.</em></h1>
    <p>Upload a campus PDF, understand it, and keep track of what you need to do.</p>
  </div>
  <div class="stack" aria-hidden="true">
    <div class="sheet back">Read once.<br>Miss nothing.</div>
    <div class="sheet front">Know what<br><em>to do next.</em></div>
    <div class="seal">DATES<br>+ TASKS</div>
  </div>
</section>
<div class="band" aria-hidden="true"><div><span>Read the notice</span><b>✳</b><span>Find the dates</span><b>✳</b><span>Ask your doubts</span><b>✳</b><span>Track your tasks</span><b>✳</b></div><div><span>Read the notice</span><b>✳</b><span>Find the dates</span><b>✳</b><span>Ask your doubts</span><b>✳</b><span>Track your tasks</span><b>✳</b></div></div>
    """, unsafe_allow_html=True)

# -------------------------------- Overview ------------------------------
if page == "Overview":
    st.subheader("Your workspace")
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
        <div class="steps">
        <div class="step" style="background:var(--sage)"><b>📄 Read a notice</b><br><span class="small-muted">Upload a PDF and extract its text with page markers.</span></div>
        <div class="step" style="background:var(--card)"><b>✨ Understand it</b><br><span class="small-muted">Get a plain-language explanation grounded in the document.</span></div>
        <div class="step" style="background:var(--butter)"><b>🧭 Ask with context</b><br><span class="small-muted">Ask questions and see which page supports the answer.</span></div>
        <div class="step" style="background:var(--blush)"><b>✅ Track the follow-through</b><br><span class="small-muted">Save tasks, due dates and evidence in your local workspace.</span></div>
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
                "Explain this notice for a student using these exact headings: What this notice is about; Who it affects; What students need to do; Documents required; Important dates and conditions; What is unclear or not specified. Under Documents required, list every explicitly named document as a separate bullet and preserve only qualifiers explicitly attached to that document in the notice. Do not infer or invent documents, formats, originals, photocopies, or acceptance rules. In particular, a request for a scanned copy does not mean an original must be presented. If the notice gives no document checklist, explicitly say that none is specified. For unclear information, list only material details genuinely absent from the notice; do not speculate about hypothetical alternatives. If no material gap is evident, say so. Keep every date linked to its correct activity and do not turn event dates into deadlines. Cite page markers for key facts.",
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
            rendered_ranges = set()
            for item in dates:
                range_start = item.get("range_start")
                range_end = item.get("range_end")
                if range_start and range_end:
                    range_key = (range_start, range_end)
                    if range_key in rendered_ranges:
                        # A range endpoint may also have its own activity
                        # (for example, prize distribution on the final day).
                        if item.get("classification") == "event_period":
                            continue
                        date_label = item["date"]
                    else:
                        rendered_ranges.add(range_key)
                        date_label = f"{range_start} to {range_end}"
                else:
                    date_label = item["date"]
                labels = {
                    "opening_date": "Registration / form opening",
                    "registration_deadline": "Registration deadline",
                    "abstract_submission_deadline": "Abstract submission deadline",
                    "equipment_deadline": "Equipment requirements deadline",
                    "submission_deadline": "Submission deadline",
                    "verification_window": "Verification window",
                    "correction_deadline": "Correction deadline",
                    "announcement_date": "Announcement",
                    "setup_date": "Setup and inspection",
                    "prize_distribution": "Prize distribution",
                    "event_period": "Event period",
                    "event_date": "Event schedule",
                    "possible_deadline": "Possible deadline",
                    "date_mention": "Date mentioned",
                }
                label = labels.get(item.get("classification"), "Date mentioned")
                evidence = escape_html_text(item["evidence"])
                st.markdown(f"- **{date_label}** · {label}  \n  <span class='small-muted'>{evidence}</span>", unsafe_allow_html=True)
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
