import { request } from '@/lib/api/client'
import { endpoints } from '@/lib/api/endpoints'
import { evaluationResponseSchema } from '@/features/evaluations/schemas/evaluation-schema'

export const evaluationService = {
  async get() {
    const response = await request<unknown>(endpoints.evaluation)
    return evaluationResponseSchema.parse(response)
  },
}
