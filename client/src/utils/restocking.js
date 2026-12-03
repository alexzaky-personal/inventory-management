// Pure restocking recommendation logic (kept separate from the view so it is easy to reason about).
// All money math is done in integer cents to avoid floating point drift (unit costs like 18.99).

const toCents = (value) => Math.round(Number(value) * 100)

/**
 * Build restocking recommendations from demand forecasts for a given budget (whole currency units, USD).
 * Returns { recommendations, unfunded } where each recommendation carries line cost in cents.
 */
export function buildRecommendations(forecasts, budget) {
  const candidates = []
  for (const f of forecasts) {
    const unitCents = toCents(f.unit_cost)
    const shortfall = Number(f.forecasted_demand) - Number(f.quantity_on_hand)
    // Skip malformed rows and items that are not short (shortfall must be > 0).
    if (!Number.isFinite(unitCents) || unitCents <= 0 || !Number.isFinite(shortfall) || shortfall <= 0) continue
    candidates.push({ ...f, shortfall, unitCents })
  }

  // Priority: items with an 'increasing' trend come first; within the same group,
  // larger shortfall first; if still tied, SKU ascending so the order is deterministic.
  candidates.sort((a, b) => {
    const aInc = a.trend === 'increasing' ? 0 : 1
    const bInc = b.trend === 'increasing' ? 0 : 1
    if (aInc !== bInc) return aInc - bInc
    if (b.shortfall !== a.shortfall) return b.shortfall - a.shortfall
    return String(a.item_sku).localeCompare(String(b.item_sku))
  })

  let remaining = Math.max(0, Math.round(budget * 100))
  const recommendations = []
  const unfunded = []

  for (const item of candidates) {
    const fullCost = item.shortfall * item.unitCents
    let quantity = 0
    let coverage = 'full'
    if (fullCost <= remaining) {
      quantity = item.shortfall
    } else {
      // Partial: buy as many whole units as the remaining budget allows, then keep walking
      // the list because a cheaper later item may still fit in what is left.
      quantity = Math.floor(remaining / item.unitCents)
      coverage = 'partial'
    }

    if (quantity >= 1) {
      const lineCents = quantity * item.unitCents
      remaining -= lineCents
      recommendations.push({
        sku: item.item_sku,
        name: item.item_name,
        trend: item.trend,
        onHand: item.quantity_on_hand,
        forecast: item.forecasted_demand,
        shortfall: item.shortfall,
        quantity,
        unitCost: item.unit_cost,
        lineCents,
        leadTime: item.lead_time_days,
        coverage
      })
    } else {
      unfunded.push({ sku: item.item_sku, name: item.item_name, shortfall: item.shortfall })
    }
  }

  return { recommendations, unfunded, candidateCount: candidates.length }
}
