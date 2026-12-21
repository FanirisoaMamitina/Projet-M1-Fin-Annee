import { getApiBaseUrl, request } from '@/lib/api/client'
import { endpoints } from '@/lib/api/endpoints'
import type { AiExplanation, ResultDetail, ReviewActionPayload } from '@/types/api'
import { reviewActionSchema } from '@/features/review/schemas/review-schema'

const AI_TIMEOUT_MS = 60_000

export const reviewService = {
  getResult: (id: number) => request<ResultDetail>(endpoints.result(id)),
  // L'analyse par l'IA peut durer : délai d'attente porté à 60 secondes (15 s pour les autres requêtes).
  explain: (id: number, refresh = false) => request<AiExplanation>(`${endpoints.resultAiExplanation(id)}${refresh ? '?refresh=true' : ''}`, {}, getApiBaseUrl(), AI_TIMEOUT_MS, 'L’IA n’a pas répondu sous 60 secondes. Réessayez dans un instant.'),
  submit: (id: number, payload: ReviewActionPayload) => {
    const validated = reviewActionSchema.parse(payload)
    return request<unknown>(endpoints.resultReview(id), { method: 'POST', body: JSON.stringify(validated) })
  },
}