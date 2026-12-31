# Nexora AI · 50 interview questions and answers

### 1. Why FastAPI?

It combines request validation, dependency injection and OpenAPI generation.

### 2. What does Uvicorn do?

It runs the ASGI application and serves HTTP requests.

### 3. Why use synchronous handlers?

The SQLAlchemy session and many file libraries are blocking. FastAPI runs regular handlers in a worker thread.

### 4. What is dependency injection?

FastAPI supplies request-scoped services such as the database and current user.

### 5. How does Pydantic protect checkout?

It validates line counts, quantity ranges, amounts and the request UUID.

### 6. Why forbid extra cart fields?

Clients cannot submit invented prices or administrative attributes.

### 7. What is an ORM?

SQLAlchemy maps Python objects and expressions to relational rows and statements.

### 8. Why use Alembic?

Revision history makes schema upgrades repeatable.

### 9. Why keep an initial schema snapshot?

The first migration must remain stable when current models evolve.

### 10. What is the tenant boundary?

Context.query filters by the authenticated organization before object lookup.

### 11. How are horizontal access violations tested?

A second organization attempts to modify a product owned by the first.

### 12. What determines an employee role?

Server-side registration looks up Employee within the invited organization.

### 13. How is the first owner provisioned?

A trusted local command creates the organization, permissions and owner.

### 14. Why Argon2id?

Its configurable memory and time cost makes bulk password guessing expensive.

### 15. What is stored for session lookup?

The database keeps a digest of a random cookie value and an expiration time.

### 16. What does HttpOnly do?

It limits JavaScript access to the cookie. It cannot stop all actions from compromised scripts.

### 17. How does CSRF protection work?

The server checks the session-specific header token and request origin.

### 18. Why check TOTP on login?

It adds a possession factor after password verification.

### 19. How do reset codes expire?

Each token has a deadline and an attempt counter. A successful reset removes sessions.

### 20. How can sessions be revoked?

Delete the selected session or all sessions for the user.

### 21. How is a duplicate sale handled?

An organization-scoped unique request key identifies an existing order.

### 22. What prevents overselling?

A conditional database update checks the resulting stock before changing it.

### 23. Why sort product identifiers?

Consistent update order reduces deadlock risk for overlapping carts.

### 24. What is atomic checkout?

A failure cancels all order, movement, invoice and payment writes in that transaction.

### 25. Why use Decimal?

Decimal arithmetic supports explicit currency rounding without binary floating point drift.

### 26. Where is tax calculated?

The server applies the configured rate to the discounted subtotal.

### 27. Why snapshot unit cost?

Later catalog edits must not rewrite the historical cost of goods sold.

### 28. What distinguishes a payment from a sale?

A sale establishes revenue. A payment reduces the outstanding amount.

### 29. How is gross profit calculated?

Subtract snapshot cost of sold goods from sales net of discounts and excluding tax.

### 30. How does a full return work?

The order changes status once, stock returns and a refund record captures the paid amount.

### 31. What is a budget alert?

It compares unreversed monthly expense totals with the configured budget.

### 32. Why exclude reversed entries?

They remain visible for audit while leaving current totals.

### 33. How does the local assistant select tools?

A controlled list of patterns maps a question to approved Python functions.

### 34. How does Copilot enforce access?

It checks each listed right before dispatching a matched tool.

### 35. What reaches Gemini?

Only the opted-in unmatched question and language instruction are sent by this implementation.

### 36. How are document instructions treated?

Local document search extracts lines without running commands or invoking tools.

### 37. What happens during provider failure?

A handled HTTP failure produces an availability message while local tools remain usable.

### 38. Why use time-based validation?

Training only on earlier observations avoids using later values to predict earlier periods.

### 39. Why compare against a baseline?

A simple last-value forecast can outperform a fitted trend.

### 40. What does MAE measure?

Average absolute error in the same units as the observation.

### 41. How does RMSE differ?

Squaring residuals gives larger errors more weight before taking the square root.

### 42. What does Ridge regression add?

A penalty constrains the fitted slope to reduce unstable estimates.

### 43. What is the missing-month assumption?

A month without records is treated as zero. Missing imports can bias the result.

### 44. What are the clustering features?

Recency, purchase frequency and net sales value.

### 45. Why standardize before K-means?

It reduces the influence of different feature scales on Euclidean distance.

### 46. How are anomalous months flagged?

Held-out values are compared with three training standard deviations around the training mean.

### 47. Why sanitize spreadsheet text?

Untrusted leading formula characters can cause spreadsheet applications to interpret data as commands.

### 48. What does the browser smoke test verify?

It signs in, navigates through all views and checks for browser and API failures.

### 49. What does the Android package contain?

A WebView client restricted to a configured HTTPS origin, with file selection and download support.

### 50. What needs work before deployment?

Validate tests, sign builds, review permissions, lock dependencies, configure TLS and rehearse backup restoration.
