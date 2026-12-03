import { ref, computed, onMounted, onUnmounted } from 'vue'

// Below this viewport width the sidebar is icons-only automatically
export const SIDEBAR_BREAKPOINT_PX = 1024
export const SIDEBAR_STORAGE_KEY = 'sidebar-collapsed'

const MEDIA_QUERY = `(max-width: ${SIDEBAR_BREAKPOINT_PX - 1}px)`

// localStorage can be missing or throw (private mode, blocked storage), so guard every access
const readSavedPreference = () => {
  try {
    return window.localStorage.getItem(SIDEBAR_STORAGE_KEY) === 'true'
  } catch {
    return false
  }
}

const writeSavedPreference = (value) => {
  try {
    window.localStorage.setItem(SIDEBAR_STORAGE_KEY, String(value))
  } catch {
    // Preference simply will not persist
  }
}

const hasMatchMedia = typeof window !== 'undefined' && typeof window.matchMedia === 'function'

// Module-level state so App.vue and AppSidebar.vue share one source of truth
const savedCollapsed = ref(readSavedPreference())
const isSmallScreen = ref(hasMatchMedia ? window.matchMedia(MEDIA_QUERY).matches : false)
const overlayOpen = ref(false)

// Visual state of the sidebar itself: true means icons-only
const isCollapsed = computed(() =>
  isSmallScreen.value ? !overlayOpen.value : savedCollapsed.value
)

// Space reserved for the sidebar in the page layout. On small screens the rail
// is always reserved, and the expanded sidebar floats over the content instead.
const isRailLayout = computed(() => isSmallScreen.value || savedCollapsed.value)

const isOverlay = computed(() => isSmallScreen.value && overlayOpen.value)

const toggle = () => {
  if (isSmallScreen.value) {
    // Small screens never touch the saved preference
    overlayOpen.value = !overlayOpen.value
    return
  }
  savedCollapsed.value = !savedCollapsed.value
  writeSavedPreference(savedCollapsed.value)
}

// Live width in px while the user drags the handle, null otherwise. Deliberately
// separate from savedCollapsed: nothing is persisted until the drag is released,
// so an abandoned or cancelled drag never overwrites the saved preference.
const dragWidth = ref(null)

const setCollapsed = (value) => {
  if (isSmallScreen.value) return
  savedCollapsed.value = value
  writeSavedPreference(value)
}

const closeOverlay = () => {
  overlayOpen.value = false
}

/**
 * Shared sidebar state. Pass { track: true } from exactly one component (the shell)
 * to subscribe to the breakpoint media query for its lifetime.
 */
export function useSidebar({ track = false } = {}) {
  if (track && hasMatchMedia) {
    const mql = window.matchMedia(MEDIA_QUERY)
    const onChange = (event) => {
      isSmallScreen.value = event.matches
      // Crossing the breakpoint in either direction resets the overlay
      overlayOpen.value = false
    }
    onMounted(() => {
      isSmallScreen.value = mql.matches
      mql.addEventListener('change', onChange)
    })
    onUnmounted(() => mql.removeEventListener('change', onChange))
  }

  return {
    isCollapsed,
    isRailLayout,
    isOverlay,
    isSmallScreen,
    dragWidth,
    setCollapsed,
    toggle,
    closeOverlay
  }
}
