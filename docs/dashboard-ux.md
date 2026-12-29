# Dashboard UX and interaction guide

## Design direction

The PORCH operator dashboard uses a dark navy operations masthead, a high-contrast coral brand accent, violet/blue information surfaces and green completion states. The content canvas is deliberately calm so status, ageing and exception cues are more prominent than decoration.

The interface is built with semantic HTML, CSS design tokens and browser-native JavaScript. No frontend framework, external icon CDN or third-party browser runtime is required.

## Workspace structure

### Overview

- Total packages, arrivals awaiting notification, packages ready for collection, completed handovers and pending notification events.
- Lifecycle distribution bars and collection completion ring.
- Recent audit activity for administrator sessions.
- Quick navigation to the package register.

### Packages

- New-arrival form with required and optional fields.
- Server-side unit and status filters.
- Search within the currently loaded result page for tracking code, recipient, unit, carrier, sender or description.
- Offset pagination using the existing API limit.
- Package detail dialog with role-redacted contact fields.
- Collection history for each package.
- Admin/concierge terminal-status actions for eligible packages, requiring a reason and using the existing audit-backed API.
- Export of the currently loaded package page to CSV. Contact values are excluded and formula-leading cell content is neutralised.
- Role-aware actions: collectors can complete a notified handover but cannot register arrivals, acknowledge notifications or change terminal status.

Search is intentionally scoped to the current API page. It does not imply a repository-wide tracking-code search endpoint. CSV export is likewise scoped to the currently loaded and locally filtered page; it is not a bulk export API.

### Notifications

- Pending outbox events for administrators and concierges.
- Failed event list and retry action for administrators.
- Manual retry calls the existing audited API endpoint; it does not bypass delivery policy.
- The display caps each list at 12 newest items, and indicates when the failed list has more entries.

## Interaction and accessibility

- A secure session is established by a successful API request. The key remains in JavaScript memory and is never written to local storage.
- The dashboard detects admin, concierge and collector capabilities through the existing authorization boundaries.
- The collector view hides overview and notification administration and removes intake/acknowledgement actions.
- The theme toggle stores only the visual preference.
- The workspace synchronises every 45 seconds while visible and supports manual refresh.
- Slash focuses package search. R refreshes when focus is outside editable fields.
- Tabs, dialogs, labels, status messages and action buttons have semantic roles and focus styles.
- Reduced-motion settings are respected.

## Installable app and offline behaviour

The web manifest enables browser installation where PWA installation is supported. The service worker caches the HTML shell and static assets only. It deliberately bypasses API and health paths, does not cache non-GET requests, and provides a connection notice when offline.

The offline page does not show resident data, package records or stale dashboard metrics. Protected operations require a live server connection.

## Responsive behaviour

The layout adapts across wide desktops, tablet widths and narrow mobile screens. The metric cards collapse from five columns to two, package forms and filter controls stack, data tables retain horizontal scrolling, and the navigation actions wrap without hiding the connection state.

## Verification

The dashboard test suite verifies the presence of all three workspaces, package/detail/collection dialogs, UI controls, static assets, manifest metadata, protected-path service-worker exclusions and the API paths used by the client. CI checks browser JavaScript syntax and runs the Python test/coverage matrix.
