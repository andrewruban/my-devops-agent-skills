# Example: Frontend Feature Prompt

## User request
"Analytics dashboard page with charts"

## Generated prompt

```markdown
## 1. Context
Next.js 14 App Router, TypeScript, Tailwind CSS. Using Recharts for data visualization.
Auth via NextAuth — only authenticated users with "admin" role can access this page.
Layout shell already exists in `app/(dashboard)/layout.tsx`.
API endpoints for analytics data exist at `/api/analytics/*`.

Assumptions:
- Data is pre-aggregated server-side (no client-side heavy computation)
- Page is not real-time — data refreshes on page load or manual refresh
- Mobile-responsive but charts can simplify on small screens

## 2. Task
Create an analytics dashboard page with key business metrics and interactive charts.

## 3. Requirements
1. Display 4 KPI cards at the top: Total Users, Active Users (30d), Revenue (MTD), Conversion Rate
2. Line chart: daily active users over last 30 days
3. Bar chart: revenue by product category (current month)
4. Date range picker to filter all charts (default: last 30 days)
5. Loading skeletons while data fetches
6. Error state with retry button if API fails

## 4. Technical Design
- **Page:** `app/(dashboard)/analytics/page.tsx` (server component for initial data)
- **Client components:**
  - `components/analytics/kpi-cards.tsx` — 4 metric cards in grid
  - `components/analytics/users-chart.tsx` — line chart with Recharts
  - `components/analytics/revenue-chart.tsx` — bar chart with Recharts
  - `components/analytics/date-range-picker.tsx` — date selector
- **Data fetching:**
  - Server-side fetch for initial load (pass as props)
  - Client-side refetch on date range change via `useSWR`
- **API calls:**
  - `GET /api/analytics/kpis?from=DATE&to=DATE`
  - `GET /api/analytics/daily-users?from=DATE&to=DATE`
  - `GET /api/analytics/revenue-by-category?from=DATE&to=DATE`

## 5. Architecture Decisions
- Server component page with client component children (not full client page)
- useSWR for client-side refetching (already in project dependencies)
- Recharts (already installed) — do NOT add a new chart library
- Tailwind grid: 4 columns on desktop, 2 on tablet, 1 on mobile
- No global state — date range passed as props/context within page

## 6. Edge Cases & Error Handling
- API returns empty data → show "No data for selected period" message
- API timeout → show error state with retry button
- Date range > 365 days → limit picker to 1 year max
- Future dates → disable in date picker
- Zero values in KPIs → display "0", not blank
- Chart with single data point → still render (no crash)

## 7. Security
- Server-side: verify admin role before fetching data
- Client-side: API routes also check role (defense in depth)
- No raw SQL or user input in analytics queries
- Sanitize date parameters before passing to API

## 8. Testing Strategy
- **Unit tests** (`__tests__/components/analytics/`):
  - `kpi-cards.test.tsx` — renders all 4 cards, handles zero values, shows skeleton
  - `date-range-picker.test.tsx` — default range, max range limit, no future dates
- **Integration tests** (`__tests__/pages/analytics.test.tsx`):
  - Page renders with mocked API data
  - Date range change triggers refetch
  - Error state renders retry button, retry calls API again
- **Mock:** API responses via MSW (Mock Service Worker)
- **Test real:** Component rendering, user interactions, date logic
- **Libraries:** vitest, @testing-library/react, MSW

## 9. Observability & Logging
- `info` — page loaded (userId, role, initial date range)
- `warn` — API returned empty data for valid date range (may indicate data pipeline issue)
- `error` — API fetch failure (endpoint, status code, date range params)
- Client-side: console.error for failed fetches (picked up by error tracking if configured)
- Track chart render time if > 2s (performance monitoring)

## 10. Implementation Plan
1. Create page file `app/(dashboard)/analytics/page.tsx` with role check
2. Create `components/analytics/kpi-cards.tsx` with skeleton loading
3. Create `components/analytics/date-range-picker.tsx`
4. Create `components/analytics/users-chart.tsx` with Recharts Line
5. Create `components/analytics/revenue-chart.tsx` with Recharts Bar
6. Wire up useSWR for client-side date range filtering
7. Add error and empty states to all components
8. Write unit tests for KPI cards and date range picker
9. Write integration test for full page with mocked API

## 11. Acceptance Criteria
- [ ] Page loads with 4 KPI cards showing real data
- [ ] Line chart renders daily active users for last 30 days
- [ ] Bar chart renders revenue by category
- [ ] Date range picker filters all charts on change
- [ ] Loading skeletons appear during data fetch
- [ ] Error state with retry button shown on API failure
- [ ] Page is responsive (4→2→1 column grid)
- [ ] Unauthenticated or non-admin users are redirected
- [ ] Unit and integration tests pass
- [ ] API failures are logged with context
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
