# NoticeSaathi

**Understand notices. Organize tasks. Never miss what matters.**

NoticeSaathi turns institutional PDF notices into clear explanations, actionable checklists, and a document-grounded Q&A experience.

## Features

- Upload and extract text from PDF notices.
- Generate simple explanations with a local Ollama model.
- Ask questions about the uploaded notice.
- Generate an action plan covering tasks, deadlines, documents, fees, and intended audience.
- Choose English, Hindi, or Bengali for AI responses.
- Download extracted text and generated action plans.

## Tech stack

- Python 3.13+
- Streamlit
- pypdf
- Ollama (local inference; default model: `qwen3.5:4b`)

## Run locally

1. Install [Ollama](https://ollama.com/) and download the model:

   ```bash
   ollama pull qwen3.5:4b
   ```

2. Create and activate a virtual environment:

   ```powershell
   py -3.13 -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

3. Install dependencies:

   ```powershell
   python -m pip install -r requirements.txt
   ```

4. Start Ollama, then run:

   ```powershell
   python -m streamlit run app.py
   ```

The app expects Ollama at `http://localhost:11434`. You can override this with the `OLLAMA_BASE_URL` environment variable.

## Important limitations

- Text-based PDFs are supported. Scanned PDFs need OCR, which is not included yet.
- AI answers are limited to the extracted text that fits the configured context window. Very long notices may need chunking.
- Always verify important dates, fees, and requirements against the original notice.
- The default local Ollama setup is intended for local demos. A public deployment needs a separately configured inference service; a cloud-hosted app cannot access your laptop's localhost Ollama server.

## Project status

Early hackathon prototype. Features and reliability are actively being developed.
