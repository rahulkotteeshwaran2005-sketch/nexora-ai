# NEXORA AI — Ultimate Demo Build

A fresh, integrated multi-role NEXORA AI demonstration application. It includes the violet human/robot fingertip hero artwork with animated bloom, three role-based portals, a FastAPI backend, SQLite, JWT login, company-scoped document access, PDF extraction, document-grounded chat retrieval, a safe calculator agent, and audit events.

## Included demo accounts

| Portal | Email | Password |
|---|---|---|
| Super Admin | `admin@nexora.ai` | `Nexora@Admin2026` |
| Company Admin | `company@nexora.ai` | `Nexora@Company2026` |
| Employee | `employee@nexora.ai` | `Nexora@Employee2026` |

These are **development demo credentials only**. Change them and the signing secret before deploying anywhere public. Do not reuse these passwords in real systems.

## Windows quick start (VS Code)

1. Extract this ZIP to a new folder and open that folder in VS Code.
2. Open Terminal → New Terminal.
3. Run:

   ```powershell
   cd backend
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```

4. In a second VS Code Explorer action, copy the root `.env.example` to `.env`. Change `SECRET_KEY` to a long random value. (The application also starts with a generated development fallback secret, but a stable `.env` secret is recommended.)
5. Start the server from the `backend` directory:

   ```powershell
   uvicorn app.main:app --reload
   ```

6. Open `http://127.0.0.1:8000`.
7. Choose **Demo access**, then click **Use account** for any of the three portals. The portal selector on Sign in also validates the selected role.

API documentation: `http://127.0.0.1:8000/docs`

## Role and data boundaries

- **Super Admin:** platform-wide demo visibility, account overview, audit visibility, and platform-level document administration.
- **Company Admin:** manages official documents for the demo company, sees users in that company, and sees that company's audit activity.
- **Employee:** can use chat and read authorized company documents. Cannot upload, replace or delete official company documents.
- Documents are scoped by `company_id`; API routes enforce role restrictions server-side. Hiding a button is not the security control.
- The included onboarding PDF is automatically indexed as official company knowledge when the database is first created.

## What is implemented vs. not yet implemented

Implemented and smoke-testable: three seeded roles, JWT login, role validation, company-scoped document list/chat, admin-only PDF upload/delete, bundled PDF ingestion, keyword-based document retrieval, safe calculator agent, and audit events.

This is a **local portfolio/demo build, not production-ready SaaS**. It does not yet implement a real multi-company onboarding workflow, employee invitations/password resets, department-level ACLs, document version approval workflow, vector embeddings, LangChain/LangGraph, MCP, external Gemini answer generation, cloud deployment, or enterprise observability. The UI clearly labels the current chat as keyword-based retrieval. Do not present those future capabilities as already implemented.

## Security notes

- Do not commit `.env` or database files.
- Change the demo passwords and `SECRET_KEY` before any public deployment.
- Use HTTPS, managed secrets, rate limiting, secure password reset, migrations, backups, file malware scanning, and a proper production database before real company use.
- PDF upload is restricted to administrators in the backend. Employees receive read-only document access.
