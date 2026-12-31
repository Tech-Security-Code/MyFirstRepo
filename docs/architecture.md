# Architecture

~~~mermaid
flowchart LR
  Browser --> FastAPI
  Android --> HTTPS --> FastAPI
  Windows --> Uvicorn --> FastAPI
  FastAPI --> Session
  Session --> Tenant
  Tenant --> SQLAlchemy --> Database
  Tenant --> LocalTools
  Tenant --> Forecast
  FastAPI -->|explicit question only| Provider
~~~

~~~mermaid
erDiagram
  ORGANIZATION ||--o{ USER : owns
  USER ||--o{ SESSION : holds
  USER ||--|| USER_ROLE : assigned
  ROLE ||--o{ USER_ROLE : grants
  ROLE ||--o{ PERMISSION : contains
  EMPLOYEE ||--o{ ATTENDANCE : records
  EMPLOYEE ||--o{ SALARY : receives
  CUSTOMER ||--o{ ORDER : places
  ORDER ||--|{ ITEM : contains
  PRODUCT ||--o{ ITEM : sold
  PRODUCT ||--o{ MOVEMENT : tracks
  ORDER ||--|| INVOICE : issues
  ORDER ||--o{ PAYMENT : collects
  ORDER ||--o| REFUND : reverses
  USER ||--o{ CONVERSATION : owns
  CONVERSATION ||--o{ MESSAGE : stores
~~~

## API usage

POST /api/auth/login with email, password, optional otp and remember. Keep the HTTP-only session cookie. GET /api/me returns csrf. Send it as X-CSRF with subsequent mutations. Same-origin JSON and multipart requests only. GET /api/data/products lists available products. POST /api/data/customers accepts a name and optional contact fields. POST /api/stock/1 takes a signed integer delta and reason. POST /api/orders takes JSON such as

~~~json
{"customer":1,"request_id":"b1b371bd-a1da-48d7-9192-4d3566db7061","items":[{"product":1,"qty":2}],"paid":"0","discount":"0","method":"Cash"}
~~~

Generate a fresh UUID for each independent sale. Use the same UUID for retrying that sale. GET /api/invoice/1 returns a PDF. GET /api/dashboard?start=2026-01-01&end=2026-01-31 returns period aggregates. POST /api/train/sales fits a model. Inspect /docs for remaining endpoints. HTTP 401 indicates missing authentication, 403 permission denial, 409 conflicting state, and 422 invalid input.

## AI configuration

Leave PROVIDER=local for keyword tools without provider calls. For general questions set PROVIDER=gemini with GEMINI_API_KEY and GEMINI_MODEL for a model available to your account, or PROVIDER=ollama with OLLAMA_MODEL served on the backend loopback port 11434. Restart after changing environment variables. Opt in per question with External. Only unmatched, opted-in text is forwarded. The model has no database credentials or command interpreter. Never paste secrets or private business records into general questions.

## Resume project description

**Nexora AI — Python full-stack business management portfolio project.** Designed a FastAPI and SQLAlchemy application with organization-scoped authorization, transactional inventory and billing, PDF and spreadsheet exports, a permission-aware business assistant, and time-ordered sales forecasting with baseline comparisons. Authored Pytest scenarios and automated build definitions for Windows and Android. Describe deployment and test outcomes only after independently verifying them.
