# TaskFlow API contracts

Version 1 uses JSON REST APIs under `/api/v1`. Local browser requests use the Vite proxy described in `LOCAL_DEVELOPMENT.md`. Every error uses the shared format below. Examples are illustrative and contain no real credentials or tokens.

## Shared error format

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Invalid request",
    "details": {"email": "Must be a valid email address"}
  }
}
```

`details` is an object with safe field-level information, or `{}` when there is nothing useful to return. Never include stack traces, SQL, hashes, signing keys, or internal connection details.

| Status | Use |
|---|---|
| 400 | Malformed JSON or malformed request syntax |
| 401 | Missing/invalid/expired authentication, or invalid login credentials |
| 404 | Resource absent or outside the caller's ownership |
| 409 | Uniqueness or other resource conflict |
| 422 | Well-formed request with invalid field values or query parameters |
| 500 | Unexpected server error, with a generic message |

## Authentication

All passwords travel only over TLS outside local development. Registration normalizes email by trimming surrounding whitespace and lowercasing it before storage and uniqueness checks. Passwords are validated and hashed with Argon2id. Passwords and password hashes are never returned.

### `POST /api/v1/auth/register`

Request:

```json
{"name":"Krishna","email":"krishna@example.com","password":"example-password"}
```

`name`: trimmed, 1–100 characters. `email`: valid email syntax, trimmed/lowercased, at most 254 characters. `password`: 12–128 characters; do not trim or silently alter it. Reject missing, unknown, wrong-type, or invalid fields with `422 VALIDATION_ERROR`. Duplicate normalized email returns `409 EMAIL_ALREADY_EXISTS`.

Success: `201 Created` (registration creates the user but does not issue a token):

```json
{"user":{"id":"a8098c1a-f86e-11da-bd1a-00112444be1e","name":"Krishna","email":"krishna@example.com","created_at":"2026-12-04T10:30:00Z","updated_at":"2026-12-04T10:30:00Z"}}
```

### `POST /api/v1/auth/login`

Request:

```json
{"email":"krishna@example.com","password":"example-password"}
```

Normalize email as for registration. Invalid credentials return `401 INVALID_CREDENTIALS` with the same message whether the email or password was wrong. Invalid request shape/fields return `422 VALIDATION_ERROR`.

Success: `200 OK`:

```json
{
  "access_token":"<signed-jwt>",
  "token_type":"Bearer",
  "expires_in":900,
  "user":{"id":"a8098c1a-f86e-11da-bd1a-00112444be1e","name":"Krishna","email":"krishna@example.com"}
}
```

The access token is valid for 900 seconds. Do not persist it in browser localStorage; keep it in memory as described in the authentication design.

### `GET /api/v1/auth/me`

Requires `Authorization: Bearer <access-token>`. The Auth Service validates its own issued token and returns `200 OK`:

```json
{"user":{"id":"a8098c1a-f86e-11da-bd1a-00112444be1e","name":"Krishna","email":"krishna@example.com","created_at":"2026-12-04T10:30:00Z","updated_at":"2026-12-04T10:30:00Z"}}
```

Missing, invalid, or expired tokens return `401 UNAUTHORIZED`. No user record or password hash is returned by any endpoint.

## Todo tasks

All task endpoints require `Authorization: Bearer <access-token>`. Todo validates the RS256 signature, `exp`, `iss`, and `aud`; it obtains the owner UUID only from the verified `sub` claim. The client cannot set ownership.

Task representation:

```json
{
  "id":"b8098c1a-f86e-11da-bd1a-00112444be1e",
  "user_id":"a8098c1a-f86e-11da-bd1a-00112444be1e",
  "title":"Prepare milestone plan",
  "description":"Review the next implementation steps",
  "status":"TODO",
  "priority":"MEDIUM",
  "due_date":"2026-12-10",
  "created_at":"2026-12-04T10:30:00Z",
  "updated_at":"2026-12-04T10:30:00Z"
}
```

`description` and `due_date` may be `null`. Timestamps are UTC ISO 8601. `title` is trimmed and must contain 1–120 characters. Status is `TODO`, `IN_PROGRESS`, or `COMPLETED`; priority is `LOW`, `MEDIUM`, or `HIGH`. Defaults are `TODO` and `MEDIUM`.

### `POST /api/v1/tasks`

Request (do not send `user_id`; unknown fields including `user_id` are rejected):

```json
{"title":"Prepare milestone plan","description":"Review the next steps","status":"TODO","priority":"HIGH","due_date":"2026-12-10"}
```

`description` is optional text or null. `due_date` is an ISO `YYYY-MM-DD` date or null. `status` and `priority` are optional and use defaults when omitted. Success: `201 Created` with the task object.

### `GET /api/v1/tasks`

Lists only the authenticated user's tasks. Query parameters:

| Parameter | Meaning |
|---|---|
| `status` | One status enum value |
| `priority` | One priority enum value |
| `q` | Case-insensitive substring search over title and description; trimmed, max 120 characters |
| `due_after` | Inclusive `YYYY-MM-DD` lower bound on non-null `due_date` |
| `due_before` | Inclusive `YYYY-MM-DD` upper bound on non-null `due_date` |
| `page` | 1-based integer; default 1, minimum 1 |
| `limit` | Integer; default 20, minimum 1, maximum 100 |
| `sort` | `created_at` (default), `updated_at`, `due_date`, `title`, `status`, or `priority` |
| `order` | `desc` (default) or `asc` |

Invalid enums, dates, ranges, integers, sort fields, or order return `422 VALIDATION_ERROR`. A `due_after` later than `due_before` is invalid. Null due dates do not match due-date filters. Stable UUID tie-breaking is used for pagination when primary sort values tie.

Success: `200 OK`:

```json
{
  "items":[{"id":"b8098c1a-f86e-11da-bd1a-00112444be1e","user_id":"a8098c1a-f86e-11da-bd1a-00112444be1e","title":"Prepare milestone plan","description":null,"status":"TODO","priority":"MEDIUM","due_date":null,"created_at":"2026-12-04T10:30:00Z","updated_at":"2026-12-04T10:30:00Z"}],
  "pagination":{"page":1,"limit":20,"total_items":1,"total_pages":1}
}
```

An empty result has `items: []`, `total_items: 0`, and `total_pages: 0`.

### `GET /api/v1/tasks/{task_id}`

`task_id` must be a UUID. Returns `200 OK` with the task. Invalid UUID returns `422 VALIDATION_ERROR`. A missing task and another user's task both return the same `404 TASK_NOT_FOUND` response.

### `PATCH /api/v1/tasks/{task_id}`

Partial update. At least one mutable field is required. Allowed fields: `title`, `description`, `status`, `priority`, `due_date`. Unknown fields (including `user_id`) are rejected. `description` and `due_date` can be set to null; title/status/priority cannot. Success: `200 OK` with the updated task. Missing/foreign task returns `404 TASK_NOT_FOUND`.

Example:

```json
{"status":"IN_PROGRESS","due_date":null}
```

### `DELETE /api/v1/tasks/{task_id}`

Deletes only a task owned by the authenticated subject. Success: `204 No Content` with no response body. Missing/foreign task returns `404 TASK_NOT_FOUND`. Invalid UUID returns `422 VALIDATION_ERROR`.

## Todo authentication errors

- Missing/malformed bearer token, invalid signature, expired token, wrong issuer/audience, or malformed required claims: `401 UNAUTHORIZED`.
- The error response does not disclose which cryptographic or claim check failed.
- Unexpected errors return generic `500 INTERNAL_ERROR`; do not expose stack traces or database details.
