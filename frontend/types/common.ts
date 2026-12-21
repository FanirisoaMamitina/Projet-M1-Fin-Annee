export type AsyncStatus = 'pending' | 'running' | 'completed' | 'error'

export type ReviewStatus = 'unreviewed' | 'reviewed'

export type ApiList<T> = T[]

export type ApiErrorPayload = {
  detail?: unknown
  message?: string
}
