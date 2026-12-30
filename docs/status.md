# Implementation and verification

Render built and published the FastAPI site with a separate Neon PostgreSQL database. The December 2026 build ran 28 Pytest cases and a Playwright Chromium pass covering all 11 pages and selected workflows. Subsequent builds include more checks. The Windows cloud installer and Android client are packaged during Docker builds. No Windows desktop or Android device installation test, comprehensive security review or production load test has been completed. Verify deployment status and checksums before use.

| Area | Supplied | Limits |
|---|---|---|
| Access | Invitations, Argon2, expiring cookies, OTP, TOTP, reset, RBAC, revocation | Saved password recovery codes require an intact authenticator if 2FA is enabled, no distributed limiter |
| Overview | Period totals, stock, six charts, refresh, CSV/PDF/Excel/print | No live push channel or generated executive narrative |
| Copilot | Eleven local tools, Hindi/Marathi keyword support, opt-in provider, chat storage, speech output | No streaming, rich Markdown, voice input or full multilingual dialogue. Document search returns matching lines. No semantic QA |
| People | Departments, staff, salaries, leave, check-in/out, images | HR enters attendance. No self-service mapping. Salary PDF shows gross only |
| Inventory | Movements, SKU, image, barcode, import, valuation | No costing layers, one current purchase cost |
| CRM | Contacts, spending, dues, loyalty points and history | Segmentation available from analytics |
| Sales | Server totals, deduplication key, payments, invoices and full reversals | No partial item returns, payment gateway or statutory invoice compliance |
| Finance | Entries, edits, reversal, budget limits, cash flow | Hosted recurrences catch up after sleep. Local installs use the separate scheduler. Annual periods can be reviewed separately |
| Analytics | Ridge and baseline, MAE/RMSE, demand, K-means, outliers | Needs history. Model selection uses the displayed validation period. No independent final test set |
| Reports | Downloads, in-app alerts and read state | Daily owner email requires the scheduler. PDF uses Latin fonts. XLSX exports text cells |
| Settings | Company, tax, timezone, language preference, profile, roles and sessions | No logo, avatar, custom permission editor or web database restore. Offline single-organization SQLite restore available. Provider set on server |
| Packaging | Build scripts, launchers, workflow and Docker | Android requires reachable HTTPS backend. No free hosting guarantee |

## Release checklist

- [ ] Run tests under supported Python, SQLite and PostgreSQL. Verify migrations, transaction races and error paths. Review all access rules against the intended staff policy. Employees with customer and sales rights can view organization-wide CRM and order information.
- [ ] Use a secret manager, verified SMTP, encrypted storage, encrypted TOTP seeds, secure backups and tested restoration. Restrict access to local launchers and owner provisioning. Configure shared rate limits and trusted client IP handling. Add robust throttles for recovery mail.
- [ ] Review upload parsing in a resource-limited worker. Add malware scanning, provider data policies, retention rules and independent security testing. Never put real secrets in prompts. Do not expose the API docs on unrestricted production networks.
- [ ] Lock dependencies, run pip-audit and validate npm integrity, SDK signatures and licenses. Test all UI workflows, exports, translations, mobile permissions and accessibility. Validate backend money precision with a qualified accountant before real use.
- [ ] Validate HTTPS, monitoring, external backups, downtime recovery, email delivery and stable code signing. Pagination is browser-side and queries should be bounded for large datasets.
