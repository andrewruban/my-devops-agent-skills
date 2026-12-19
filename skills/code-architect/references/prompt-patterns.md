# Prompt Patterns Reference

## Stack-Specific Considerations

### Frontend (React/Next.js/Vue)
- Specify component type: server vs client component
- State management approach (local state, context, store)
- Styling method (CSS modules, Tailwind, styled-components)
- Data fetching strategy (SSR, CSR, ISR)
- Accessibility requirements (ARIA, keyboard nav)

### Backend (Node.js/Python/Go)
- API style: REST, GraphQL, gRPC
- Authentication: JWT, session, OAuth
- Database access pattern: ORM, query builder, raw SQL
- Error handling: error codes, HTTP status mapping
- Logging and observability requirements

### Database
- Migration tool and format
- Indexing strategy for queries
- Constraints and relationships
- Seed data requirements
- Rollback strategy

## Common Architecture Patterns

### Service Layer Pattern
When to prescribe: business logic shared across multiple routes/controllers.
```
Controller → Service → Repository → Database
```

### Repository Pattern
When to prescribe: need to abstract data access, multiple data sources possible.

### CQRS (Command Query Responsibility Segregation)
When to prescribe: read and write models differ significantly.

### Event-Driven
When to prescribe: decoupled modules, async processing, audit trails.

## Security Checklist by Task Type

### API Endpoint
- [ ] Input validation (zod/joi/pydantic schema)
- [ ] Authentication middleware
- [ ] Authorization check (role/permission)
- [ ] Rate limiting
- [ ] Request size limits
- [ ] SQL injection prevention (parameterized queries)
- [ ] Response data filtering (no sensitive fields leaked)

### Frontend Form
- [ ] Client-side validation (UX only, not security)
- [ ] Server-side validation (actual security boundary)
- [ ] CSRF protection
- [ ] XSS prevention (sanitize rendered user content)
- [ ] File upload restrictions (type, size)

### Database Migration
- [ ] Backward-compatible changes (no breaking existing queries)
- [ ] Data migration plan for existing records
- [ ] Index impact on write performance
- [ ] Rollback tested

## Edge Case Categories

Always consider these categories when filling Section 6:

1. **Empty state** — no data, first-time user
2. **Boundary values** — 0, 1, MAX_INT, empty string, null
3. **Concurrent access** — race conditions, optimistic locking
4. **Network failures** — timeout, retry, partial failure
5. **Permission boundaries** — unauthorized access attempts
6. **Data format** — unicode, special characters, very long strings
7. **Pagination** — first page, last page, out-of-range page
8. **Idempotency** — duplicate submissions, replay attacks
