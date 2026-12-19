# Example: Backend API Endpoint Prompt

## User request
"Add an endpoint for user profile update"

## Generated prompt

```markdown
## 1. Context
Next.js 14 App Router project with TypeScript. PostgreSQL via Prisma ORM.
Auth handled by NextAuth with JWT strategy. Existing user model in `prisma/schema.prisma`.
API routes follow REST conventions in `app/api/` directory.

## 2. Task
Create a PATCH endpoint for updating the authenticated user's profile.

## 3. Requirements
1. Accept partial updates for: displayName, bio, avatarUrl, timezone
2. Validate all input fields with zod schema
3. Return updated user profile (without sensitive fields)
4. Only allow users to update their own profile
5. Return appropriate HTTP status codes for all outcomes

## 4. Technical Design
- **Endpoint:** `PATCH /api/users/me`
- **Request body (partial):**
  ```ts
  {
    displayName?: string   // 2-50 chars
    bio?: string           // max 500 chars
    avatarUrl?: string     // valid URL
    timezone?: string      // valid IANA timezone
  }
  ```
- **Response:** `200 OK` with `{ id, email, displayName, bio, avatarUrl, timezone, updatedAt }`
- **Auth:** Extract userId from JWT session

## 5. Architecture Decisions
- Use route handler in `app/api/users/me/route.ts`
- Zod schema in `lib/validations/user.ts`
- Prisma update query — no service layer needed for this scope
- Do NOT create a generic user service — keep it simple

## 6. Edge Cases & Error Handling
- Empty body → 400 "At least one field required"
- Invalid timezone string → 400 with field-level error
- avatarUrl not a valid URL → 400 with field-level error
- No auth session → 401 Unauthorized
- User not found (deleted account) → 404
- Database error → 500 with generic message (log details server-side)

## 7. Security
- Validate JWT session before any DB access
- No `id` or `email` in updatable fields — prevent privilege escalation
- Sanitize `bio` field (strip HTML tags)
- Rate limit: 10 requests per minute per user
- Do not expose internal error details in response

## 8. Testing Strategy
- **Unit tests** (`__tests__/api/users/me.test.ts`):
  - Valid partial update → 200 with updated fields
  - Empty body → 400
  - Invalid field values (bad URL, long bio) → 400 with field errors
  - No auth session → 401
  - User not found → 404
- **Mock:** Prisma client, NextAuth `getServerSession`
- **Test real:** Zod validation logic (no mocking)
- **Libraries:** vitest, next/test-utils

## 9. Observability & Logging
- `info` — successful profile update (userId, updated fields list, no values)
- `warn` — unauthorized access attempt (IP, session info)
- `error` — database failure (error message, userId, stack trace)
- Do NOT log request body (may contain PII)
- Structured JSON format: `{ level, message, userId, action, timestamp }`

## 10. Implementation Plan
1. Create zod schema in `lib/validations/user.ts`
2. Create route handler `app/api/users/me/route.ts`
3. Add auth session check
4. Validate request body with zod
5. Execute Prisma update
6. Return filtered response (exclude passwordHash, internal fields)
7. Add unit tests in `__tests__/api/users/me.test.ts`

## 11. Acceptance Criteria
- [ ] PATCH /api/users/me updates profile fields correctly
- [ ] Invalid input returns 400 with field-level errors
- [ ] Unauthenticated request returns 401
- [ ] Response never includes passwordHash or internal fields
- [ ] Empty request body returns 400
- [ ] All fields are optional (partial update works)
- [ ] Unit tests pass for all listed scenarios
- [ ] Structured logs emitted for success, auth failure, and DB error
```

## Quality Validation

| # | Check | Result |
|---|-------|--------|
| 1 | No ambiguous requirements — every requirement has one interpretation | PASS |
| 2 | Architecture decisions are explicit — AI won't guess patterns/approaches | PASS |
| 3 | Edge cases listed — not left for AI to "figure out" | PASS |
| 4 | Security addressed — auth, validation, injection prevention considered | PASS |
| 5 | File paths / module names specified where possible | PASS |
| 6 | Data models defined — schemas, types, relationships clear | PASS |
| 7 | Implementation order makes sense — dependencies come first | PASS |
| 8 | Acceptance criteria are testable — not vague ("works correctly") | PASS |
| 9 | No over-engineering — scope matches the actual task | PASS |
| 10 | Assumptions documented — anything inferred is stated explicitly | PASS |
| 11 | Testing strategy covers critical paths | PASS |
| 12 | Observability covers failure detection | PASS |
