# NoticeSaathi demo run-through (about 2 minutes 30 seconds)

## Before recording

- Run the app locally with Ollama already started and the configured model downloaded.
- Prepare one non-confidential college or scholarship notice PDF. If OCR is installed, a scanned PDF can also be used. Otherwise use a text-based PDF or the clearly labelled fictional sample notice built into the app.
- Check that the notice has a few explicit dates and at least one student action.
- Use a fresh local database if you want the library to look empty at the beginning.

## Demo sequence

### 0:00–0:20 | The problem

"Students receive notices in long PDFs, often with important dates, eligibility conditions, fees, and document requirements buried in paragraphs. Missing one instruction can mean missing an opportunity."

### 0:20–0:45 | Upload and extract

- Open **Analyze a notice**.
- Upload the prepared PDF, or load the built-in fictional sample notice.
- Show the page count, extracted character count, and page-marked text preview.
- Point out that the source notice remains the reference.

### 0:45–1:15 | Explain and find dates

- Click **Explain this notice**.
- Show the plain-language explanation.
- Scroll to **Dates found in the document** and show the evidence sentence next to a detected date.
- Explain that date detection is a review aid, not a replacement for checking the original.

### 1:15–1:45 | Ask a grounded question

- Open **Ask NoticeSaathi**.
- Ask a specific question whose answer is clearly present in the sample notice, such as the application deadline or required document.
- Point out the page marker in the answer.
- If the answer is absent, demonstrate that the assistant should say it is not specified.

### 1:45–2:15 | Turn information into action

- Open **My action list**.
- Click **Draft action items from this notice**.
- Review the generated items and their evidence. AI-drafted items need an exact quote on a real page; unsupported suggestions are skipped, and a due date is kept only when the quote identifies that date as the action's deadline.
- Mark one task complete and add one manual task with a due date.

### 2:15–2:30 | Persistence and close

- Open **Notice library** and show the saved notice.
- Return to **Overview** and show the task progress.
- Close with: "NoticeSaathi turns a notice into understandable information and a trackable next step, using local AI."

## Honest demo notes

- The default build runs AI locally through Ollama; a cloud-hosted Streamlit page cannot reach Ollama on a student's laptop.
- Scanned PDFs require the optional OCR packages and the separate Tesseract application; verify OCR text against the original.
- Always verify dates and requirements against the original notice.
