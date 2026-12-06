# Security Architecture — TaskFlow

## 1. Authentication & Token Security
- Custom `User` model using email as primary identifier and Argon2/PBKDF2 password hashing.
- Short-lived JWT access tokens (`15m` default) and rotating refresh tokens (`7d` default) with token blacklisting on logout.
- Never log passwords, secrets, or tokens.

## 2. Multi-Tenant Isolation & RBAC
- Every workspace-scoped query filters by verified `WorkspaceMember` membership for `request.user`.
- Client-supplied `workspace_id` values are never trusted without verifying active membership and role permissions.
- Role hierarchy: `Owner` > `Admin` > `Project Manager` > `Member` > `Guest`.
- Protects against IDOR by resolving objects through tenant-scoped selectors.

## 3. API & Input Hardening
- Explicit serializer fields (no `fields = "__all__"` on writable endpoints) to prevent mass assignment.
- Strict CORS origin allowlists (`CORS_ALLOWED_ORIGINS`).
- DRF throttling (anon & user rate limits, plus stricter limits on auth and AI endpoints).
- File upload validation (extension allowlist, MIME inspection, max file size).
- Immutable `AuditLog` entries for sensitive actions (auth, role changes, deletions, exports).
