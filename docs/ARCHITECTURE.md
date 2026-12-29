# NEXORA AI architecture

```text
Browser
  ├── Landing / animated hero (static HTML, CSS, JS)
  ├── Super Admin portal
  ├── Company Admin portal
  └── Employee portal
          │ Bearer JWT
          ▼
      FastAPI API
       ├── Authentication and role checks
       ├── Company-scoped document service
       ├── PDF text extraction (pypdf)
       ├── Keyword-grounded retrieval chat
       ├── Safe calculator tool
       └── Audit events
          │
          ▼
       SQLite + local PDF storage
```

The current build is a single-company demonstration with a `company_id` boundary in data access. The super-admin role has platform-wide demo visibility. A production multi-tenant service needs a tenant provisioning workflow, migrations, explicit company membership, department ACLs, secure file storage, and automated isolation tests.
