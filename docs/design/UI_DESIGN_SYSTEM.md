# MarketFlow — Master UI/UX Design System

This document is the **mandatory UI/UX standard** for all React screens, components, forms, tables, modals, and navigation in the **MarketFlow (LBG Direct Mail Data Quality & Cost Optimization Platform)**.

---

## 1. Design Direction
- **Tone:** Premium enterprise SaaS — corporate, clean, minimal, information-dense yet effortless to scan.
- **Avoid:** Excessive gradients, heavy rounded cards, random colors, overuse of shadows, unnecessary animations, inconsistent button sizes, oversized headings, and generic AI-dashboard aesthetics.

---

## 2. Global Color System (Strict Palette)

| Token | Hex | Usage |
|---|---|---|
| `--color-primary` | `#174EA6` | Primary buttons, active navigation highlights, links, major interactive elements |
| `--color-secondary` | `#2563EB` | Hover states, secondary highlights, interactive indicators |
| `--color-navy` | `#142B4A` | Sidebar background, headings, strong text emphasis |
| `--color-danger` | `#DC3545` | Destructive actions, critical errors, rejected records, critical warnings |
| `--color-surface` | `#FFFFFF` | Primary card and content background |
| `--color-bg` | `#F5F7FA` | Overall application background |
| `--color-border` | `#E2E8F0` | Card borders, separators, inputs, table dividers |
| `--color-text-primary` | `#1E293B` | Primary body & heading text |
| `--color-text-secondary` | `#64748B` | Secondary labels, metadata, helper text |
| `--color-text-muted` | `#94A3B8` | Placeholders, disabled/muted text |
| `--color-success` | `#16A34A` | **ONLY** for success or approved statuses |
| `--color-warning` | `#D97706` | **ONLY** for warning states (e.g., `warn_pct` tolerance breach) |

> **Rule:** Never use red (`#DC3545`) for ordinary informational elements. Maintain WCAG AA contrast across all surfaces.

---

## 3. Typography Standard (`Inter`)
Primary font family: `'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif`

| Element | Size | Weight | Line Height |
|---|---|---|---|
| Page title (`h1`) | `24px–28px` | `600` (Semibold) | `1.25` |
| Section title (`h2`) | `18px–20px` | `600` (Semibold) | `1.3` |
| Card title (`h3`) | `15px–16px` | `600` (Semibold) | `1.4` |
| Body text | `14px` | `400` (Regular) | `1.5` |
| Table text | `13px–14px` | `400` / `500` | `1.4` |
| Secondary / helper text | `12px–13px` | `400` | `1.4` |
| Buttons | `14px` | `500` (Medium) | `1.0` |

---

## 4. 8px-Based Spacing & Layout System
- `4px` — tiny inline gaps (icon-to-label)
- `8px` — compact spacing
- `12px` — related form/card elements
- `16px` — standard component spacing
- `24px` — card internal padding and section spacing
- `32px` — major section separation
- `40px–48px` — page-level separation

**Layout Rules:** Consistent page margins, equal spacing between cards, consistent button/input heights (`38px–40px`), no overlapping or horizontal overflow.

---

## 5. Shadows & Border Radii
- **Default card shadow:** `0 1px 3px rgba(15, 23, 42, 0.06)`
- **Hover card shadow:** `0 4px 12px rgba(15, 23, 42, 0.10)`
- **Modal shadow:** `0 12px 32px rgba(15, 23, 42, 0.16)`

| Control | Radius |
|---|---|
| Small controls / badges | `6px` |
| Buttons & inputs | `8px` |
| Cards | `10px–12px` |
| Modals | `12px–16px` |

---

## 6. Transitions & Micro-Interactions
Respect `@media (prefers-reduced-motion: reduce)` across all transitions.
- Button hover: `150–200ms ease-in-out` (subtle color shift + shadow + optional `1px` lift)
- Input focus: `150ms ease-in-out` (smooth border color + `#2563EB` focus ring; `#DC3545` on error)
- Card hover: `200–250ms ease-in-out`
- Dropdown / Modal open: `150–250ms ease-in-out` (fade + slight upward entrance for modals)
- Sidebar collapse/expand: `200–250ms ease-in-out`
- Page transitions: `200–300ms ease-in-out`

---

## 7. Standardized Reusable Component Library
All pages must compose from `frontend/src/components/ui/`:
- `Button` (`primary`, `secondary`, `destructive`, `ghost`, loading & disabled states)
- `Input`, `Select`, `SearchInput`, `DatePicker`, `FileDropzone`
- `Card`, `StatCard`
- `DataTable` (light header `#F8FAFC`, subtle `#E2E8F0` separators, hover row highlight, responsive horizontal scroll) + `Pagination`
- `StatusBadge` (`COMPLETED`/`APPROVED` green, `NEEDS_REVIEW`/`WARNING` amber, `FAILED`/`REJECTED` red, `RUNNING`/`QUEUED` blue)
- `Modal`, `ConfirmDialog`, `Tooltip`, `Toast`
- `Spinner` / `Skeleton`, `EmptyState`, `ErrorState`

---

## 8. Navigation & 10-Screen Structure
- **Left Sidebar (`#142B4A` Dark Navy):** Grouped navigation with `#174EA6`/`#2563EB` active indicator; collapses cleanly on tablet/mobile.
- **Top Header (`#FFFFFF` with `#E2E8F0` bottom border):** Branding, breadcrumbs/page context, environment badge (`dev`/`qa`/`prod`), notifications bell, user role & profile menu.
- **10 Screens:**
  1. Login
  2. Dashboard & Partner Trends *(Module 8)*
  3. Manual Upload & Layout Mapper *(Module 1)*
  4. Run Detail, Waterfall & Downloads *(Modules 6, 7)*
  5. Record Lineage Explorer *(Module 11)*
  6. Approvals Queue — Maker-Checker *(Module 9)*
  7. Suppression Lists & Exclusions *(Module 5)*
  8. Rules, Tolerances & Sandbox *(Modules 6, 12)*
  9. Partners, Layouts & Run Calendar *(Modules 1, 10, 12)*
  10. Admin, Reference Data, Audit Log & Operations *(Modules 9, 11, 12)*

---

## 9. Strict Implementation Rules
1. Centralize all tokens in `frontend/src/styles/tokens.css` before building pages.
2. Never duplicate styling rules across pages.
3. Preserve all backend API contracts, RBAC, PII masking, and validation behavior—never replace real API calls with static mock data.
4. Every screen change must pass `npm run build` (TypeScript + Vite check) with zero console errors and responsive verification across desktop, laptop, tablet, and mobile.
