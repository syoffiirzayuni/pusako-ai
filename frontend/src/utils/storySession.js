const STORAGE_KEY = 'pusako_active_story_id'
const EVENT_NAME = 'pusako-story-session-change'

export function getActiveStoryId() {
  try {
    const raw = window.sessionStorage.getItem(STORAGE_KEY)
    if (!raw) return null
    const parsed = Number(raw)
    return Number.isInteger(parsed) && parsed > 0 ? parsed : null
  } catch {
    return null
  }
}

export function setActiveStoryId(storyId) {
  try {
    if (Number.isInteger(storyId) && storyId > 0) {
      window.sessionStorage.setItem(STORAGE_KEY, String(storyId))
    } else {
      window.sessionStorage.removeItem(STORAGE_KEY)
    }
    window.dispatchEvent(new CustomEvent(EVENT_NAME, { detail: { storyId: storyId ?? null } }))
  } catch {
    // Ignore storage errors in restricted contexts.
  }
}

export function clearActiveStoryId() {
  setActiveStoryId(null)
}

export function subscribeActiveStoryId(listener) {
  const handleCustom = (event) => {
    listener(event.detail?.storyId ?? getActiveStoryId())
  }
  const handleStorage = (event) => {
    if (event.key === STORAGE_KEY) {
      listener(getActiveStoryId())
    }
  }
  window.addEventListener(EVENT_NAME, handleCustom)
  window.addEventListener('storage', handleStorage)
  return () => {
    window.removeEventListener(EVENT_NAME, handleCustom)
    window.removeEventListener('storage', handleStorage)
  }
}
