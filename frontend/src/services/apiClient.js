const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000'
).replace(/\/+$/, '')

function formatApiError(response, payload) {
  const detail = payload?.detail ?? payload?.message
  let message = ''

  if (typeof detail === 'string') {
    message = detail
  } else if (Array.isArray(detail)) {
    message = detail
      .map((item) => item?.msg ?? JSON.stringify(item))
      .join('; ')
  } else if (detail && typeof detail === 'object') {
    message = detail.message ?? JSON.stringify(detail)
  }

  if (response.status === 502) {
    return `Layanan AI/Ollama gagal (${response.status}): ${message || response.statusText}`
  }

  if (response.status >= 500) {
    return `Backend atau database mengembalikan kesalahan (${response.status}): ${message || response.statusText}`
  }

  return `Permintaan API gagal (${response.status} ${response.statusText})${message ? `: ${message}` : '.'}`
}

export async function apiRequest(path, options = {}) {
  let response
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      ...options,
      headers: {
        Accept: 'application/json',
        ...(options.body ? { 'Content-Type': 'application/json' } : {}),
        ...options.headers,
      },
    })
  } catch (error) {
    if (error instanceof TypeError) {
      throw new Error(
        `Backend tidak dapat dihubungi di ${API_BASE_URL}. Pastikan FastAPI aktif dan alamat/CORS telah dikonfigurasi.`,
      )
    }
    throw error
  }

  if (!response.ok) {
    const responseText = await response.text()
    let payload
    try {
      payload = responseText ? JSON.parse(responseText) : null
    } catch (error) {
      if (!(error instanceof SyntaxError)) throw error
    }
    throw new Error(formatApiError(response, payload))
  }

  if (response.status === 204) {
    return null
  }

  return response.json()
}
