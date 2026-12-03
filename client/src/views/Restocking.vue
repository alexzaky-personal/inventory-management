<script setup>
import { ref, computed, watch, onMounted } from 'vue'
import { api } from '../api'
import { useI18n } from '../composables/useI18n'
import { formatCurrency } from '../utils/currency'
import { buildRecommendations } from '../utils/restocking'
import RestockRecommendationsTable from '../components/RestockRecommendationsTable.vue'

const { t, currentLocale, currentCurrency } = useI18n()

const BUDGET_MIN = 0
const BUDGET_MAX = 250000
const BUDGET_STEP = 1000

const loading = ref(true)
const error = ref(null)
const forecasts = ref([])
const budget = ref(100000)
const selectedSkus = ref([])
const submitting = ref(false)
const submitError = ref(null)
const lastOrder = ref(null)

const money = (amount) => formatCurrency(amount, currentCurrency.value)

const plan = computed(() => buildRecommendations(forecasts.value, Number(budget.value)))
const recommendations = computed(() => plan.value.recommendations)
const unfunded = computed(() => plan.value.unfunded)

// Only ticked rows count toward totals and the order payload
const selectedRows = computed(() => {
  const picked = new Set(selectedSkus.value)
  return recommendations.value.filter(r => picked.has(r.sku))
})
const allocatedCents = computed(() => selectedRows.value.reduce((sum, r) => sum + r.lineCents, 0))
const allocated = computed(() => allocatedCents.value / 100)
const remaining = computed(() => Number(budget.value) - allocated.value)
const leadTime = computed(() => selectedRows.value.reduce((max, r) => Math.max(max, r.leadTime), 0))
const overBudget = computed(() => allocatedCents.value > Math.round(Number(budget.value) * 100))
const canSubmit = computed(() => selectedRows.value.length > 0 && !submitting.value && !overBudget.value)

// Moving the slider (or new data) recomputes recommendations; re-check every row in that case
watch(recommendations, (rows) => {
  selectedSkus.value = rows.map(r => r.sku)
}, { immediate: true })

const toggleSku = (sku) => {
  selectedSkus.value = selectedSkus.value.includes(sku)
    ? selectedSkus.value.filter(s => s !== sku)
    : [...selectedSkus.value, sku]
}
const toggleAll = (checked) => {
  selectedSkus.value = checked ? recommendations.value.map(r => r.sku) : []
}

const formatDate = (value) => {
  const date = new Date(value)
  if (isNaN(date.getTime())) return '-'
  return date.toLocaleDateString(currentLocale.value === 'ja' ? 'ja-JP' : 'en-US', {
    year: 'numeric', month: 'short', day: 'numeric'
  })
}

const loadData = async () => {
  try {
    loading.value = true
    error.value = null
    forecasts.value = await api.getDemandForecasts()
  } catch (err) {
    error.value = t('restocking.loadFailed', { message: err.message })
    console.error('Failed to load demand data:', err)
  } finally {
    loading.value = false
  }
}

const placeOrder = async () => {
  if (!canSubmit.value) return
  submitting.value = true
  submitError.value = null
  lastOrder.value = null
  try {
    const order = await api.createRestockingOrder({
      budget: Number(budget.value),
      items: selectedRows.value.map(r => ({ item_sku: r.sku, quantity: r.quantity }))
    })
    lastOrder.value = order
    // Refresh data but keep the page (and any success message) visible while it reloads
    const fresh = await api.getDemandForecasts()
    forecasts.value = fresh
  } catch (err) {
    const detail = err.response?.data?.detail
    // 422 returns a list of validation issues; 400 returns a string
    const message = Array.isArray(detail)
      ? detail.map(d => d.msg).join('; ')
      : (detail || err.message)
    submitError.value = t('restocking.failed', { message })
  } finally {
    submitting.value = false
  }
}

onMounted(loadData)
</script>

<template>
  <div class="restocking">
    <div class="page-header">
      <h2>{{ t('restocking.title') }}</h2>
      <p>{{ t('restocking.description') }}</p>
    </div>

    <div v-if="loading" class="loading">{{ t('common.loading') }}</div>
    <div v-else-if="error" class="error">{{ error }}</div>
    <div v-else>
      <div class="card budget-card">
        <div class="budget-header">
          <div>
            <div class="budget-label">{{ t('restocking.budget') }}</div>
            <div class="budget-hint">{{ t('restocking.budgetHint') }}</div>
          </div>
          <div class="budget-value">{{ money(budget) }}</div>
        </div>
        <input
          v-model.number="budget"
          class="budget-slider"
          type="range"
          :min="BUDGET_MIN"
          :max="BUDGET_MAX"
          :step="BUDGET_STEP"
          :aria-label="t('restocking.budget')"
        />
        <div class="slider-labels">
          <span>{{ t('restocking.min') }} {{ money(BUDGET_MIN) }}</span>
          <span>{{ t('restocking.max') }} {{ money(BUDGET_MAX) }}</span>
        </div>
      </div>

      <div class="stats-grid">
        <div class="stat-card info">
          <div class="stat-label">{{ t('restocking.stats.budget') }}</div>
          <div class="stat-value">{{ money(budget) }}</div>
        </div>
        <div class="stat-card success">
          <div class="stat-label">{{ t('restocking.stats.allocated') }}</div>
          <div class="stat-value">{{ money(allocated) }}</div>
        </div>
        <div class="stat-card warning">
          <div class="stat-label">{{ t('restocking.stats.remaining') }}</div>
          <div class="stat-value">{{ money(remaining) }}</div>
        </div>
        <div class="stat-card">
          <div class="stat-label">{{ t('restocking.stats.items') }}</div>
          <div class="stat-value">{{ selectedRows.length }}</div>
        </div>
        <div class="stat-card">
          <div class="stat-label">{{ t('restocking.stats.leadTime') }}</div>
          <div class="stat-value">{{ t('restocking.daysValue', { count: leadTime }) }}</div>
        </div>
      </div>

      <div v-if="lastOrder" class="notice success-notice" role="status">
        <strong>{{ t('restocking.successTitle') }}</strong>
        <span>{{ t('restocking.successDetail', { number: lastOrder.order_number, date: formatDate(lastOrder.expected_delivery) }) }}</span>
        <router-link to="/orders">{{ t('restocking.viewOrders') }}</router-link>
      </div>
      <div v-if="submitError" class="error" role="alert">{{ submitError }}</div>

      <div class="card">
        <div class="card-header recs-header">
          <h3 class="card-title">{{ t('restocking.recommendations') }} ({{ recommendations.length }})</h3>
          <div class="place-order">
            <span v-if="overBudget" class="over-budget">{{ t('restocking.overBudget') }}</span>
            <button type="button" class="place-order-btn" :disabled="!canSubmit" @click="placeOrder">
              {{ submitting ? t('restocking.submitting') : t('restocking.placeOrder') }}
            </button>
          </div>
        </div>

        <div v-if="recommendations.length === 0" class="empty-state">
          {{ plan.candidateCount === 0 ? t('restocking.emptyNoShortfall') : t('restocking.emptyBudget') }}
        </div>
        <RestockRecommendationsTable
          v-else
          :rows="recommendations"
          :selected-skus="selectedSkus"
          @toggle="toggleSku"
          @toggle-all="toggleAll"
        />

        <div v-if="unfunded.length > 0" class="unfunded-note">
          <div class="unfunded-title">{{ t('restocking.unfundedTitle') }}</div>
          <ul>
            <li v-for="item in unfunded" :key="item.sku">
              {{ t('restocking.unfundedItem', { name: item.name, sku: item.sku, shortfall: item.shortfall.toLocaleString() }) }}
            </li>
          </ul>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.budget-card {
  padding: var(--space-6);
  margin-bottom: var(--space-6);
}

.budget-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-end;
  gap: var(--space-4);
  margin-bottom: var(--space-4);
}

.budget-label {
  font-size: 0.875rem;
  font-weight: 600;
  color: var(--color-text-muted);
  text-transform: uppercase;
  letter-spacing: 0.05em;
}

.budget-hint {
  font-size: 0.813rem;
  color: var(--color-text-muted);
  margin-top: var(--space-1);
}

.budget-value {
  font-size: 2.25rem;
  font-weight: 700;
  color: var(--color-text);
  letter-spacing: -0.025em;
}

.budget-slider {
  width: 100%;
  accent-color: var(--color-accent);
  cursor: pointer;
}

.slider-labels {
  display: flex;
  justify-content: space-between;
  margin-top: var(--space-2);
  font-size: 0.813rem;
  color: var(--color-text-muted);
}

.recs-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: var(--space-4);
}

.place-order {
  display: flex;
  align-items: center;
  gap: var(--space-4);
}

.place-order-btn {
  background: var(--color-accent);
  color: #ffffff;
  border: none;
  border-radius: var(--radius-md);
  padding: 0.625rem 1.25rem;
  font-size: 0.938rem;
  font-weight: 600;
  cursor: pointer;
  transition: background 0.2s ease;
}

.place-order-btn:hover:not(:disabled) {
  background: var(--color-accent-hover);
}

.place-order-btn:disabled {
  background: var(--color-border-strong);
  color: var(--color-text-muted);
  cursor: not-allowed;
}

.over-budget {
  color: var(--color-danger-text);
  font-size: 0.875rem;
}

.empty-state {
  padding: 3rem 1.5rem;
  text-align: center;
  color: var(--color-text-muted);
  font-size: 0.938rem;
}

.notice {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-3);
  padding: var(--space-4);
  border-radius: var(--radius-md);
  margin-bottom: var(--space-6);
  font-size: 0.938rem;
}

.success-notice {
  background: #f0fdf4;
  border: 1px solid #bbf7d0;
  color: var(--color-success-text);
}

.success-notice a {
  color: var(--color-accent);
  font-weight: 600;
}

.unfunded-note {
  border-top: 1px solid var(--color-border);
  padding: var(--space-4) var(--space-6);
  background: var(--color-surface-muted);
  font-size: 0.875rem;
  color: var(--color-text-secondary);
}

.unfunded-title {
  font-weight: 600;
  color: var(--color-text);
  margin-bottom: var(--space-2);
}

.unfunded-note ul {
  margin-left: var(--space-5);
}
</style>
