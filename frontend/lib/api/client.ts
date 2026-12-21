import { ApiError, normalizeApiDetail } from '@/lib/api/errors'

export const DEFAULT_API_BASE_URL = 'http://127.0.0.1:8000/api/v1'
export const API_TIMEOUT_MS = 15_000

export function getApiBaseUrl() {
  return (process.env.NEXT_PUBLIC_API_URL || DEFAULT_API_BASE_URL).replace(/\/+$/, '')
}

function isFormData(body: BodyInit | null | undefined): body is FormData {
  return typeof FormData !== 'undefined' && body instanceof FormData
}

function uploadWithProgress(url: string, init: RequestInit, headers: Headers, controller: AbortController, onUploadComplete: () => void) {
  return new Promise<Response>((resolve, reject) => {
    const xhr = new XMLHttpRequest()
    xhr.open(init.method ?? 'GET', url)
    headers.forEach((value, key) => xhr.setRequestHeader(key, value))
    const abort = () => xhr.abort()
    const removeAbortListener = () => controller.signal.removeEventListener('abort', abort)
    controller.signal.addEventListener('abort', abort, { once: true })
    xhr.upload.addEventListener('load', onUploadComplete, { once: true })
    if (controller.signal.aborted) {
      removeAbortListener()
      reject(new DOMException('The request was aborted.', 'AbortError'))
      return
    }
    xhr.onerror = () => { removeAbortListener(); reject(new TypeError('Network error')) }
    xhr.onabort = () => { removeAbortListener(); reject(new DOMException('The request was aborted.', 'AbortError')) }
    xhr.onload = () => {
      removeAbortListener()
      const responseHeaders = new Headers()
      try {
        xhr.getAllResponseHeaders().trim().split(/[\r\n]+/).filter(Boolean).forEach((line) => {
          const separator = line.indexOf(':')
          if (separator > 0) responseHeaders.append(line.slice(0, separator).trim(), line.slice(separator + 1).trim())
        })
        const body = [204, 205, 304].includes(xhr.status) ? null : xhr.responseText
        resolve(new Response(body, { status: xhr.status, statusText: xhr.statusText, headers: responseHeaders }))
      } catch (error) {
        reject(error)
      }
    }
    xhr.send(init.body as FormData)
  })
}

export async function request<T>(path: string, init: RequestInit = {}, baseUrl = getApiBaseUrl(), timeoutMs = API_TIMEOUT_MS, timeoutMessage?: string, onUploadComplete?: () => void): Promise<T> {
  const headers = new Headers(init.headers)
  if (init.body !== undefined && !isFormData(init.body) && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json')
  }

  const controller = new AbortController()
  let didTimeout = false
  const timeout = setTimeout(() => { didTimeout = true; controller.abort() }, timeoutMs)
  const abortFromCaller = () => controller.abort()
  if (init.signal?.aborted) controller.abort()
  else init.signal?.addEventListener('abort', abortFromCaller, { once: true })

  try {
    const url = `${baseUrl}${path.startsWith('/') ? path : `/${path}`}`
    const response = onUploadComplete && isFormData(init.body)
      ? await uploadWithProgress(url, init, headers, controller, onUploadComplete)
      : await fetch(url, { ...init, headers, signal: controller.signal })

    if (response.status === 204) return undefined as T

    const raw = await response.text()
    let body: unknown
    try {
      body = raw ? JSON.parse(raw) : undefined
    } catch {
      body = raw
    }

    if (!response.ok) {
      const payload = body && typeof body === 'object' ? body as { detail?: unknown; message?: unknown; error?: { message?: unknown } } : null
      const detail = normalizeApiDetail(payload?.detail)
      const message = detail ?? (typeof payload?.error?.message === 'string' ? payload.error.message : undefined) ?? (typeof payload?.message === 'string' ? payload.message : undefined) ?? `Erreur API (${response.status}).`
      throw new ApiError(message, response.status, body)
    }

    return body as T
  } catch (error) {
    if (error instanceof ApiError) throw error
    if (didTimeout) {
      throw new ApiError(timeoutMessage ?? `L’API n’a pas répondu sous ${Math.ceil(timeoutMs / 1000)} secondes.`, 0, error, true)
    }
    if (controller.signal.aborted) {
      throw new ApiError('La requête a été annulée.', 0, error, true)
    }
    throw new ApiError('Impossible de joindre l’API. Vérifiez l’URL et la disponibilité du backend.', 0, error, true)
  } finally {
    clearTimeout(timeout)
    init.signal?.removeEventListener('abort', abortFromCaller)
  }
}

export async function testApiConnection(baseUrl = getApiBaseUrl()) {
  return request<unknown>('/ai/status', {}, baseUrl.replace(/\/+$/, ''), 8_000)
}
