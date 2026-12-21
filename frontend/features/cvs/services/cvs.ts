import { getApiBaseUrl, request } from '@/lib/api/client'
import { endpoints } from '@/lib/api/endpoints'
import type { CVAiCareer, CVAiSkills, CVExtractionCorrection, CVExtractionCorrectionPayload, CVItem, CVListItem } from '@/types/api'

// La rédaction par l'IA peut durer : délai d'attente porté à 120 secondes (le backend abandonne à 90 s et renvoie alors une synthèse de repli).
const AI_TIMEOUT_MS = 120_000
const aiPath = (id: number, section: 'skills' | 'career', refresh: boolean) => `${endpoints.cvAiSummary(id)}?section=${section}${refresh ? '&refresh=true' : ''}`
const AI_TIMEOUT_MESSAGE = 'L’IA n’a pas répondu à temps. Réessayez dans un instant.'

export const cvsService = {
  list: () => request<CVListItem[]>(endpoints.cvs),
  get: (id: number) => request<CVItem>(endpoints.cv(id)),
  upload: (file: File, onUploadComplete: () => void) => {
    const body = new FormData()
    body.append('file', file)
    return request<CVListItem>(endpoints.cvs, { method: 'POST', body }, getApiBaseUrl(), 180_000, 'Le traitement peut continuer côté serveur : actualisez la liste des CV avant de réessayer.', onUploadComplete)
  },
  aiSkills: (id: number, refresh = false) => request<CVAiSkills>(aiPath(id, 'skills', refresh), {}, getApiBaseUrl(), AI_TIMEOUT_MS, AI_TIMEOUT_MESSAGE),
  aiCareer: (id: number, refresh = false) => request<CVAiCareer>(aiPath(id, 'career', refresh), {}, getApiBaseUrl(), AI_TIMEOUT_MS, AI_TIMEOUT_MESSAGE),
  extractionCorrections: (id: number) => request<CVExtractionCorrection[]>(endpoints.cvExtractionCorrections(id)),
  correctExtraction: (id: number, payload: CVExtractionCorrectionPayload) => request<CVItem>(endpoints.cvExtractionCorrections(id), { method: 'POST', body: JSON.stringify(payload) }),
  reviewSkill: (id: number, skillId: number, action: 'confirm' | 'reject') => request<{ id: number; name: string; evidence: string; status: 'confirmed' | 'rejected' }>(`/api/v1/cvs/${id}/skills/${skillId}/review`, { method: 'POST', body: JSON.stringify({ action }) }),
  rename: (id: number, candidate_name: string) => request<CVItem>(endpoints.cv(id), { method: 'PATCH', body: JSON.stringify({ candidate_name }) }),
  remove: (id: number) => request<void>(endpoints.cv(id), { method: 'DELETE' }),
}
