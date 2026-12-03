---
name: vue-component-analyzer
description: Analyze Vue 3 component structure and suggest performance and code-reuse optimizations, as a prioritized read-only report. Use this skill whenever the user asks to review, audit, profile, optimize, refactor-plan, or "clean up" Vue components, views, or the frontend; asks why a page feels slow or re-renders too much; asks about duplicated code, shared components, composables, or what could be extracted; or asks which .vue files are too big. Use it even if they don't say "performance" or "reuse" explicitly.
---

# Vue Component Analyzer

Produce a prioritized, evidence-backed report of performance and code-reuse opportunities in Vue 3 components. This skill is read-only: it never edits files. The value is in telling the user which few changes matter most and why, so they can decide what to do. A flat list of every possible nit is not useful and buries the real wins.

## Workflow

1. **Pin the scope.** Use what the user named (a file, a view and its children, or the whole `client/src`). If they gave nothing, analyze the whole app but cap the report at the highest-impact findings. Large scopes are fine; reading every file in a 10-file component tree is not necessary if the scan already points at the hot spots.

2. **Run the scan first, scoped to the question.** It does the mechanical grepping so your effort goes to judgment. Run it from the repo root and pass only what the user asked about. A scan of the whole app buries a two-view question in unrelated findings:
   ```bash
   python3 .claude/skills/vue-component-analyzer/scripts/scan.py client/src                      # whole app
   python3 .claude/skills/vue-component-analyzer/scripts/scan.py client/src/views/Reports.vue   # one or more files or folders
   ```
   It reports a hotspot ranking (read those files first), oversized components and how much of each is style, `v-for` key problems, `v-if` on `v-for`, debug logging, deep watchers, template helpers with many call sites, composables called inside helper functions, serial awaits, views that bypass `api.js`, helpers duplicated across files (with identical vs drifted variants), CSS blocks duplicated or drifted across files, and statically imported routes. Treat each line as a lead, not a verdict. The scan matches text, so it can flag a pattern that is harmless in context (a `console.log` in a rarely-run error path, an index key on a static list that never reorders). It also cannot see everything: an O(n²) lookup inside a template-called method, or a render cost that depends on how often a component re-renders, only shows up when you read the code. Open the code and confirm before you report anything.

3. **Read the code behind the leads, plus the hot paths the scan can't see.** Read the files with the most findings, then look for what text matching misses. Use the checklists:
   - `references/performance.md`: reactivity cost, render cost, list rendering, bundle and load cost. Read it when judging anything about speed or re-rendering.
   - `references/reuse.md`: what to extract, what to leave alone, and how to size an extraction. Read it before recommending a new component or composable.

4. **Verify before you claim.** For each finding, check three things: the code does what you think (read it, don't infer from a name), the cost is real at this app's scale (see "Judging impact"), and your suggested fix is not already present elsewhere (grep `components/`, `composables/`, `utils/`). A finding you can't back with a file and line is a guess; drop it or label it as a question for the user.

5. **Write the report** in the format below. Do not edit any files. If the user then asks to apply changes, note that CLAUDE.md requires `.vue` creation and significant modification to go through the `vue-expert` agent.

## Judging impact

Rank by user-visible or maintainability payoff, not by how easy something is to spot. This is a demo-scale app with in-memory data and a few hundred rows at most, so micro-optimizations rarely matter here:

- **High**: work that runs repeatedly or at scale. Examples: logging or formatting inside a function called per row per render; a computed that rebuilds a large array on every filter change; watchers that refetch more often than needed; the same 100+ line block copied across many files so every fix must be made N times.
- **Medium**: real but bounded. Examples: a 1,000-line view mixing data loading, formatting and three sub-features; a helper duplicated in 3 files with small drifts that have already caused inconsistent output.
- **Low**: correct but cosmetic or tiny. Mention in one line at the end, or skip. Do not pad the report with low items.

Code that is duplicated across many files counts as High when fixing it means editing N places for every change, even though it costs nothing at runtime. State that count. When you cannot profile, estimate render cost from the template: (call sites of a helper) x (rows in each `v-for` it sits in) per render, and say it is an estimate.

Distinguish performance from tidiness honestly. Duplicated CSS is a maintainability cost, not a runtime one, so label it as reuse and don't claim it speeds anything up.

## Project conventions to respect

Suggestions that fight the codebase's conventions get ignored, so fit them:
- Data flow is Vue filters, then `client/src/api.js`, then FastAPI. New endpoints belong in `api.js`; a view that imports axios or hardcodes `http://localhost:8001` splits that in two and also skips the filters. Raw data lives in refs, derived data in computed properties. The four filters live in a shared singleton, `composables/useFilters.js`.
- Existing shared code to reuse before proposing anything new: `utils/currency.js` (`formatCurrency`, `formatCurrencyWithDecimals`, `convertAmount`), `composables/useI18n.js`, `useFilters.js`, `useSidebar.js`, `useAuth.js`, and the design tokens defined in `App.vue`.
- Charts are custom SVG and CSS Grid, so do not recommend adding a charting library. No emojis in UI. Slate/gray palette.
- `client/CLAUDE.md` prefers the Composition API, but many components are still Options API or mixed. Do not present a migration as a performance optimization. Mention a mixed or Options-API component only where it blocks sharing logic (a composable cannot be used cleanly from `data()`/`methods`), and note that `client/CLAUDE.md` is why.
- The router is created in `client/src/main.js` (views are statically imported there), not in a `router/` folder. Check it when judging bundle size.
- This repo is public. Never put credentials, internal hostnames or private URLs in suggested code.

## Report format

Use exactly this structure so reports are comparable across runs:

```
# Vue component analysis: <scope>

## Summary
<3-5 sentences: overall shape, the 2-3 changes worth doing first, and anything that is already in good shape.>

## High impact
### 1. <short title>  [performance | reuse | performance + reuse]
- **Where:** `path/File.vue:123` (and other places if repeated)
- **What's happening:** <what the code does, concretely>
- **Why it matters:** <cost at this app's scale, or number of places to fix>
- **Suggestion:** <the change, in a sentence or two>
```vue
<small before/after or sketch, only where it clarifies>
```
- **Effort / risk:** <small/medium/large; what could break>

## Medium impact
<same fields, can be briefer>

## Low impact / skipped
<one line each, or "none">

## Not verified
<anything you suspect but could not confirm from the code, phrased as questions>
```

Keep snippets short. Say so when a suggestion needs measurement before it is worth doing (for example a render cost you reasoned about but didn't profile) rather than presenting a guess as fact.
