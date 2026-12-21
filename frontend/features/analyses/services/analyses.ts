import { getApiBaseUrl, request } from '@/lib/api/client'
import { endpoints } from '@/lib/api/endpoints'
import { analysisBatchSchema } from '@/features/analyses/schemas/analysis-schema'
import type { AnalysisBatch, AnalysisBatchCreated, AnalysisResults } from '@/types/api'

export const analysesService = {
  list: () => request<AnalysisBatch[]>(endpoints.analyses),
  get: (id: number) => request<AnalysisBatch>(endpoints.analysis(id)),
  createBatch: (offer_id: number, cv_ids: number[]) => {
    const payload = analysisBatchSchema.parse({ offer_id, cv_ids })
    return request<AnalysisBatchCreated>(endpoints.createAnalysisBatch, { method: 'POST', body: JSON.stringify(payload) }, getApiBaseUrl(), 60_000)
  },
  remove: (id: number) => request<void>(endpoints.analysis(id), { method: 'DELETE' }),
  retryItem: (analysisId: number, itemId: number) => request<unknown>(endpoints.analysisItemRetry(analysisId, itemId), { method: 'POST' }),
  results: (id: number) => request<AnalysisResults>(endpoints.analysisResults(id)),
}