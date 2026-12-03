# Frontend & TypeScript PR Review Checklist (.md)


## TypeScript Safety & API Contract Boundaries
- [ ] **No escape hatches**: Zero `any`, `@ts-ignore`, or unsafe `as Type` assertions; use `unknown` + type narrowing or `@ts-expect-error` with an explanatory comment and tracking ticket.
- [ ] **Runtime boundary validation**: External inputs (API payloads, URL params, `localStorage`, `postMessage`, form data) are parsed with schema validators (e.g., Zod, Valibot) before entering typed application logic.
- [ ] **Discriminated unions over optionals**: Mutually exclusive UI/request states use tagged unions (`{ status: 'success'; data: T } | { status: 'error'; error: Error }`) instead of loose boolean/optional property bags.
- [ ] **Exhaustive narrowing**: `switch` statements and union handlers enforce completeness via `never` exhaustiveness checks.
- [ ] **Strict nullability**: No non-null assertions (`!`) unless an invariant is proven immediately above; optional chaining (`?.`) and nullish coalescing (`??`) handle `0`/`""` intentionally vs. `||`.
- [ ] **Contract alignment**: Request/response types derive from shared schemas (OpenAPI, GraphQL Codegen, tRPC) rather than hand-duplicated interfaces that can drift from the backend.
- [ ] **Immutability at boundaries**: Props, state snapshots, and shared constants use `readonly` / `ReadonlyArray` / `as const` to prevent accidental mutation and unintended type widening.
- [ ] **Explicit public signatures**: Exported functions, custom hooks, and component prop interfaces have explicit parameter and return types; generic constraints are as narrow as practical.

## React State, Effects & Rendering Performance
- [ ] **No derived state in `useEffect`**: Values computable from props or existing state are calculated directly during render rather than synchronized via `useState` + `useEffect`.
- [ ] **Effects strictly for external sync**: `useEffect` only synchronizes with external systems (DOM, subscriptions, timers, imperative SDKs), never for user-event logic or data transformation.
- [ ] **Cleanups & race-condition safety**: Subscriptions, listeners, and timers clean up on unmount; in-flight `fetch` calls use `AbortController` or ignore stale responses when dependencies change.
- [ ] **Sound hook dependencies**: `react-hooks/exhaustive-deps` is satisfied without suppression; callbacks/objects are stabilized (`useCallback`/`useMemo`) only when passed to memoized children or effect dependencies.
- [ ] **State colocation**: High-frequency state (inputs, hover, scroll, animations) lives as close to the leaf consumer as possible rather than in root layouts or global stores.
- [ ] **Context render hygiene**: Context providers memoize `value` objects and split rapidly changing state from stable dispatch/action callbacks to avoid subtree re-render storms.
- [ ] **Stable reconciliation**: List items use stable, unique IDs for `key` (never array indices for sortable/filterable/mutable lists); components are never defined inside another component's render body.
- [ ] **Server state & virtualization**: Remote data uses dedicated caching (TanStack Query, SWR) with proper query keys and invalidation; large lists/tables (>100 rows) are virtualized and heavy transforms are profiled before memoizing.

## Accessibility (a11y) & Keyboard Navigation
- [ ] **Semantic HTML first**: Interactive elements use native `<button>`, `<a>`, `<input>`, and landmarks (`<main>`, `<nav>`, `<header>`); no clickable `<div>`/`<span>` without `role`, `tabIndex={0}`, and `Enter`/`Space` handlers.
- [ ] **Heading & landmark hierarchy**: Views maintain a single `<h1>` and sequential heading levels (`h1` -> `h2` -> `h3`) without skipping levels for visual sizing.
- [ ] **Form labeling & errors**: Every control has a programmatic label (`<label htmlFor>`, `aria-label`, or `aria-labelledby`), descriptive error linking (`aria-describedby`, `aria-invalid`), and clear validation feedback.
- [ ] **Full keyboard operability**: Tab order follows visual flow, `:focus-visible` outlines remain clearly visible (never `outline: none` without a high-contrast replacement), and `Escape` dismisses overlays.
- [ ] **Focus management**: Modals/drawers trap focus while open and return focus to the trigger on close; route transitions and destructive deletions move focus predictably.
- [ ] **Accurate ARIA**: Dynamic state attributes (`aria-expanded`, `aria-controls`, `aria-selected`, `aria-current`) match actual UI state; live regions (`aria-live="polite"|"assertive"`) announce async status updates/toasts.
- [ ] **Non-text & icon accessibility**: Informative images include meaningful `alt` text (decorative images use `alt=""`); icon-only controls have accessible names via `aria-label` or visually hidden text.
- [ ] **Contrast & non-color cues**: Text and UI controls meet WCAG 2.1 AA contrast ratios (4.5:1 text, 3:1 large text/UI components); errors, statuses, and chart series never rely on color alone.

## Browser Security, XSS & Storage Hygiene
- [ ] **Zero raw HTML injection**: Avoid `dangerouslySetInnerHTML`, `innerHTML`, `outerHTML`, and `document.write`; if rich HTML is strictly required, sanitize with a strict DOMPurify allowlist config.
- [ ] **URL scheme validation**: User-supplied URLs passed to `href`, `src`, or `window.open` are validated to allow only safe protocols (`https:`, `http:`, relative paths), blocking `javascript:`, `data:`, and `vbscript:`.
- [ ] **Safe external navigation**: External links with `target="_blank"` include `rel="noopener noreferrer"` where opener isolation or referrer stripping is required.
- [ ] **No client-side secrets**: API secrets, private keys, internal tokens, and sensitive PII are absent from source code, client env vars (`VITE_*`, `NEXT_PUBLIC_*`), and `console` logs.
- [ ] **Token & storage hygiene**: Session/auth tokens reside in `HttpOnly`, `Secure`, `SameSite` cookies rather than `localStorage`/`sessionStorage`; sensitive data is not persisted unencrypted in web storage or URL query params.
- [ ] **Cross-window & iframe safety**: `postMessage` handlers verify `event.origin` against an explicit allowlist and validate payload schemas; outgoing messages specify an exact `targetOrigin` (never `'*'` for sensitive data).
- [ ] **CSP & third-party integrity**: External scripts/widgets respect Content Security Policy (no `eval`/inline script injection), use Subresource Integrity (`integrity`) where static, and apply restrictive `iframe` `sandbox` attributes.

## CSS Layout, Responsiveness & Asset Bloat
- [ ] **Content & zoom resilience**: Layouts handle long unbroken strings (`overflow-wrap: anywhere`, truncation with full-text access), empty/max-length states, and 200% browser zoom without clipping or horizontal scroll.
- [ ] **Responsive & touch ergonomics**: Breakpoints adapt cleanly across mobile, tablet, and desktop; interactive targets meet minimum sizing (44x44px preferred, >=24x24px WCAG 2.2 AA) with adequate spacing.
- [ ] **Zero layout shift (CLS)**: Images, videos, embeds, and skeleton loaders specify explicit `aspect-ratio` or `width`/`height` matching final rendered dimensions.
- [ ] **Controlled stacking contexts**: No ad-hoc `z-[9999]` overrides; overlays and sticky elements adhere to centralized z-index tokens and `isolation: isolate` where needed.
- [ ] **Performant motion**: Animations animate compositor-only properties (`transform`, `opacity`) rather than layout properties (`top`, `width`, `margin`) and respect `@media (prefers-reduced-motion: reduce)`.
- [ ] **Design system & scoping**: Styles use project design tokens/theme variables without hardcoded color/spacing magic numbers or unintended global CSS leakage.
- [ ] **Bundle & code-splitting hygiene**: Heavy dependencies (charts, editors, date/utility packages) are tree-shaken or lazy-loaded (`React.lazy`/`dynamic`); server-only modules are not pulled into client bundles.
- [ ] **Asset optimization**: Raster assets use modern compressed formats (WebP/AVIF) with `loading="lazy"` below the fold; inline SVGs are minified and properly sized.

## Error Boundaries, Loading States & Tests
- [ ] **Granular Error Boundaries**: Route segments and isolated widgets wrap failure-prone subtrees in Error Boundaries with recovery actions (retry/reset) so local failures do not crash the entire app.
- [ ] **Async & event error handling**: Rejected promises inside event handlers, timers, and effects (which Error Boundaries do not catch) are caught explicitly and reported to telemetry without exposing stack traces to users.
- [ ] **Complete async state matrix**: UI handles loading (non-jarring skeletons/spinners), empty, partial/paginated, error (with actionable retry), and optimistic-update rollback states.
- [ ] **Idempotent submissions**: Forms and mutation triggers disable/guard against double-clicks while pending and expose `aria-busy` / disabled states visually and semantically.
- [ ] **Behavior-driven component tests**: Tests query by accessible roles/labels (`getByRole`, `getByLabelText`) and assert user-visible outcomes rather than internal state, hooks, or CSS classes.
- [ ] **Realistic boundary & error mocks**: API mocks (e.g., MSW) validate contract shapes and cover 4xx/5xx responses, network failures, empty arrays, and malformed payloads.
- [ ] **Deterministic E2E coverage**: Critical user journeys (auth, primary CRUD, checkout, keyboard flows) have E2E specs using event/DOM assertions instead of arbitrary `sleep`/`waitForTimeout` delays.
- [ ] **Test suite integrity**: No committed `.skip`/`.only` directives, oversized fragile DOM snapshots, or lowered coverage gates without documented justification.
