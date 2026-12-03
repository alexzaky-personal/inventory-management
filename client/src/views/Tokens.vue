<script setup>
import { ref, computed, onMounted } from 'vue'
import { api } from '../api'
import { useI18n } from '../composables/useI18n'

const { t, currentLocale } = useI18n()

const data = ref(null)
const loading = ref(true)
const refreshing = ref(false)
const error = ref(null)

// Re-fetch on demand only; no automatic polling
const loadData = async () => {
  // Keep the previous data on screen during a manual refresh to avoid flicker
  if (data.value) refreshing.value = true
  else loading.value = true
  error.value = null
  try {
    data.value = await api.getTokenUsage()
  } catch (err) {
    error.value = t('tokens.loadError')
    data.value = null
    console.error('Token usage load error:', err)
  } finally {
    loading.value = false
    refreshing.value = false
  }
}

onMounted(loadData)

const dateLocale = computed(() => (currentLocale.value === 'ja' ? 'ja-JP' : 'en-US'))

// ---------- Formatting ----------
// Compact units are fixed (K/M/B) rather than Intl compact so ja does not switch to 万/億
const formatCompact = (value) => {
  const n = Number(value)
  if (!Number.isFinite(n)) return '-'
  const abs = Math.abs(n)
  const units = [
    [1e9, 'B'],
    [1e6, 'M'],
    [1e3, 'K']
  ]
  for (const [size, suffix] of units) {
    if (abs >= size) {
      const scaled = n / size
      // One decimal below 100 units (24.8M), none above (197K)
      const text = Math.abs(scaled) >= 100 ? Math.round(scaled).toString() : scaled.toFixed(1).replace(/\.0$/, '')
      return text + suffix
    }
  }
  return String(Math.round(n))
}

const formatExact = (value) => {
  const n = Number(value)
  return Number.isFinite(n) ? n.toLocaleString(dateLocale.value) : '-'
}

// Dates come from the backend as ISO strings; validate before formatting
const formatDateTime = (iso) => {
  const d = new Date(iso)
  if (isNaN(d.getTime())) return '-'
  return d.toLocaleString(dateLocale.value, { dateStyle: 'medium', timeStyle: 'short' })
}

// 'YYYY-MM-DD' parsed as a local date; new Date('YYYY-MM-DD') would be UTC and can shift a day
const formatDay = (ymd) => {
  const [y, m, d] = String(ymd).split('-').map(Number)
  const date = new Date(y, m - 1, d)
  if (isNaN(date.getTime())) return String(ymd)
  return date.toLocaleDateString(dateLocale.value, { month: 'short', day: 'numeric' })
}

// ---------- Derived data ----------
const available = computed(() => !!data.value && data.value.available !== false)
const totals = computed(() => data.value?.totals ?? { input: 0, output: 0, cache_read: 0, cache_write: 0, total: 0 })
const daily = computed(() => data.value?.daily ?? [])
const sessions = computed(() => data.value?.sessions ?? [])
const currentSession = computed(() => sessions.value.find((s) => s.current) ?? null)

const statTiles = computed(() => [
  { key: 'total', label: t('tokens.stats.total'), value: totals.value.total, primary: true },
  { key: 'output', label: t('tokens.stats.output'), value: totals.value.output },
  { key: 'input', label: t('tokens.stats.input'), value: totals.value.input },
  { key: 'cache_read', label: t('tokens.stats.cacheRead'), value: totals.value.cache_read },
  { key: 'cache_write', label: t('tokens.stats.cacheWrite'), value: totals.value.cache_write },
  { key: 'sessions', label: t('tokens.stats.sessions'), value: sessions.value.length, plain: true }
])

// ---------- Chart ----------
const includeCacheReads = ref(false)

// Stack order is bottom to top. Colors reuse design-system hues; legend and tooltip carry the names too.
const allSeries = computed(() => [
  { key: 'input', label: t('tokens.stats.input'), color: '#2563eb' },
  { key: 'output', label: t('tokens.stats.output'), color: '#059669' },
  { key: 'cache_write', label: t('tokens.stats.cacheWrite'), color: '#ea580c' },
  { key: 'cache_read', label: t('tokens.stats.cacheRead'), color: '#94a3b8' }
])
// Cache reads are ~100x the other series, so they are opt-in to keep the rest readable
const visibleSeries = computed(() =>
  allSeries.value.filter((s) => includeCacheReads.value || s.key !== 'cache_read')
)

const W = 800
const H = 320
const M = { top: 16, right: 16, bottom: 36, left: 56 }
const plotW = W - M.left - M.right
const plotH = H - M.top - M.bottom
const MAX_BAR_WIDTH = 96

// Total of the series currently drawn for one day
const dayShown = (day) => visibleSeries.value.reduce((sum, s) => sum + (Number(day[s.key]) || 0), 0)

// Pick a tidy tick step (1/1.5/2/2.5/3/4/5/6/8 x 10^n) for 4 intervals so the axis max hugs the data
// instead of jumping to the next power-of-ten multiple (25.6M would otherwise get a 50M axis)
const TICK_INTERVALS = 4
const niceMax = (value) => {
  if (!(value > 0)) return TICK_INTERVALS
  const raw = value / TICK_INTERVALS
  const exp = Math.pow(10, Math.floor(Math.log10(raw)))
  const frac = raw / exp
  const nice = [1, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10].find((n) => frac <= n + 1e-9)
  return nice * exp * TICK_INTERVALS
}

const yMax = computed(() => niceMax(Math.max(0, ...daily.value.map(dayShown))))
const yTicks = computed(() =>
  [0, 1, 2, 3, 4].map((i) => {
    const value = (yMax.value / 4) * i
    return { value, y: M.top + plotH - (value / yMax.value) * plotH }
  })
)

const bars = computed(() => {
  const n = daily.value.length
  if (!n) return []
  const slot = plotW / n
  // Cap the width so a single day is a deliberate centered bar, not a full-width slab
  const barWidth = Math.min(slot * 0.6, MAX_BAR_WIDTH)
  return daily.value.map((day, i) => {
    const x = M.left + slot * i + (slot - barWidth) / 2
    let yCursor = M.top + plotH
    const segments = visibleSeries.value.map((s) => {
      const value = Number(day[s.key]) || 0
      const height = (value / yMax.value) * plotH
      yCursor -= height
      return { key: s.key, color: s.color, y: yCursor, height }
    })
    return {
      date: day.date,
      x,
      width: barWidth,
      cx: x + barWidth / 2,
      topY: yCursor,
      segments,
      shown: dayShown(day),
      raw: day
    }
  })
})

// With many days, label only every Nth so x labels never overlap
const labelStep = computed(() => Math.max(1, Math.ceil(daily.value.length / 10)))

const chartScope = computed(() => (includeCacheReads.value ? t('tokens.chart.showingWith') : t('tokens.chart.showingWithout')))

const chartAriaLabel = computed(() =>
  t('tokens.chart.ariaLabel', {
    days: daily.value.length,
    scope: includeCacheReads.value ? t('tokens.chart.scopeWith') : t('tokens.chart.scopeWithout'),
    peak: formatExact(Math.max(0, ...daily.value.map(dayShown)))
  })
)

// ---------- Tooltip ----------
const hovered = ref(null) // date string of the active bar
const activeBar = computed(() => bars.value.find((b) => b.date === hovered.value) ?? null)
// The wrapper scrolls horizontally (overflow-x forces overflow-y to clip too), so the tooltip must stay
// inside the chart box: it sits beside the bar near the plot top, flipping left for bars on the right half.
const tooltipStyle = computed(() => {
  const b = activeBar.value
  if (!b) return {}
  const flip = b.cx > W / 2
  const edge = flip ? b.x - 12 : b.x + b.width + 12
  return {
    left: (edge / W) * 100 + '%',
    top: ((M.top + 8) / H) * 100 + '%',
    transform: flip ? 'translateX(-100%)' : 'none'
  }
})
</script>

<template>
  <div class="tokens">
    <div class="tokens-header">
      <div class="page-header">
        <h2>{{ t('tokens.title') }}</h2>
        <p>{{ t('tokens.description') }}</p>
      </div>
      <button class="btn btn-neutral" :disabled="loading || refreshing" @click="loadData">
        {{ refreshing ? t('tokens.refreshing') : t('tokens.refresh') }}
      </button>
    </div>

    <div v-if="loading" class="loading">{{ t('tokens.loading') }}</div>

    <div v-else-if="error" class="error" role="alert">
      <p>{{ error }}</p>
      <button class="btn btn-primary retry" @click="loadData">{{ t('tokens.retry') }}</button>
    </div>

    <div v-else-if="!available" class="card empty-state">
      {{ t('tokens.unavailable') }}
    </div>

    <div v-else>
      <!-- Current session banner -->
      <div v-if="currentSession" class="current-banner">
        <span class="banner-label">{{ t('tokens.currentSession') }}</span>
        <span class="banner-detail" :title="formatExact(currentSession.total)">
          {{ t('tokens.currentSessionDetail', { total: formatCompact(currentSession.total), messages: formatExact(currentSession.messages) }) }}
        </span>
      </div>

      <!-- Stat tiles -->
      <div class="tiles">
        <div
          v-for="tile in statTiles"
          :key="tile.key"
          class="stat-card"
          :class="{ info: tile.primary }"
          :title="formatExact(tile.value)"
        >
          <div class="stat-label">{{ tile.label }}</div>
          <div class="stat-value">{{ tile.plain ? formatExact(tile.value) : formatCompact(tile.value) }}</div>
        </div>
      </div>

      <!-- Daily stacked chart -->
      <div class="card">
        <div class="card-header">
          <h3 class="card-title">{{ t('tokens.chart.title') }}</h3>
          <label class="toggle">
            <input v-model="includeCacheReads" type="checkbox" />
            <span>{{ t('tokens.chart.includeCacheReads') }}</span>
          </label>
        </div>

        <p class="chart-scope">{{ chartScope }}</p>

        <ul class="legend">
          <li v-for="s in visibleSeries" :key="s.key" class="legend-item">
            <span class="legend-swatch" :style="{ background: s.color }" aria-hidden="true"></span>
            {{ s.label }}
          </li>
        </ul>

        <div v-if="!daily.length" class="chart-empty">{{ t('tokens.chart.empty') }}</div>
        <div v-else class="chart-wrap">
          <svg
            :viewBox="`0 0 ${W} ${H}`"
            class="chart"
            role="img"
            :aria-label="chartAriaLabel"
          >
            <!-- Gridlines and y-axis ticks -->
            <g v-for="tick in yTicks" :key="tick.value">
              <line :x1="M.left" :x2="W - M.right" :y1="tick.y" :y2="tick.y" class="grid-line" />
              <text :x="M.left - 8" :y="tick.y + 4" text-anchor="end" class="axis-text">{{ formatCompact(tick.value) }}</text>
            </g>

            <!-- Bars -->
            <g
              v-for="(bar, i) in bars"
              :key="bar.date"
              class="bar-group"
              :class="{ active: hovered === bar.date }"
              @mouseenter="hovered = bar.date"
              @mouseleave="hovered = null"
            >
              <!-- Full-height hit area so thin bars are still easy to hover -->
              <rect :x="bar.x - 8" :y="M.top" :width="bar.width + 16" :height="plotH" fill="transparent" />
              <rect
                v-for="seg in bar.segments"
                :key="seg.key"
                :x="bar.x"
                :y="seg.y"
                :width="bar.width"
                :height="seg.height"
                :fill="seg.color"
              />
              <text
                v-if="i % labelStep === 0"
                :x="bar.cx"
                :y="H - M.bottom + 20"
                text-anchor="middle"
                class="axis-text"
              >{{ formatDay(bar.date) }}</text>
            </g>
            <line :x1="M.left" :x2="W - M.right" :y1="M.top + plotH" :y2="M.top + plotH" class="axis-line" />
          </svg>

          <div v-if="activeBar" class="tooltip" :style="tooltipStyle" role="presentation">
            <div class="tooltip-title">{{ formatDay(activeBar.date) }}</div>
            <div v-for="s in allSeries" :key="s.key" class="tooltip-row">
              <span class="legend-swatch" :style="{ background: s.color }" aria-hidden="true"></span>
              <span class="tooltip-name">
                {{ s.label }}<template v-if="s.key === 'cache_read' && !includeCacheReads"> ({{ t('tokens.chart.notShown') }})</template>
              </span>
              <span class="tooltip-value">{{ formatExact(activeBar.raw[s.key]) }}</span>
            </div>
            <div class="tooltip-row tooltip-total">
              <span class="tooltip-name">{{ t('tokens.chart.total') }}</span>
              <span class="tooltip-value">{{ formatExact(activeBar.shown) }}</span>
            </div>
          </div>
        </div>
      </div>

      <!-- Per-session table (also the accessible data source for the chart) -->
      <div class="card">
        <div class="card-header">
          <h3 class="card-title">{{ t('tokens.sessionsTable.title') }}</h3>
        </div>
        <div class="table-container">
          <table>
            <thead>
              <tr>
                <th>{{ t('tokens.sessionsTable.started') }}</th>
                <th>{{ t('tokens.sessionsTable.lastActive') }}</th>
                <th class="num">{{ t('tokens.sessionsTable.messages') }}</th>
                <th class="num">{{ t('tokens.stats.input') }}</th>
                <th class="num">{{ t('tokens.stats.output') }}</th>
                <th class="num">{{ t('tokens.stats.cacheRead') }}</th>
                <th class="num">{{ t('tokens.stats.cacheWrite') }}</th>
                <th class="num">{{ t('tokens.chart.total') }}</th>
                <th>{{ t('tokens.sessionsTable.models') }}</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="s in sessions" :key="s.id">
                <td class="nowrap">
                  {{ formatDateTime(s.started) }}
                  <span v-if="s.current" class="badge info current-badge">{{ t('tokens.currentBadge') }}</span>
                </td>
                <td class="nowrap">{{ formatDateTime(s.last) }}</td>
                <td class="num">{{ formatExact(s.messages) }}</td>
                <td class="num">{{ formatExact(s.input) }}</td>
                <td class="num">{{ formatExact(s.output) }}</td>
                <td class="num">{{ formatExact(s.cache_read) }}</td>
                <td class="num">{{ formatExact(s.cache_write) }}</td>
                <td class="num"><strong>{{ formatExact(s.total) }}</strong></td>
                <td>{{ (s.models || []).join(', ') }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.tokens-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: var(--space-4);
  flex-wrap: wrap;
}

.retry {
  margin-top: var(--space-2);
}

.empty-state {
  text-align: center;
  color: var(--color-text-muted);
  padding: var(--space-8) var(--space-6);
}

.current-banner {
  display: flex;
  align-items: baseline;
  flex-wrap: wrap;
  gap: var(--space-3);
  background: var(--color-accent-soft);
  border: 1px solid var(--color-info-bg);
  border-left: 4px solid var(--color-accent);
  border-radius: var(--radius-lg);
  padding: var(--space-3) var(--space-5);
  margin-bottom: var(--space-5);
}

.banner-label {
  font-size: var(--text-small);
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.04em;
  color: var(--color-info-text);
}

.banner-detail {
  font-size: var(--text-body);
  color: var(--color-text);
  font-variant-numeric: tabular-nums;
}

.tiles {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(180px, 100%), 1fr));
  gap: var(--space-4);
  margin-bottom: var(--space-5);
}

.toggle {
  display: inline-flex;
  align-items: center;
  gap: var(--space-2);
  font-size: var(--text-small);
  color: var(--color-text-secondary);
  cursor: pointer;
}

.chart-scope {
  font-size: var(--text-small);
  color: var(--color-text-muted);
  margin-bottom: var(--space-3);
}

.legend {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-2) var(--space-5);
  list-style: none;
  margin-bottom: var(--space-3);
}

.legend-item {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  font-size: var(--text-small);
  color: var(--color-text-secondary);
}

.legend-swatch {
  display: inline-block;
  width: 12px;
  height: 12px;
  border-radius: 3px;
  flex-shrink: 0;
}

.chart-empty {
  text-align: center;
  color: var(--color-text-muted);
  padding: var(--space-8) 0;
}

/* Horizontal scroll on narrow screens instead of shrinking the axis text to unreadable sizes */
.chart-wrap {
  position: relative;
  overflow-x: auto;
}

.chart {
  display: block;
  width: 100%;
  min-width: 520px;
  /* The SVG scales by width with a fixed aspect ratio, so on a very wide window it would grow tall and
     blow up the axis text. Cap it and center it instead. */
  max-width: 1100px;
  margin: 0 auto;
  height: auto;
}

.grid-line {
  stroke: var(--color-border);
  stroke-width: 1;
}

.axis-line {
  stroke: var(--color-border-strong);
  stroke-width: 1;
}

.axis-text {
  font-size: 11px;
  fill: var(--color-text-muted);
  font-variant-numeric: tabular-nums;
}

.bar-group {
  cursor: default;
}

.bar-group.active rect:not([fill='transparent']) {
  opacity: 0.85;
}

.tooltip {
  position: absolute;
  min-width: 200px;
  background: var(--color-text);
  color: #ffffff;
  border-radius: var(--radius-md);
  padding: var(--space-2) var(--space-3);
  box-shadow: var(--shadow-popover);
  font-size: var(--text-caption);
  pointer-events: none;
  z-index: 10;
}

.tooltip-title {
  font-weight: 700;
  margin-bottom: var(--space-1);
}

.tooltip-row {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  padding: 2px 0;
}

.tooltip-name {
  flex: 1;
}

.tooltip-value {
  font-variant-numeric: tabular-nums;
}

.tooltip-total {
  border-top: 1px solid rgba(255, 255, 255, 0.25);
  margin-top: var(--space-1);
  padding-top: var(--space-1);
  font-weight: 700;
}

th.num,
td.num {
  text-align: right;
}

.nowrap {
  white-space: nowrap;
}

.current-badge {
  margin-left: var(--space-2);
  padding: 2px var(--space-2);
  font-size: var(--text-caption);
}
</style>
