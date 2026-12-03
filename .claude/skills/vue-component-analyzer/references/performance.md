# Performance checklist for Vue 3 components

Use this to decide what to look for. Each item says why it costs something so you can judge whether it matters in the code in front of you.

## Reactivity
- **Computed vs method in templates.** A method called in the template runs on every render of that component; a `computed` caches until its dependencies change. Matters when the method is non-trivial, is called per row in a `v-for`, or the component re-renders often (filters changing, timers, typing).
- **Computed with side effects or heavy rebuilds.** A computed that sorts or maps a large array reruns whenever any reactive dependency it touches changes, including ones it only reads incidentally. Check which refs it actually reads.
- **Deep reactivity on big data.** `ref()` of a large array of objects makes every nested property reactive. `shallowRef` (replace the array to update) or `markRaw` for read-only server data avoids that. Only worth recommending for data that is large and never mutated in place; at a few hundred rows it is usually not worth the loss of simplicity.
- **Watchers.** `watch` with `deep: true` on large objects traverses them on every change. Several watchers each triggering their own fetch for one user action (a filter change) can fire N requests; one watcher over the combined sources is cheaper. A watcher that duplicates what a computed could derive is a smell. Check for missing cleanup of timers or listeners in `onUnmounted`.
- **Singleton state.** Shared refs (like `useFilters`) mean any consumer re-renders on any change. Fine for four filters; mention only if a component depends on the whole bundle but uses one field.

## Rendering
- **`v-for` keys.** Keys must be stable and unique (`sku`, `id`, `month`). Index keys on lists that filter, sort or insert cause wrong DOM reuse and extra patching; on a static list that never reorders they are harmless, so say which case it is.
- **`v-if` and `v-for` on the same element.** In Vue 3 `v-if` evaluates first and cannot see the loop variable. Filter in a computed instead, which also avoids evaluating the condition per item.
- **Work inside render.** `console.log`, date parsing, `toLocaleString` with a fresh `Intl` formatter, regex construction or object allocation inside a function that runs per row per render adds up. Creating an `Intl.NumberFormat` once and reusing it is much cheaper than calling `toLocaleString` with options repeatedly.
- **Composables called inside helpers.** `useI18n()` and friends are meant to run once in `setup`. Called inside a function that the template invokes per cell, they re-run on every call. Hoist the destructuring to `setup`. (The scan lists `composable_in_nested_function`; confirm the function is actually hot.)
- **Lookups inside template-called methods.** A method called once per bar or row that itself loops over the whole list (for example finding the maximum to scale each bar) is O(n²) per render. Compute the aggregate once in a `computed`. The scan only shows methods with many call sites (`template_calls_many_sites`); you have to read the method body to see this.
- **Inline objects and arrays as props** (`:style="{...}"`, `:items="[...]"`) create a new reference each render, which makes child components re-render even when values are equal. Matters for heavy children, not for plain elements.
- **`v-show` vs `v-if`.** `v-if` mounts and unmounts; `v-show` toggles CSS. Heavy subtrees toggled often prefer `v-show`; rarely shown heavy subtrees (modals) prefer `v-if` so they cost nothing until opened.
- **Large lists.** Hundreds of simple rows are fine. Thousands need pagination or virtual scrolling; recommend it only when the data size actually reaches that.
- **Modals mounted eagerly.** A modal rendered with `v-if` on its own open flag inside the template costs nothing closed. One that is always mounted and hidden with CSS keeps its subtree and listeners alive. Check how each modal's `isOpen` is used.

## Loading and bundle
- **Route components.** Static `import View from './views/X.vue'` where the router is created (`client/src/main.js` here) puts every view in the first bundle; `() => import(...)` splits per route. Worth it when views are large (Dashboard and Spending are the biggest here).
- **Views that bypass `api.js`.** A view that imports axios and hardcodes the host skips the shared client, so endpoint or base-URL changes need editing in two places, and it usually also skips the shared filters. Flag it as performance + reuse only when there is a real cost (extra serial requests, duplicated fetch logic).
- **Fetching.** Independent requests awaited one after another (`await a; await b`) run serially; `Promise.all` runs them together. Requests re-fired on every navigation for data that rarely changes may deserve caching in a composable.
- **Heavy libraries** pulled in for one small use, or whole-library imports where a named import exists.

## What not to flag
- Micro-optimizations with no measurable effect at this data size.
- Style preferences (Options vs `<script setup>`, naming) unless they directly block a recommended change.
