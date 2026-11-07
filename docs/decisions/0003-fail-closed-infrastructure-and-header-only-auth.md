# ADR-0003: Fail closed on infrastructure; tokens only in the Authorization header

- **Status:** Accepted
- **Date:** 2026-11-06
- **Related:** P0-06, P0-07, P0-08; review findings R-15, R-16, R-17, R-19

## Context

Several paths degraded silently. A failed Supabase upload wrote the deed to the container's local disk, which Render wipes on restart. An empty `DATABASE_URL` meant a throwaway SQLite file. A missing document was served as a blank fake PDF. Database initialisation errors were logged and ignored. Production ran in debug mode because the deploy set `ENVIRONMENT` while the code read `APP_ENV`. Separately, login tokens travelled in `?token=` query strings, which end up in server logs, browser history and referrer headers.

## Decision

**Fail closed**
- `APP_ENV` is the setting; `ENVIRONMENT` is accepted as an alias. `DEBUG` defaults to `false` and is forced to `false` when `APP_ENV=production`.
- In production the app refuses to start without a PostgreSQL `DATABASE_URL`, and refuses to start if the database cannot be initialised.
- If Supabase storage is configured, an upload either succeeds there or the request fails with HTTP 503. Nothing is written locally and no document row is created.
- Local-disk storage is allowed only in development, with a warning.
- A document whose file is missing returns HTTP 404, never a placeholder.
- No real project URL is hardcoded as a default.

**Tokens**
- The API accepts credentials only from `Authorization: Bearer …`. The `token` query parameter is removed.
- The frontend fetches PDFs and documents with the header and shows them through `blob:` URLs.
- Confirmation and recovery links are never logged. The registration response includes the confirmation link only when `APP_ENV=development`.

## Consequences

- Misconfiguration now shows up at deploy time instead of as lost documents weeks later.
- Developers must set `DATABASE_URL` (or leave it empty for local SQLite) and `SUPABASE_URL` in `backend/.env`.
- Opening a document in a new tab now uses a `blob:` URL created in the page rather than a direct API link.

## Alternatives considered

- **Short-lived signed URLs for documents.** Good later (Phase 3) for large files and caching. Not needed to remove the token from URLs now.
- **Keep local fallback but alert.** Rejected: the data is still lost when the container restarts.
