# Code-reuse checklist for Vue 3 components

Duplication is only a problem when the copies must change together. The goal is fewer places to fix a bug or restyle something, not the fewest lines.

## Signals worth acting on
- **Same markup and styles in several components.** Modals are the classic case: if several modals repeat overlay, container, header, close button, footer and transition CSS, that is a shared `BaseModal` (slots for header/body/footer, props for open state and size). The scan's `duplicated_css` section finds identical blocks across files; count them to size the win ("identical in 6 files" means six places to edit for one restyle).
- **Large style blocks are often the duplication.** A 450-line modal that is 60% CSS is not a logic problem. Use the scan's `css_duplication_by_file` and `css_drift` to say how much is shared and exactly what differs (for example one `max-width`), so the shared version can take that as a prop.
- **Same logic in several components.** Helpers like date, money, category or status formatting defined locally in many files. Check whether a shared util already exists (`utils/currency.js`) before proposing a new one, and read the copies: if they differ, say how, because the difference may be a bug (inconsistent output across pages) or intentional.
- **Same data-loading shape.** Repeated "loading flag, error flag, fetch, assign" blocks belong in a small composable (`useAsyncData`) when three or more places do it the same way.
- **Same table or card structure with different columns.** Consider a presentational component with slots for cells, not a configuration object that grows into a mini-framework.
- **Prop drilling** through two or more layers for the same value: provide/inject or a composable.
- **One component doing several jobs.** A view of 1,000+ lines mixing data loading, formatting and several independent sections usually splits along the section boundaries into child components or composables. Split where there is a natural seam and the pieces are understandable alone, not just to make files shorter.

## When proposing a shared modal shell
Check the existing modals for what none of them has, because a shell adds it once for all: `role="dialog"`/`aria-modal`, Escape to close, focus moving into the dialog and returning on close, and scroll locking. Say which are missing today. Keep the per-modal null-data guard (`isOpen && item`) in each wrapper.

## Sizing an extraction
For each proposal state: how many places use it today, roughly how many lines it removes, what the API would look like (props, slots, emits, or function signature), and what could break. Two copies is a weak case; three or more, or two large ones, is a strong case. Be wary of abstractions that need many boolean props to cover the differences between callers; that usually means they are different components that merely look alike.

## Fitting this codebase
- Global styles and design tokens live in `App.vue`. Shared CSS that is not component-specific can move there as classes; component-specific shared markup becomes a component.
- Put pure helpers in `utils/`, stateful logic in `composables/`, shared presentational pieces in `components/`.
- Translation helpers (`translateCategory`, `translatePriority`) depend on `useI18n`, so the shared version belongs in or beside that composable.

## What not to flag
- Two small, similar blocks that are likely to diverge.
- Generated or one-off view-specific styling.
- Boilerplate the framework requires (props/emits declarations).
