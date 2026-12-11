# Deployment notes

## Recommended hackathon demo setup

For the most reliable live demonstration, run the Streamlit app and Ollama on the same laptop. This is the supported default configuration and avoids relying on an external model endpoint during the demo.

## Local run

Follow the Windows steps in the main README. Before presenting:
- Download the configured Ollama model in advance.
- Start Ollama before opening the app.
- Test the prepared notice and all four demo flows.
- Keep a copy of the sample fictional notice as a fallback.
- Do not rely on venue Wi-Fi for local inference.

## Public web hosting

A hosted Streamlit app cannot reach Ollama at `localhost` on a student's laptop. Setting `OLLAMA_BASE_URL` on a hosted app only works if that address is reachable from the hosting environment.

A public deployment therefore needs one of these architectures:
1. Host the Streamlit app and Ollama service inside the same controlled private environment; or
2. Host the Streamlit app separately and connect it to a separately hosted inference gateway with authentication, rate limits, and network restrictions.

Do not expose an unauthenticated Ollama port directly to the public internet. Do not put private access tokens in source code or commit them to GitHub.

## Streamlit Community Cloud

The repository is structured as a Streamlit app and has a requirements file. The UI can be deployed there, but AI features will not work with the default laptop-local Ollama URL. Configure a secure, reachable inference endpoint before claiming the hosted AI experience is live.

## Pre-demo checklist

- [ ] App opens from a clean environment.
- [ ] Ollama model is available and responds.
- [ ] A text-based PDF uploads successfully.
- [ ] Explanation cites source page markers.
- [ ] Q&A says when an answer is not specified.
- [ ] Date evidence is checked against the PDF.
- [ ] Suggested tasks are reviewed before being accepted.
- [ ] Tasks survive an app restart.
- [ ] CSV export opens correctly.
- [ ] Demo recording is under three minutes.
- [ ] Public repository and deployment URL are accessible.
