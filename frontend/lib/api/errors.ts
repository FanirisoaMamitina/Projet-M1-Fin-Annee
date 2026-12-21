export class ApiError extends Error {
  readonly status: number
  readonly isNetworkError: boolean
  readonly details: unknown

  constructor(message: string, status = 0, details?: unknown, isNetworkError = false) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.details = details
    this.isNetworkError = isNetworkError
  }
}

export function formatApiError(error: unknown): string {
  if (error instanceof ApiError) return error.message
  if (error instanceof Error) return error.message
  return 'Une erreur inattendue est survenue.'
}

export function normalizeApiDetail(detail: unknown): string | undefined {
  if (typeof detail === 'string') return detail
  if (!Array.isArray(detail)) return undefined

  const messages = detail.map((entry) => {
    if (!entry || typeof entry !== 'object') return undefined
    const item = entry as { loc?: unknown[]; msg?: unknown }
    const location = Array.isArray(item.loc) ? item.loc.slice(1).join(' · ') : ''
    const message = typeof item.msg === 'string' ? item.msg : ''
    return [location, message].filter(Boolean).join(' : ')
  }).filter((message): message is string => Boolean(message))

  return messages.length ? messages.join(' — ') : undefined
}
