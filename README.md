# NoticeSaathi

**Understand notices. Organize tasks. Never miss what matters.**

NoticeSaathi is a student-focused academic notice workspace. It turns institutional PDF notices into a readable source, AI-assisted explanations, document-grounded Q&A, and a persistent action list.

## What it does

- **PDF intake:** extracts selectable text from PDF notices and preserves page markers. Optional OCR recovers text from scanned pages.
- **Plain-language explanation:** uses a local Ollama model to explain purpose, audience, instructions, conditions, and missing details.
- **Grounded Q&A:** selects relevant pages from longer notices using Unicode-normalized English, Hindi, and Bengali terms, preserves original page numbers, carries recent chat context into follow-up questions, and instructs the model to cite only supplied page markers.
- **Date radar:** detects explicit calendar dates and retains the sentence that contained each date. Numeric dates are interpreted as DD/MM/YYYY for Indian notices. English, Hindi, and Bengali month names are supported.
- **Action list:** save tasks, optional due dates, evidence notes, and completion state. AI-drafted tasks are saved only when their exact supporting quote can be verified on the cited page; suggested due dates are kept only when that evidence explicitly identifies the same date as a deadline. Unsupported suggestions are skipped and explained.
- **Notice library:** stores extracted notices and tasks in a local SQLite database across app restarts.
- **Deadline dashboard:** surfaces overdue tasks and deadlines due in the next seven days across the saved library.
- **Exports:** download extracted notice text and action lists as CSV.
- **Sample experience:** load a clearly labelled fictional college notice to explore the workflow without uploading a document.
- **Languages:** English, Hindi, and Bengali AI responses.

## Stack

- Python 3.10+
- Streamlit
- pypdf
- SQLite
- Ollama local inference (default model: `qwen3.5:4b`)

## Run on Windows

1. Install [Ollama](https://ollama.com/) and fetch the model:

   ```powershell
   ollama pull qwen3.5:4b
   ```

2. Open this repository in VS Code. Optionally copy `.env.example` to `.env` and adjust the settings. In its terminal:

   ```powershell
   py -3.13 -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   # Optional: enable scanned-PDF OCR support
   .\.venv\Scripts\python.exe -m pip install -r requirements-ocr.txt
   ```

3. Make sure Ollama is running. If it is not already running, start it in a separate terminal:

   ```powershell
   ollama serve
   ```

4. For scanned PDFs, install the Tesseract OCR application and ensure `tesseract.exe` is on PATH. On Windows, see the [Tesseract installation guide](https://github.com/UB-Mannheim/tesseract/wiki). The optional Python packages above provide PDF rendering and the Python interface; the Tesseract application is installed separately. English OCR is used by default. PDF processing is limited to 20 MB and 40 scanned pages by default; adjust `NOTICE_MAX_PDF_MB` and `NOTICE_OCR_MAX_PAGES` in `.env` if your machine can handle larger documents. Set `NOTICE_OCR_LANG` to an installed language code (for example, `eng+hin`) when the matching Tesseract language data is available.

5. Run the pre-demo environment check:

   ```powershell
   .\.venv\Scripts\python.exe scripts\doctor.py
   ```

   This checks Python dependencies, SQLite read/write, and the configured Ollama model.

6. Start NoticeSaathi:

   ```powershell
   .\.venv\Scripts\python.exe -m streamlit run app.py
   ```

The app uses `http://localhost:11434` by default. Configure a different Ollama endpoint or model with environment variables:

- `OLLAMA_BASE_URL`
- `OLLAMA_MODEL`
- `NOTICE_MAX_CHARS` (default: 12000)
- `NOTICE_DB_PATH` (default: `data/noticesaathi.db`)

## Run tests

```powershell
py -3.13 -m unittest discover -s tests -v
```

## Data and privacy

Uploaded PDFs are processed by the app. Extracted notice text, filenames, and action items are stored in the local SQLite database at `data/noticesaathi.db` by default. The original PDF bytes are not stored by this application. Ollama inference is local when the default endpoint is used. Do not upload confidential documents to an endpoint you do not control.

## Current limitations

- **Scanned PDFs:** optional OCR uses PyMuPDF and Tesseract. Install `requirements-ocr.txt` plus the separate Tesseract application. OCR quality depends on scan clarity and installed language data; always verify recovered text and deadlines against the original.
- **Long documents:** page-level retrieval selects relevant pages for focused questions using English, Hindi, and Bengali script-aware tokens, with rare terms weighted more strongly; broad explanations use representative pages. Very long or unusually formatted notices can still require manual review.
- **Date detection:** dates are surfaced with their original sentence, but this is a detection aid, not a legal or administrative interpretation. Check the notice itself, especially when formats are unclear.
- **AI reliability:** the model can still make mistakes. Verify deadlines, eligibility, fees, and required documents against the original notice.
- **Public hosting:** a cloud app cannot call Ollama running on a student's laptop through `localhost`. A public deployment needs a separately reachable inference service with appropriate access controls. Never expose an unauthenticated Ollama server to the public internet.

## Project status

Hackathon build. Local persistence, PDF extraction, page-level retrieval, date detection, local AI, Q&A, evidence-checked action drafting, task tracking, deadline overview, and exports are implemented. GitHub Actions runs compile checks and unit tests on Python 3.11 and 3.13, plus a real scanned-PDF OCR integration test. Complete a live test with the target laptop, Ollama model, and a real non-confidential notice before presenting.

## Hackathon materials

- [Timed demo script](docs/DEMO_SCRIPT.md)
- [10-slide pitch deck outline](docs/PITCH_DECK_OUTLINE.md)
- [Deployment notes](docs/DEPLOYMENT.md)
