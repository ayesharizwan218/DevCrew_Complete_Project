# Dev Crew: A Multi-Agent AI Framework for Automated SDLC
Final Year Project, Riphah College of Computing.
Team: Hina Javed, Zainab Arshad, Ayesha Rizwan, Malyaka Waseem. Supervisor: Anjum Ali. Co-supervisor: Amina Gulam Rasool.

## Problem and solution
Managing requirements, design, development and QA separately takes time and causes inconsistencies. A Main Orchestrator passes approved work between four agents: Requirements & Planning, Design / Architect, Development, and QA & Delivery. It supports the SDLC; it does not produce production-ready software.

## Screens
Landing, Sign in, Dashboard, New project, Orchestrator, Requirements, Architect, Development, QA, Deliverables, Technology stack.

## Run on Windows (Python 3.10+)
    py -m venv .venv
    .venv\Scripts\activate
    pip install -r requirements.txt
    copy .env.example .env
    uvicorn backend.main:app --reload
Open http://127.0.0.1:8000 (FastAPI serves the frontend). API docs: /docs. Tests: `python -m pytest`

## Deploy to Vercel
The Vercel entrypoint and runtime dependencies are configured in `pyproject.toml`. Set the Vercel project Root Directory to `DevCrew` and configure the required environment variables in the Vercel project settings.

## Configuration (.env)
- AI: set LLM_API_KEY and LLM_MODEL. OpenAI is the default. For another OpenAI-compatible service (such as Gemini's compatibility endpoint), change LLM_BASE_URL.
- Firebase Authentication: create a Firebase project, enable Email/Password in Authentication, and register a web app. Set FIREBASE_WEB_API_KEY, FIREBASE_AUTH_DOMAIN, FIREBASE_PROJECT_ID and FIREBASE_APP_ID from its web config. Add `localhost` and the deployed hostname to Authentication's authorized domains. Create a Firestore database and set FIREBASE_CREDENTIALS_JSON to the service-account JSON in Vercel (or FIREBASE_CREDENTIALS to its file path locally). Never commit the service-account key. The web API key is public configuration; the service-account key is private. The server verifies Firebase ID tokens and each user can access only their own projects. Without these settings, project APIs remain locked.
- Firestore stores documents in the `projects` collection, with outputs and versions inside each project. The local JSON store is for development only; serverless deployments need Firestore for persistent project data.
- Existing projects without an `owner_uid` are not visible to authenticated users; migrate them by assigning them to the intended account.
- n8n (optional): import n8n/workflow-export.json. In n8n's environment set N8N_SECRET, LLM_API_KEY, LLM_MODEL, LLM_BASE_URL, and allow env access (N8N_BLOCK_ENV_ACCESS_IN_NODE=false). Activate it, then put its production URL and the same secret in the app's .env.

## Use
Create a project, then for each agent: Generate, edit and save, Approve. Download from Deliverables.

## Troubleshooting
- "AI is not configured": fill in .env and restart.
- "Agent call failed": check key, model name, credit and internet.

## Limitations
Authentication requires Firebase configuration. Exports are PDF, Word or Markdown; diagrams appear as Mermaid source text. Code files come from fenced blocks in the Development output (```python path=app/main.py). Code is never executed. Firestore, n8n and live AI calls have not been tested with real credentials. Diagrams need internet.

## Future work
Diagram images in exports.
