# NEXORA AI
**Manage Smarter. Predict Better. Grow Faster.**

Intelligent Business Management & Automation System. Development release. Read [status](docs/status.md) before use with real data.

## Hosted edition

[Website](https://nexora-ai-prashant.onrender.com) · [Windows x64 cloud installer](https://nexora-ai-prashant.onrender.com/download/Nexora-Setup.exe) · [Android online client](https://nexora-ai-prashant.onrender.com/download/Nexora.apk) · [Checksums](https://nexora-ai-prashant.onrender.com/download/SHA256SUMS.txt)

These clients use the same online database. The Windows installer is unsigned and uses WebView2 or the system browser. The Android build uses a test certificate. Keep the private first-owner link out of the repository. After initial login save a recovery code from Settings. If email is not configured the owner can confirm a new employee’s identity in Settings → Users and issue a 10-minute code.

## Windows quick start for local development

Extract the source archive into a writable folder. Install 64-bit Python 3.12 with python on PATH. Open Start.cmd. First setup needs internet for PyPI and npm. No Gemini key, Node.js, SMTP credentials or external database is required for local business queries. The desktop launcher opens a private first-run form in your browser. Create your owner account there. If you close the form before saving, restart the launcher. Keep the console open during use. Restart from the same directory. The database is private/nexora.db.

The Windows build packages the runtime and application in Nexora-Setup.exe. The installer uses a per-user directory, with data stored separately under %LOCALAPPDATA%/NexoraAI/data. The installer is unsigned. Source ZIPs do not contain the installer.

## Manual setup in PowerShell

~~~powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m scripts.assets
python -m alembic upgrade head
python -m scripts.create_admin
python -m uvicorn app.main:app --reload
~~~

Open http://127.0.0.1:8000 and http://127.0.0.1:8000/docs. Use the exact host because origin checks protect POST requests. Use Ctrl+C to stop. If script execution is disabled, use .\.venv\Scripts\python.exe directly instead of activation. Never run the admin creation command on a shared instance for an existing organization. It creates a new organization and a separate owner.

## First sale

1. Use Settings to configure the tax rate, timezone and ISO currency. Currency changes affect display only. Share the invite code privately with employees. Without SMTP, retrieve development verification codes only from private/development-mail on the server. Remove those files after testing.
2. Add a product in Inventory and use Stock ± with a positive opening quantity. Optionally create suppliers and categories first. Import CSV uses name,sku,price,cost,minimum,stock.
3. Add a customer. In Sales choose New order, select items and quantities, enter an absolute discount and record any collected payment. Total equals (subtotal − discount) plus tax rounded half up. Open Invoice for a PDF. Payments are manual records. Record outside refunds separately before reversing a whole order.
4. Use Finance for non-sale income and expenses. Sales tax is excluded from revenue. Current purchase costs are snapshotted when selling. Returns remove the original sale from accrual reports. Cash flow counts refunds on their posting date. Profit is a management estimate and excludes unentered expenses.
5. Reports offers period exports. The dashboard combines period results with current counts and month-to-date versus prior full month growth. Stock, customer and employee lists are snapshots.

## Optional demo and tests

~~~powershell
python -m scripts.demo
$env:DATABASE_URL='sqlite:///private/demo.db'
python -m uvicorn app.main:app
~~~

Use demo@example.org with your chosen password. Change the period to include previous months. Remove the session variable with Remove-Item Env:DATABASE_URL before restarting the primary business.

~~~powershell
python -m pytest -q
python -m pip install playwright
python -m playwright install chromium
python -m scripts.browser_test
~~~

Tests use temporary SQLite databases. Run in a fresh process. The browser test signs in and visits all views. See docs/status.md for coverage limits.

## Deployment

Copy .env.example to .env and use unique environment-specific values. For a local container run docker compose up -d --build followed by docker compose exec web python -m scripts.create_admin once migrations finish. Compose requires a version with optional env_file support. For public deployment build Dockerfile with a persistent PostgreSQL database, DATABASE_URL=postgresql+psycopg://USER:PASSWORD@HOST/DB, PRODUCTION=1, PUBLIC_ORIGIN set to the exact HTTPS origin and working SMTP settings. Configure TLS termination, request size limits, trusted proxies, secret storage and backups. Run migrations in one release job before scaling. Never put a SQLite database on ephemeral storage. A static site host cannot serve this Python application. No hosting account or live domain is included.

Android is an HTTPS client. Build with bash android/build.sh on Linux with JDK 17, Android SDK 35, build tools 35.0.0, zip and OpenSSL. Install android/build/Nexora-test.apk only after testing and checking its signature. A build with android/server.txt embeds the verified HTTPS origin. Test builds without this file prompt for the trusted server origin. Clear app storage to change it. Test signing is ephemeral. Use stable protected release signing for upgrades. The Windows build script targets a Windows runner with NuGet, Python and .NET Framework.

## Troubleshooting

- For missing packages, verify python -V and python -m pip -V point to the same environment. Rerun scripts.assets if browser libraries are missing.
- For a 403 check your role, public origin and cookie session. Reload after signing in on another tab. A 429 means wait for the rate limit or lockout window.
- If the database is empty, check the working directory and DATABASE_URL. Never delete a database to fix a migration error.
- For an unavailable provider see docs/architecture.md. For release limitations see docs/status.md.

[मराठी मार्गदर्शक](docs/Marathi.md) · [Interview practice](docs/interview.md) · [Architecture and API](docs/architecture.md)

## Optional background tasks and offline backup

The managed single-process Render deployment starts scheduling automatically. For local use run one separate python -m scripts.scheduler process with the same database settings for monthly recurring expenses and daily payment reminders. Set EMAIL_REPORTS=1 to email the owner yesterday's summary. A recurring entry generates monthly copies, including missed months. Reverse the original to stop future postings. Do not mark copies as recurring. The scheduler uses server-side environment variables.

For a single-organization local SQLite installation on Python 3.12, stop the web app and scheduler before using python -m scripts.backup save ledger.nx. Protect private/backup.key separately from encrypted archives. Losing the key prevents restoration. Use python -m scripts.backup restore ledger.nx only on the same organization, after checking the backup in a separate test environment. Enter owner credentials and confirm RESTORE. This replaces all data including authentication state, revokes sessions and writes a pre-restore snapshot. This in-memory implementation is for small databases. Use managed backups for PostgreSQL.
