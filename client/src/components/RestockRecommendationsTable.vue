<script setup>
import { computed } from 'vue'
import { useI18n } from '../composables/useI18n'
import { formatCurrency, formatCurrencyWithDecimals } from '../utils/currency'

const props = defineProps({
  rows: { type: Array, required: true },
  selectedSkus: { type: Array, required: true }
})
const emit = defineEmits(['toggle', 'toggle-all'])

const { t, currentCurrency, translateProductName } = useI18n()

const selectedSet = computed(() => new Set(props.selectedSkus))
const allSelected = computed(() => props.rows.length > 0 && props.rows.every(r => selectedSet.value.has(r.sku)))

const money = (amount) => formatCurrency(amount, currentCurrency.value)
const unitMoney = (amount) => formatCurrencyWithDecimals(amount, currentCurrency.value, 2)
</script>

<template>
  <div class="table-container">
    <table class="restock-table">
      <thead>
        <tr>
          <th class="col-check">
            <input
              type="checkbox"
              :checked="allSelected"
              :aria-label="t('restocking.selectAll')"
              @change="emit('toggle-all', $event.target.checked)"
            />
          </th>
          <th>{{ t('restocking.table.item') }}</th>
          <th>{{ t('restocking.table.trend') }}</th>
          <th class="num">{{ t('restocking.table.onHand') }}</th>
          <th class="num">{{ t('restocking.table.forecast') }}</th>
          <th class="num">{{ t('restocking.table.shortfall') }}</th>
          <th class="num">{{ t('restocking.table.quantity') }}</th>
          <th class="num">{{ t('restocking.table.unitCost') }}</th>
          <th class="num">{{ t('restocking.table.lineCost') }}</th>
          <th class="num">{{ t('restocking.table.leadTime') }}</th>
          <th>{{ t('restocking.table.coverage') }}</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="row in rows" :key="row.sku" :class="{ unselected: !selectedSet.has(row.sku) }">
          <td class="col-check">
            <input
              type="checkbox"
              :checked="selectedSet.has(row.sku)"
              :aria-label="t('restocking.selectItem', { name: row.name })"
              @change="emit('toggle', row.sku)"
            />
          </td>
          <td>
            <div class="item-title">{{ translateProductName(row.name) }}</div>
            <div class="item-sku">{{ row.sku }}</div>
          </td>
          <td><span :class="['badge', row.trend]">{{ t(`trends.${row.trend}`) }}</span></td>
          <td class="num">{{ row.onHand.toLocaleString() }}</td>
          <td class="num">{{ row.forecast.toLocaleString() }}</td>
          <td class="num">{{ row.shortfall.toLocaleString() }}</td>
          <td class="num"><strong>{{ row.quantity.toLocaleString() }}</strong></td>
          <td class="num">{{ unitMoney(row.unitCost) }}</td>
          <td class="num"><strong>{{ unitMoney(row.lineCents / 100) }}</strong></td>
          <td class="num">{{ t('restocking.daysValue', { count: row.leadTime }) }}</td>
          <td>
            <span :class="['badge', row.coverage === 'full' ? 'success' : 'warning']">
              {{ t(row.coverage === 'full' ? 'restocking.full' : 'restocking.partial') }}
            </span>
          </td>
        </tr>
      </tbody>
    </table>
  </div>
</template>

<style scoped>
.restock-table {
  width: 100%;
}

.num {
  text-align: right;
  white-space: nowrap;
}

.col-check {
  width: 40px;
}

.col-check input {
  cursor: pointer;
  accent-color: var(--color-accent);
}

.item-title {
  font-weight: 600;
  color: var(--color-text);
}

.item-sku {
  font-size: 0.813rem;
  color: var(--color-text-muted);
}

/* Dim rows the user has unticked so totals visibly exclude them */
tr.unselected td {
  opacity: 0.5;
}

tr.unselected td.col-check {
  opacity: 1;
}
</style>
