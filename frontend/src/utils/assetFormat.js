export function extractOriginText(value) {
  if (value == null || value === '') return ''
  if (typeof value === 'string') {
    const trimmed = value.trim()
    if (trimmed.startsWith('{') && trimmed.endsWith('}')) {
      try {
        const parsed = JSON.parse(trimmed)
        if (parsed && typeof parsed === 'object' && !Array.isArray(parsed)) {
          const parts = [
            typeof parsed.origin === 'string' && parsed.origin.trim()
              ? parsed.origin.trim()
              : null,
            typeof parsed.evidence === 'string' && parsed.evidence.trim()
              ? `Bukti: “${parsed.evidence.trim()}”`
              : null,
            parsed.classification && typeof parsed.classification === 'object' && typeof parsed.classification.summary === 'string' && parsed.classification.summary.trim()
              ? `Analisis AI: ${parsed.classification.summary.trim()}`
              : null,
          ].filter(Boolean)
          if (parts.length > 0) return parts.join(' · ')
        }
      } catch {
        return trimmed
      }
    }
    return trimmed
  }
  return String(value)
}

export function extractOriginPlainText(value) {
  if (value == null || value === '') return ''
  if (typeof value === 'string') {
    const trimmed = value.trim()
    if (trimmed.startsWith('{') && trimmed.endsWith('}')) {
      try {
        const parsed = JSON.parse(trimmed)
        if (parsed && typeof parsed === 'object' && !Array.isArray(parsed)) {
          return [parsed.origin, parsed.evidence]
            .filter((part) => typeof part === 'string' && part.trim())
            .join('. ')
        }
      } catch {
        return trimmed
      }
    }
    return trimmed
  }
  return String(value)
}
