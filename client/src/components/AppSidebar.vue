<script setup>
import { computed, watch, onUnmounted } from 'vue'
import { useRoute } from 'vue-router'
import { useI18n } from '../composables/useI18n'
import { useSidebar } from '../composables/useSidebar'

const { t } = useI18n()
const route = useRoute()
const { isCollapsed, isOverlay, isSmallScreen, dragWidth, setCollapsed, toggle, closeOverlay } = useSidebar()

// One stroke-style icon per link (24x24 grid, drawn as path data, decorative only)
const navItems = [
  {
    to: '/',
    labelKey: 'nav.overview',
    icon: 'M3 3h7v9H3z M14 3h7v5h-7z M14 12h7v9h-7z M3 16h7v5H3z'
  },
  {
    to: '/inventory',
    labelKey: 'nav.inventory',
    icon: 'M21 8l-9-5-9 5v8l9 5 9-5V8z M3.3 7.5L12 12.5l8.7-5 M12 22V12.5'
  },
  {
    to: '/orders',
    labelKey: 'nav.orders',
    icon: 'M9 3h6v4H9z M9 5H6a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7a2 2 0 0 0-2-2h-3 M9 12h6 M9 16h6'
  },
  {
    to: '/spending',
    labelKey: 'nav.finance',
    icon: 'M2 6h20v12H2z M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6z M6 12h.01 M18 12h.01'
  },
  {
    to: '/demand',
    labelKey: 'nav.demandForecast',
    icon: 'M3 17l6-6 4 4 8-8 M15 7h6v6'
  },
  {
    to: '/restocking',
    labelKey: 'nav.restocking',
    icon: 'M3 12a9 9 0 0 1 15-6.7L21 8 M21 3v5h-5 M21 12a9 9 0 0 1-15 6.7L3 16 M3 21v-5h5'
  },
  {
    to: '/reports',
    labelKey: 'nav.reports',
    icon: 'M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z M14 2v6h6 M8 13h8 M8 17h8'
  },
  {
    to: '/tokens',
    labelKey: 'nav.tokenUsage',
    // Bar chart glyph
    icon: 'M4 20V10 M10 20V4 M16 20v-7 M22 20H2'
  }
]

const brandInitial = computed(() => (t('nav.companyName') || '').trim().charAt(0).toUpperCase())

const handleLabel = computed(() =>
  isCollapsed.value ? t('nav.expandSidebar') : t('nav.collapseSidebar')
)

// ---- Drag handle ----
// Drag distance (px) below which a pointer gesture counts as a click, not a drag
const DRAG_THRESHOLD_PX = 3

let drag = null // { startX, startWidth, openWidth, railWidth, moved }

// Labels/centering follow the live width mid-drag so the content never looks squashed
const showExpanded = computed(() => {
  if (dragWidth.value === null || !drag) return !isCollapsed.value
  return dragWidth.value >= (drag.openWidth + drag.railWidth) / 2
})

const readCssPx = (name, fallback) => {
  const value = parseFloat(getComputedStyle(document.documentElement).getPropertyValue(name))
  return Number.isFinite(value) ? value : fallback
}

const setSelectionLocked = (locked) => {
  // Stops the page text from being highlighted while the pointer sweeps across it
  document.body.style.userSelect = locked ? 'none' : ''
}

const endDrag = () => {
  drag = null
  dragWidth.value = null
  setSelectionLocked(false)
}

const onHandleDown = (event) => {
  if (event.button !== 0 || isSmallScreen.value) return
  const openWidth = readCssPx('--sidebar-width', 240)
  const railWidth = readCssPx('--sidebar-width-collapsed', 64)
  drag = {
    startX: event.clientX,
    startWidth: isCollapsed.value ? railWidth : openWidth,
    openWidth,
    railWidth,
    moved: false
  }
  // Capture keeps move/up events coming to the handle even when the cursor leaves the thin strip
  event.currentTarget.setPointerCapture(event.pointerId)
  setSelectionLocked(true)
}

const onHandleMove = (event) => {
  if (!drag) return
  const dx = event.clientX - drag.startX
  if (!drag.moved && Math.abs(dx) < DRAG_THRESHOLD_PX) return
  drag.moved = true
  // Only the live ref changes here; the saved preference is written once, on release,
  // so a cancelled drag cannot leave a half-way state in localStorage.
  dragWidth.value = Math.min(drag.openWidth, Math.max(drag.railWidth, drag.startWidth + dx))
}

const onHandleUp = (event) => {
  if (!drag) return
  if (drag.moved) {
    // Snap to whichever end the edge is closer to (midpoint between rail and open widths)
    setCollapsed(dragWidth.value < (drag.openWidth + drag.railWidth) / 2)
  } else {
    toggle()
  }
  if (event.currentTarget.hasPointerCapture?.(event.pointerId)) {
    event.currentTarget.releasePointerCapture(event.pointerId)
  }
  endDrag()
}

const onHandleKeydown = (event) => {
  if (isSmallScreen.value) return
  if (event.key === 'Enter' || event.key === ' ') {
    event.preventDefault()
    toggle()
  } else if (event.key === 'ArrowLeft') {
    event.preventDefault()
    setCollapsed(true)
  } else if (event.key === 'ArrowRight') {
    event.preventDefault()
    setCollapsed(false)
  }
}

// Close the overlay after navigating (also covers clicking the current route)
watch(() => route.path, closeOverlay)

// Escape closes the overlay; the listener only exists while it is open
const onKeydown = (event) => {
  if (event.key === 'Escape') closeOverlay()
}
watch(isOverlay, (open) => {
  if (open) document.addEventListener('keydown', onKeydown)
  else document.removeEventListener('keydown', onKeydown)
})
onUnmounted(() => {
  document.removeEventListener('keydown', onKeydown)
  endDrag()
})
</script>

<template>
  <div v-if="isOverlay" class="sidebar-backdrop" aria-hidden="true" @click="closeOverlay"></div>

  <aside
    class="sidebar"
    :class="{ collapsed: !showExpanded, overlay: isOverlay, dragging: dragWidth !== null }"
    :style="dragWidth !== null ? { width: dragWidth + 'px' } : null"
  >
    <div class="sidebar-brand">
      <span class="brand-mark" aria-hidden="true">{{ brandInitial }}</span>
      <div v-if="showExpanded" class="brand-text">
        <span class="brand-name">{{ t('nav.companyName') }}</span>
        <span class="brand-subtitle">{{ t('nav.subtitle') }}</span>
      </div>
      <!-- Overlay only: explicit close control, also the initial focus target when the overlay opens -->
      <button
        v-if="isOverlay"
        type="button"
        class="sidebar-close"
        :aria-label="t('nav.closeMenu')"
        :title="t('nav.closeMenu')"
        @click="closeOverlay"
      >
        <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
          <path d="M6 6l12 12 M18 6L6 18" />
        </svg>
      </button>
    </div>

    <nav class="sidebar-nav" :aria-label="t('nav.primaryNavigation')">
      <ul>
        <li v-for="item in navItems" :key="item.to">
          <router-link
            :to="item.to"
            class="nav-link"
            :class="{ active: route.path === item.to }"
            :aria-label="t(item.labelKey)"
            :title="t(item.labelKey)"
            @click="closeOverlay"
          >
            <svg
              class="nav-icon"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              stroke-width="1.75"
              stroke-linecap="round"
              stroke-linejoin="round"
              aria-hidden="true"
            >
              <path :d="item.icon" />
            </svg>
            <span v-if="showExpanded" class="nav-label">{{ t(item.labelKey) }}</span>
          </router-link>
        </li>
      </ul>
    </nav>

    <!-- Grabbable right edge; not offered on small screens, where the rail is fixed -->
    <div
      v-if="!isSmallScreen"
      class="resize-handle"
      :class="{ active: dragWidth !== null }"
      role="separator"
      aria-orientation="vertical"
      aria-valuemin="0"
      aria-valuemax="1"
      :aria-valuenow="isCollapsed ? 0 : 1"
      :aria-label="handleLabel"
      :title="handleLabel"
      tabindex="0"
      @pointerdown="onHandleDown"
      @pointermove="onHandleMove"
      @pointerup="onHandleUp"
      @pointercancel="endDrag"
      @keydown="onHandleKeydown"
    ></div>
  </aside>
</template>

<style scoped>
.sidebar {
  position: fixed;
  top: 0;
  left: 0;
  bottom: 0;
  width: var(--sidebar-width);
  display: flex;
  flex-direction: column;
  background: var(--color-surface);
  border-right: 1px solid var(--color-border);
  z-index: var(--z-sidebar);
  transition: width var(--motion-duration) ease;
  overflow-x: hidden;
}

.sidebar.collapsed {
  width: var(--sidebar-width-collapsed);
}

/* Expanded on a small screen: float above the content instead of pushing it */
.sidebar.overlay {
  z-index: var(--z-sidebar-overlay);
  box-shadow: var(--shadow-popover);
}

.sidebar-backdrop {
  position: fixed;
  inset: 0;
  background: rgba(15, 23, 42, 0.4);
  z-index: var(--z-sidebar-backdrop);
}

.sidebar-brand {
  display: flex;
  align-items: center;
  gap: var(--space-3);
  height: var(--topbar-height);
  padding: 0 var(--space-4);
  border-bottom: 1px solid var(--color-border);
  flex-shrink: 0;
}

.brand-mark {
  width: 32px;
  height: 32px;
  flex-shrink: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: var(--radius-md);
  background: var(--color-accent);
  color: #ffffff;
  font-weight: 700;
  font-size: var(--text-body);
}

.brand-text {
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.brand-name,
.brand-subtitle {
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.brand-name {
  font-size: var(--text-body);
  font-weight: 700;
  color: var(--color-text);
  letter-spacing: -0.015em;
}

.brand-subtitle {
  font-size: var(--text-caption);
  color: var(--color-text-muted);
}

.sidebar-close {
  margin-left: auto;
  flex-shrink: 0;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 32px;
  height: 32px;
  border: none;
  border-radius: var(--radius-md);
  background: transparent;
  color: var(--color-text-muted);
  cursor: pointer;
}

.sidebar-close:hover {
  background: var(--color-surface-subtle);
  color: var(--color-text);
}

.sidebar-nav {
  flex: 1;
  overflow-y: auto;
  padding: var(--space-3);
}

.sidebar-nav ul {
  list-style: none;
  display: flex;
  flex-direction: column;
  gap: var(--space-1);
}

.nav-link {
  display: flex;
  align-items: center;
  gap: var(--space-3);
  width: 100%;
  min-height: 40px;
  padding: var(--space-2) var(--space-3);
  border: none;
  border-radius: var(--radius-md);
  background: transparent;
  color: var(--color-text-muted);
  font-family: inherit;
  font-size: var(--text-body);
  font-weight: 500;
  text-decoration: none;
  cursor: pointer;
  transition: background-color var(--motion-duration) ease, color var(--motion-duration) ease;
}

.nav-link:hover {
  background: var(--color-surface-subtle);
  color: var(--color-text);
}

.nav-link.active {
  background: var(--color-accent-soft);
  color: var(--color-accent);
}

.nav-link:focus-visible {
  outline: 2px solid var(--color-accent);
  outline-offset: 2px;
}

.nav-icon {
  width: 20px;
  height: 20px;
  flex-shrink: 0;
}

.nav-label {
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  text-align: left;
}

/* Rail: center the icons */
.sidebar.collapsed .nav-link {
  justify-content: center;
  padding-left: 0;
  padding-right: 0;
}

.sidebar.collapsed .sidebar-brand {
  justify-content: center;
  padding: 0;
}

/* Width must track the pointer exactly while dragging; the snap on release still eases */
.sidebar.dragging {
  transition: none;
}

.resize-handle {
  position: absolute;
  top: 0;
  right: 0;
  bottom: 0;
  width: 6px;
  cursor: col-resize;
  background: transparent;
  /* Keeps touch drags from scrolling the page */
  touch-action: none;
  transition: background-color var(--motion-duration) ease;
}

.resize-handle:hover,
.resize-handle.active {
  background: var(--color-accent-soft);
  box-shadow: inset -2px 0 0 var(--color-accent);
}

.resize-handle:focus-visible {
  outline: 2px solid var(--color-accent);
  outline-offset: -2px;
}

@media (prefers-reduced-motion: reduce) {
  .sidebar,
  .nav-link,
  .resize-handle {
    transition: none;
  }
}
</style>
