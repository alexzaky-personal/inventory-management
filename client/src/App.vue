<template>
  <div class="app" :class="{ 'sidebar-dragging': dragWidth !== null }" :style="{ '--sidebar-offset': sidebarOffset }">
    <AppSidebar />

    <div class="app-main">
      <header class="topbar">
        <!-- Small screens only: the drag handle is hidden there, so this opens the overlay sidebar -->
        <button
          v-if="isSmallScreen"
          ref="menuButton"
          type="button"
          class="menu-button"
          :aria-label="t('nav.openMenu')"
          :title="t('nav.openMenu')"
          :aria-expanded="isOverlay ? 'true' : 'false'"
          @click="toggle"
        >
          <svg
            viewBox="0 0 24 24"
            width="20"
            height="20"
            fill="none"
            stroke="currentColor"
            stroke-width="1.75"
            stroke-linecap="round"
            stroke-linejoin="round"
            aria-hidden="true"
          >
            <path d="M4 6h16 M4 12h16 M4 18h16" />
          </svg>
        </button>
        <LanguageSwitcher />
        <ProfileMenu
          @show-profile-details="showProfileDetails = true"
          @show-tasks="showTasks = true"
        />
      </header>
      <!-- The token usage page ignores the four global filters, so hide the bar there -->
      <FilterBar v-if="showFilterBar" />
      <main class="main-content">
        <router-view />
      </main>
    </div>

    <ProfileDetailsModal
      :is-open="showProfileDetails"
      @close="showProfileDetails = false"
    />

    <TasksModal
      :is-open="showTasks"
      :tasks="tasks"
      @close="showTasks = false"
      @add-task="addTask"
      @delete-task="deleteTask"
      @toggle-task="toggleTask"
    />
  </div>
</template>

<script>
import { ref, onMounted, computed, watch, nextTick } from 'vue'
import { useRoute } from 'vue-router'
import { api } from './api'
import { useAuth } from './composables/useAuth'
import { useI18n } from './composables/useI18n'
import FilterBar from './components/FilterBar.vue'
import ProfileMenu from './components/ProfileMenu.vue'
import ProfileDetailsModal from './components/ProfileDetailsModal.vue'
import TasksModal from './components/TasksModal.vue'
import LanguageSwitcher from './components/LanguageSwitcher.vue'
import AppSidebar from './components/AppSidebar.vue'
import { useSidebar } from './composables/useSidebar'

export default {
  name: 'App',
  components: {
    FilterBar,
    ProfileMenu,
    ProfileDetailsModal,
    TasksModal,
    LanguageSwitcher,
    AppSidebar
  },
  setup() {
    const { currentUser } = useAuth()
    const { t } = useI18n()
    // The shell owns the breakpoint listener; the sidebar component shares the same state
    const { isRailLayout, dragWidth, isSmallScreen, isOverlay, toggle } = useSidebar({ track: true })
    const menuButton = ref(null)
    // Move focus into the overlay when it opens and back to the menu button when it closes.
    // After a breakpoint resize the button is gone (v-if), so the null check skips the restore.
    watch(isOverlay, async (open) => {
      await nextTick()
      if (open) document.querySelector('.sidebar.overlay .sidebar-close')?.focus()
      else menuButton.value?.focus()
    })
    // While dragging, the offset follows the pointer in px through the same CSS variable
    const sidebarOffset = computed(() => {
      if (dragWidth.value !== null) return `${dragWidth.value}px`
      return isRailLayout.value ? 'var(--sidebar-width-collapsed)' : 'var(--sidebar-width)'
    })
    const route = useRoute()
    const showFilterBar = computed(() => route.path !== '/tokens')
    const showProfileDetails = ref(false)
    const showTasks = ref(false)
    const apiTasks = ref([])

    // Merge mock tasks from currentUser with API tasks
    const tasks = computed(() => {
      return [...currentUser.value.tasks, ...apiTasks.value]
    })

    const loadTasks = async () => {
      try {
        apiTasks.value = await api.getTasks()
      } catch (err) {
        console.error('Failed to load tasks:', err)
      }
    }

    const addTask = async (taskData) => {
      try {
        const newTask = await api.createTask(taskData)
        // Add new task to the beginning of the array
        apiTasks.value.unshift(newTask)
      } catch (err) {
        console.error('Failed to add task:', err)
      }
    }

    const deleteTask = async (taskId) => {
      try {
        // Check if it's a mock task (from currentUser)
        const isMockTask = currentUser.value.tasks.some(t => t.id === taskId)

        if (isMockTask) {
          // Remove from mock tasks
          const index = currentUser.value.tasks.findIndex(t => t.id === taskId)
          if (index !== -1) {
            currentUser.value.tasks.splice(index, 1)
          }
        } else {
          // Remove from API tasks
          await api.deleteTask(taskId)
          apiTasks.value = apiTasks.value.filter(t => t.id !== taskId)
        }
      } catch (err) {
        console.error('Failed to delete task:', err)
      }
    }

    const toggleTask = async (taskId) => {
      try {
        // Check if it's a mock task (from currentUser)
        const mockTask = currentUser.value.tasks.find(t => t.id === taskId)

        if (mockTask) {
          // Toggle mock task status
          mockTask.status = mockTask.status === 'pending' ? 'completed' : 'pending'
        } else {
          // Toggle API task
          const updatedTask = await api.toggleTask(taskId)
          const index = apiTasks.value.findIndex(t => t.id === taskId)
          if (index !== -1) {
            apiTasks.value[index] = updatedTask
          }
        }
      } catch (err) {
        console.error('Failed to toggle task:', err)
      }
    }

    onMounted(loadTasks)

    return {
      t,
      isRailLayout,
      isSmallScreen,
      isOverlay,
      toggle,
      menuButton,
      dragWidth,
      sidebarOffset,
      showFilterBar,
      showProfileDetails,
      showTasks,
      tasks,
      addTask,
      deleteTask,
      toggleTask
    }
  }
}
</script>

<style>
/* ---------- Design tokens ---------- */
:root {
  /* Color: slate palette plus blue accent */
  --color-bg: #f8fafc;
  --color-surface: #ffffff;
  --color-surface-muted: #f8fafc;
  --color-surface-subtle: #f1f5f9;
  --color-border: #e2e8f0;
  --color-border-strong: #cbd5e1;
  --color-text: #0f172a;
  --color-text-body: #1e293b;
  --color-text-secondary: #475569;
  --color-text-muted: #64748b;
  --color-accent: #2563eb;
  --color-accent-hover: #1d4ed8;
  --color-accent-soft: #eff6ff;
  --color-accent-ring: rgba(37, 99, 235, 0.35);

  /* Status colors (soft background + strong text pairs) */
  --color-success: #059669;
  --color-success-bg: #d1fae5;
  --color-success-text: #065f46;
  --color-warning: #ea580c;
  --color-warning-bg: #fed7aa;
  --color-warning-text: #92400e;
  --color-danger: #dc2626;
  --color-danger-bg: #fecaca;
  --color-danger-text: #991b1b;
  --color-info-bg: #dbeafe;
  --color-info-text: #1e40af;
  --color-neutral-bg: #e0e7ff;
  --color-neutral-text: #3730a3;

  /* Spacing: 4px scale */
  --space-1: 4px;
  --space-2: 8px;
  --space-3: 12px;
  --space-4: 16px;
  --space-5: 20px;
  --space-6: 24px;
  --space-7: 28px;
  --space-8: 32px;

  /* Radius */
  --radius-sm: 4px;
  --radius-md: 8px;
  --radius-lg: 12px;

  /* Shadow */
  --shadow-card: 0 1px 2px rgba(15, 23, 42, 0.05);
  --shadow-card-hover: 0 4px 12px rgba(15, 23, 42, 0.08);
  --shadow-popover: 0 10px 25px rgba(15, 23, 42, 0.12);
  --shadow-modal: 0 20px 50px rgba(15, 23, 42, 0.2);

  /* Type scale */
  --text-caption: 0.75rem;
  --text-small: 0.875rem;
  --text-body: 0.938rem;
  --text-section: 1.125rem;
  --text-title: 1.75rem;
  --text-figure: 2.25rem;

  /* Layout */
  --sidebar-width: 240px;
  --sidebar-width-collapsed: 64px;
  --topbar-height: 56px;
  /* No cap: a cap centers the content and leaves empty side margins on large windows, which reads as "rendered smaller" */
  --content-max-width: none;
  --page-padding: var(--space-6);

  /* Layering: dropdowns (1000) and modals (2000) stay above all of these */
  --z-filterbar: 90;
  --z-topbar: 100;
  --z-sidebar: 200;
  --z-sidebar-backdrop: 1400;
  --z-sidebar-overlay: 1500;

  --motion-duration: 0.2s;
}

* {
  margin: 0;
  padding: 0;
  box-sizing: border-box;
}

body {
  font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Oxygen, Ubuntu, Cantarell, sans-serif;
  background: var(--color-bg);
  color: var(--color-text-body);
  -webkit-font-smoothing: antialiased;
  -moz-osx-font-smoothing: grayscale;
}

/* ---------- App shell ---------- */
.app {
  min-height: 100vh;
}

/* Content column sits to the right of the fixed sidebar; --sidebar-offset is set by App.vue */
.app-main {
  margin-left: var(--sidebar-offset, var(--sidebar-width));
  min-width: 0;
  min-height: 100vh;
  display: flex;
  flex-direction: column;
  transition: margin-left var(--motion-duration) ease;
}

/* No easing mid-drag: the content must track the pointer 1:1 (the snap on release still animates) */
.app.sidebar-dragging .app-main {
  transition: none;
}

/* No overflow on this column so dropdowns are never clipped */
.topbar {
  height: var(--topbar-height);
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: var(--space-3);
  padding: 0 var(--page-padding);
  background: var(--color-surface);
  border-bottom: 1px solid var(--color-border);
  position: sticky;
  top: 0;
  z-index: var(--z-topbar);
}

/* Pinned to the left edge; the rest of the bar stays right-aligned */
.menu-button {
  margin-right: auto;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 40px;
  height: 40px;
  border: 1px solid transparent;
  border-radius: var(--radius-md);
  background: transparent;
  color: var(--color-text-muted);
  cursor: pointer;
  transition: background-color var(--motion-duration) ease, color var(--motion-duration) ease;
}

.menu-button:hover {
  background: var(--color-surface-subtle);
  color: var(--color-text);
}

.main-content {
  flex: 1;
  width: 100%;
  max-width: var(--content-max-width);
  margin: 0 auto;
  padding: var(--space-6) var(--page-padding);
}

@media (max-width: 640px) {
  :root {
    --page-padding: var(--space-4);
  }
}

@media (prefers-reduced-motion: reduce) {
  .app-main {
    transition: none;
  }
}

/* ---------- Shared focus ring ---------- */
:where(a, button, input, select, textarea, summary):focus-visible {
  outline: 2px solid var(--color-accent);
  outline-offset: 2px;
}

/* ---------- Page header ---------- */
.page-header {
  margin-bottom: var(--space-6);
}

.page-header h2 {
  font-size: var(--text-title);
  font-weight: 700;
  color: var(--color-text);
  margin-bottom: var(--space-1);
  letter-spacing: -0.025em;
}

.page-header p {
  color: var(--color-text-muted);
  font-size: var(--text-body);
}

/* ---------- Stat cards ---------- */
.stats-grid {
  display: grid;
  /* min() lets the grid collapse to one column on very narrow screens */
  grid-template-columns: repeat(auto-fit, minmax(min(280px, 100%), 1fr));
  gap: var(--space-5);
  margin-bottom: var(--space-6);
}

.stat-card {
  background: var(--color-surface);
  padding: var(--space-5);
  border-radius: var(--radius-lg);
  border: 1px solid var(--color-border);
  box-shadow: var(--shadow-card);
  transition: border-color var(--motion-duration) ease, box-shadow var(--motion-duration) ease;
}

.stat-card:hover {
  border-color: var(--color-border-strong);
  box-shadow: var(--shadow-card-hover);
}

.stat-label {
  color: var(--color-text-muted);
  font-size: var(--text-small);
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.04em;
  margin-bottom: var(--space-2);
}

.stat-value {
  font-size: var(--text-figure);
  font-weight: 700;
  color: var(--color-text);
  letter-spacing: -0.025em;
  font-variant-numeric: tabular-nums;
}

.stat-card.warning .stat-value {
  color: var(--color-warning);
}

.stat-card.success .stat-value {
  color: var(--color-success);
}

.stat-card.danger .stat-value {
  color: var(--color-danger);
}

.stat-card.info .stat-value {
  color: var(--color-accent);
}

/* ---------- Cards ---------- */
.card {
  background: var(--color-surface);
  border-radius: var(--radius-lg);
  padding: var(--space-5);
  border: 1px solid var(--color-border);
  box-shadow: var(--shadow-card);
  margin-bottom: var(--space-5);
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: var(--space-2);
  margin-bottom: var(--space-4);
  padding-bottom: var(--space-3);
  border-bottom: 1px solid var(--color-border);
}

.card-title {
  font-size: var(--text-section);
  font-weight: 700;
  color: var(--color-text);
  letter-spacing: -0.025em;
}

/* ---------- Tables ---------- */
/* Tables scroll horizontally inside their card instead of overflowing the page */
.table-container {
  overflow-x: auto;
  max-width: 100%;
}

table {
  width: 100%;
  border-collapse: collapse;
}

thead {
  background: var(--color-surface-muted);
  border-top: 1px solid var(--color-border);
  border-bottom: 1px solid var(--color-border);
}

th {
  text-align: left;
  padding: var(--space-2) var(--space-3);
  font-weight: 600;
  color: var(--color-text-secondary);
  font-size: var(--text-caption);
  text-transform: uppercase;
  letter-spacing: 0.05em;
}

td {
  padding: var(--space-3);
  border-top: 1px solid var(--color-surface-subtle);
  color: #334155;
  font-size: var(--text-small);
  font-variant-numeric: tabular-nums;
}

tbody tr {
  transition: background-color 0.15s ease;
}

tbody tr:hover {
  background: var(--color-surface-muted);
}

/* ---------- Badges ---------- */
.badge {
  display: inline-block;
  padding: var(--space-1) var(--space-3);
  border-radius: var(--radius-md);
  font-size: var(--text-caption);
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.025em;
  white-space: nowrap;
}

.badge.success,
.badge.increasing {
  background: var(--color-success-bg);
  color: var(--color-success-text);
}

.badge.warning,
.badge.medium {
  background: var(--color-warning-bg);
  color: var(--color-warning-text);
}

.badge.danger,
.badge.decreasing,
.badge.high {
  background: var(--color-danger-bg);
  color: var(--color-danger-text);
}

.badge.info,
.badge.low {
  background: var(--color-info-bg);
  color: var(--color-info-text);
}

.badge.stable {
  background: var(--color-neutral-bg);
  color: var(--color-neutral-text);
}

/* ---------- Buttons ---------- */
.btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: var(--space-2);
  padding: var(--space-2) var(--space-4);
  border-radius: var(--radius-md);
  border: 1px solid transparent;
  font-family: inherit;
  font-size: var(--text-small);
  font-weight: 600;
  cursor: pointer;
  transition: background-color var(--motion-duration) ease, border-color var(--motion-duration) ease;
}

.btn-primary {
  background: var(--color-accent);
  color: #ffffff;
}

.btn-primary:hover:not(:disabled) {
  background: var(--color-accent-hover);
}

.btn-neutral {
  background: var(--color-surface);
  color: var(--color-text-secondary);
  border-color: var(--color-border-strong);
}

.btn-neutral:hover:not(:disabled) {
  background: var(--color-surface-muted);
  color: var(--color-text);
}

.btn:disabled {
  background: var(--color-border-strong);
  border-color: transparent;
  color: var(--color-text-muted);
  cursor: not-allowed;
}

/* ---------- Form controls (zero specificity so component styles still win) ---------- */
:where(select, input[type='text'], input[type='search'], input[type='number'], input[type='date'], input[type='email'], textarea) {
  font-family: inherit;
  font-size: var(--text-small);
  color: var(--color-text);
  background: var(--color-surface);
  border: 1px solid var(--color-border-strong);
  border-radius: var(--radius-md);
  padding: var(--space-2) var(--space-3);
}

/* Native select arrows sit against the edge with browser-dependent spacing.
   Drop the native arrow and draw a chevron inset 12px from the right edge.
   Uses background-image/-color longhands: a component's `background:` shorthand
   would reset the chevron, so components must use `background-color` and
   set their own padding-right (>= 2rem) so text never overlaps the chevron. */
:where(select:not([multiple])) {
  -webkit-appearance: none;
  appearance: none;
  background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 20 20' fill='none' stroke='%2364748b' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='M5 8l5 5 5-5'/%3E%3C/svg%3E");
  background-repeat: no-repeat;
  background-position: right 12px center;
  background-size: 16px 16px;
  padding-right: 2rem;
}

:where(select, input, textarea):focus-visible {
  outline: 2px solid var(--color-accent);
  outline-offset: 1px;
}

:where(input[type='range'], input[type='checkbox'], input[type='radio']) {
  accent-color: var(--color-accent);
}

/* ---------- Loading and error states ---------- */
.loading {
  text-align: center;
  padding: var(--space-8) var(--space-6);
  color: var(--color-text-muted);
  font-size: var(--text-body);
}

.error {
  background: #fef2f2;
  border: 1px solid var(--color-danger-bg);
  color: var(--color-danger-text);
  padding: var(--space-4);
  border-radius: var(--radius-md);
  margin: var(--space-4) 0;
  font-size: var(--text-body);
}
</style>
