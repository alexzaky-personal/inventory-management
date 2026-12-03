---
name: saas-sidebar-redesign
description: Redesign a Vue 3 app's UI into a modern SaaS-style interface with a collapsible vertical sidebar on the left (icons-only mode on smaller screens) instead of a top nav bar, shared design tokens, consistent spacing, and polished cards, tables, buttons and badges. Use this skill whenever the user asks to modernize, restyle, redesign or "make it look like a SaaS app", wants a left sidebar or side navigation instead of top tabs, asks for cleaner card layouts or a more professional look, or wants consistent spacing and visual polish across the Vue views, even if they never say the word "sidebar" or "design tokens".
---

# SaaS sidebar redesign

Turn a top-nav Vue 3 app into a SaaS-style app shell: a left sidebar for navigation, a content area with consistent spacing, and one shared set of design tokens that every card, table, button and badge draws from. The goal is a change in structure and styling only. Data loading, routing, filters, i18n and business logic must behave exactly as before, because a redesign that quietly changes behavior is worse than no redesign.

## Before you start

1. Read the project's `CLAUDE.md` files. They hold hard rules (palette, "no emojis in UI", which agent edits `.vue` files) that outrank this skill. In this repo, any new or significantly modified `.vue` file goes through the `vue-expert` subagent, so brief it rather than editing those files yourself.
2. Find where the shell and global styles live. In this repo that is `client/src/App.vue` (top nav markup plus an unscoped `<style>` block with `.card`, `.stat-card`, `.badge`, `.table-container`, `.page-header`). Read it fully, then skim two or three views to see which classes they rely on.
3. List every nav link, in order, with the i18n key each label uses. Do not drop or reorder links. If a label is hard-coded (not going through `t()`), move it to the locale files in both languages so the sidebar is consistent.
4. Check that the app builds before you change anything, so a later failure is attributable to your work.

## What to build

### 1. Design tokens
Put tokens in one place, as CSS custom properties on `:root` at the top of the global stylesheet. Existing hard-coded values then get replaced by tokens, which is what makes spacing and color consistent instead of merely similar.

- **Color:** reuse the project's palette first (this repo: slate `#0f172a`, `#64748b`, `#e2e8f0`; status green/blue/yellow/red). Add only what is missing: surface, surface-muted, border, text, text-muted, accent, and a tinted background for the active nav item.
- **Spacing:** a 4px-based scale (`--space-1` 4px through `--space-8` 32px or so). Use it for every padding, margin and gap you touch.
- **Radius and shadow:** one small radius for controls, one larger for cards, and one subtle card shadow. Restraint reads as professional; heavy shadows and gradients read as dated.
- **Type:** keep the existing font stack; define a size scale for page title, section title, body and caption, and use tabular numerals for figures.

### 2. App shell with vertical sidebar
Replace the `<header class="top-nav">` with a fixed left sidebar and a content column.

- **Layout:** CSS Grid or flex: sidebar (about 240px expanded, 64-72px collapsed) plus a scrollable content column. The content column carries a slim top bar for the page-level controls that used to live in the header (language switcher, profile menu), then the filter bar, then the routed view with a sensible max width and consistent page padding.
- **Sidebar contents:** brand at the top; the nav links with an icon and label each; the active route clearly marked (tinted background plus accent color, not just bold). Keep `router-link` and the existing active-state logic.
- **Icons:** inline SVG, one consistent stroke style and size, `aria-hidden` since the label carries the meaning. Do not add an icon library (the repo is public and dependency-light) and do not use emoji.
- **Collapsible, with an icons-only mode for smaller screens:** this is the core behavior, so build both halves.
  - *Manual:* a toggle button switches the sidebar between expanded and an icon rail. Persist the choice in `localStorage` under a clear key, and read it defensively (it can be missing or unavailable).
  - *Responsive:* below a breakpoint (about 1024px; pick one and define it once as a token or constant) the sidebar is icons-only automatically, so small screens keep their width for content. Drive this with a `matchMedia` listener (removed on unmount) or a CSS media query plus matching state, not by polling window size. The saved preference governs wide screens only; on small screens icons-only is the default and must not overwrite the saved preference.
  - *Expanding on a small screen:* if the user presses the toggle there, show the full sidebar as an overlay above the content (with a backdrop that closes it, and Escape to close) rather than pushing the content sideways, then return to the rail after they navigate. This keeps the page from reflowing under the user's cursor.
  - *Icons-only details:* labels are hidden visually, but every link keeps an accessible name (`aria-label` and a `title` tooltip) so the rail stays usable by keyboard and screen reader. Show the brand as a compact mark, and keep the active item visibly marked.
  - *Motion:* animate width briefly, and respect `prefers-reduced-motion`.
- **Accessibility:** a `<nav aria-label>` landmark, visible focus rings on every link and the toggle, `aria-expanded` on the toggle, and color contrast that holds for the active and hover states.
- **Very narrow screens:** the icon rail is the floor, not the ceiling. Keep the content column usable down to about 480px: let tables scroll horizontally inside their card and let multi-column grids wrap to one column.

### 3. Restyle shared components with the tokens
Update the global classes so every view benefits without editing each one: cards (consistent padding, border, radius, shadow, header with a divider), stat cards, tables (sticky or clearly separated header, muted header text, row hover, comfortable row height, right-aligned numeric columns), buttons (primary/secondary/disabled states), form controls (inputs, selects, range sliders) and badges (soft tinted background with matching text for each status color). Then sweep views for hard-coded colors, pixel paddings and one-off shadows that fight the tokens, and replace them with token references. Prefer fixing the shared class over patching a single view.

## Constraints that protect the app
- Do not change props, emits, API calls, computed logic, route paths, or filter behavior.
- Do not break scoped styles: a view's scoped CSS may rely on the old layout (for example `position` or `top` offsets tied to the old header height, or `100vw` widths). Search for those and fix them.
- Modals and dropdowns must still layer above the sidebar. Check z-index values.
- Keep both languages working. Longer Japanese or English labels must not break the collapsed or expanded sidebar.
- Do not add dependencies, and do not commit anything unless the user asks.

## Verify
1. Run the production build (`npm run build` in the client directory; Node may live in `~/.local/node/bin` if it is not on PATH). A redesign that does not build is not done.
2. Confirm every route still renders by requesting each path from the dev server, and grep for leftover references to removed classes (`top-nav`, `nav-container`, `nav-tabs`).
3. If a browser tool is available, look at the app at desktop and small widths (for example 1280px, 900px and 480px), with the sidebar expanded, collapsed, and expanded-as-overlay, in both languages. Resize across the breakpoint to confirm the switch to icons-only happens and the saved preference is not overwritten. If no browser tool is available, say plainly that the visual result was not seen and list what the user should check by eye: manual collapse, automatic icons-only on a narrow window, the overlay and its backdrop, active highlight, table overflow inside cards, modal layering.

## Report back
Summarize the tokens added, the files changed, the nav items and their icons, what was and was not visually verified, and anything you deliberately left alone (for example views with heavy custom layouts) so the user can decide whether to extend the pass.
