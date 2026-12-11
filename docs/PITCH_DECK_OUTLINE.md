# NoticeSaathi | 10-slide pitch deck outline

Keep the presentation to 10 slides maximum. Use screenshots from the running app and avoid unsupported impact statistics.

## 1. Title
**NoticeSaathi**
Understand notices. Organize tasks. Never miss what matters.
A student-first academic notice assistant.

## 2. The problem
Students receive important information as PDFs, circulars, and long institutional notices. Deadlines, eligibility conditions, fees, and document requirements can be hard to locate quickly.
Use one real, non-confidential example notice as the visual.

## 3. Who feels the problem
- College and university students
- Applicants tracking scholarships, admissions, examinations, and events
- Student support cells handling repeated clarification questions

## 4. The solution
NoticeSaathi turns a notice into:
- A plain-language explanation
- Answers grounded in the source pages
- Detected dates with their evidence sentences
- A practical, editable action list

## 5. Product walkthrough
Use four screenshots:
1. Upload and extract a PDF
2. Explain the notice
3. Ask a question and show page references
4. Review tasks and upcoming deadlines

## 6. What makes it useful
- Source-first answers: the original notice remains the authority.
- Page-level retrieval: longer notices can surface relevant pages instead of blindly using only the beginning.
- Action tracking: tasks remain saved after the app restarts.
- English, Hindi, and Bengali response options.
- CSV export for follow-through.

## 7. How it works
**PDF → pypdf extraction → page-level retrieval → local Ollama model → explanation / Q&A / task draft → SQLite action tracker**

Technology: Python, Streamlit, pypdf, SQLite, Ollama, Qwen 3.5 4B.

## 8. Privacy and trust
- Local-first inference when run with the default local Ollama endpoint.
- Extracted text and action items are stored in a local SQLite database.
- The app does not store original PDF bytes.
- AI output is a helper, not an authority. Users verify important dates and conditions against the notice.

## 9. Impact and next steps
Measure during a pilot rather than inventing numbers:
- Time taken to find a deadline
- Correctness of extracted action items
- Number of missed or late tasks
- Student satisfaction and language usefulness

Roadmap: OCR for scanned notices, stronger multilingual date extraction, reminders, and authenticated hosted inference.

## 10. Closing
**From long notices to clear next steps.**
NoticeSaathi helps students understand what matters and act on it.
Include repository QR/link and live demo URL once deployment is verified.
