import type { AsyncStatus, ReviewStatus } from './common'

export type AiStatus = {
  ollama: { provider?: 'ollama' | 'openrouter' | 'openai'; label?: string; available: boolean; enabled?: boolean; model?: string | null; model_available?: boolean; models?: string[]; error?: string | null }
  spacy: { name: string; installed: boolean; loaded: boolean }[]
  embeddings: { available: boolean; cached?: boolean; loaded?: boolean; device?: string | null; model?: string | null }
}

export type EvaluationResponse = {
  annotations: number
  confusion?: { true_positive: number; false_positive: number; false_negative: number; true_negative: number }
  metrics: { precision?: number; recall?: number; f1?: number } | null
  by_method?: Record<string, { precision?: number | null; recall?: number | null; f1?: number | null; annotations: number }>
  extraction?: {
    skills: { precision: number | null; recall: number | null; f1: number | null; tp: number; fp: number; fn: number }
    education: { precision: number | null; recall: number | null; f1: number | null; tp: number; fp: number; fn: number }
    experiences: { precision: number | null; recall: number | null; f1: number | null; tp: number; fp: number; fn: number }
    experiences_with_missing_organization_tolerated: { precision: number | null; recall: number | null; f1: number | null; tp: number; fp: number; fn: number }
    false_negatives: { filename: string; candidate: string; skill: string; evidence: string }[]
    records: number
  } | null
  reference?: {
    cvs: number; evaluated: number; tp: number; fp: number; fn: number; tn: number
    precision: number | null; recall: number | null; f1: number | null
    by_method: Record<string, { evaluated: number; tp: number; fp: number; fn: number; tn: number; precision: number | null; recall: number | null; f1: number | null }>
    false_positives: { candidate: string; filename: string; skill: string; status: string; method: string }[]
    false_negatives: { candidate: string; filename: string; skill: string; status: string; method: string }[]
  } | null
  reasons?: { precision?: string; recall?: string; f1?: string }
  message?: string | null
}

export type OfferRequirement = {
  id?: number
  skill: string
  required: boolean
  expected_level: string | null
}

export type OfferPayload = {
  title: string
  description: string
  location: string | null
  requirements: OfferRequirement[]
}

export type Offer = OfferPayload & { id: number }

export type CVListItem = {
  id: number
  candidate_name: string
  filename: string
  uploaded_at: string
  name_status: 'extracted' | 'needs_confirmation'
  skills_count: number
}

export type CVItem = {
  id: number
  candidate_id: number
  candidate_name: string
  filename: string
  content_type: string
  uploaded_at: string
  extracted_text: string
  target_title: string | null
  skills: { id: number; name: string; evidence: string; status: 'confirmed' | 'to_verify' | 'rejected' }[]
  education: { id: number; degree?: string; institution?: string; year?: string; evidence?: string; text?: string }[]
  experience: { id: number; position?: string; organization?: string; period?: string; description?: string; evidence?: string; text?: string }[]
}

export type CVExtractionField = 'skills' | 'education' | 'experience'
export type CVExtractionCorrectionPayload = {
  field: CVExtractionField
  action: 'ADD' | 'UPDATE' | 'REMOVE'
  item_id?: number
  value: string
  evidence?: string
  note: string
  fields?: Record<string, string>
}
export type CVExtractionCorrection = {
  id: number
  field: CVExtractionField
  action: 'ADD' | 'UPDATE' | 'REMOVE'
  item_id: number | null
  value: string
  evidence: string | null
  note: string
  corrected_at: string
}

/** Réponse rédigée par l'IA pour la fiche CV (onglets « Compétences » et « Formations / Expériences »). */
export type CVAiSection = 'skills' | 'career'
export type CVAiSkills = {
  section: 'skills'
  summary: string
  groups: { category: string; sentence: string; skills: string[] }[]
  source: 'ai' | 'fallback'
  model: string | null
}
export type CVAiCareerItem = { title: string; sentence: string; quote: string | null }
export type CVAiCareer = {
  section: 'career'
  summary: string
  education: CVAiCareerItem[]
  experience: CVAiCareerItem[]
  source: 'ai' | 'fallback'
  model: string | null
}

export type AnalysisItem = {
  id: number
  cv_id: number
  candidate_name: string
  filename: string
  status: AsyncStatus
  error: string | null
  result_count: number
}

export type AnalysisBatch = {
  id: number
  offer_id: number
  created_at: string
  status: AsyncStatus
  items: AnalysisItem[]
}

export type AnalysisBatchCreated = {
  batch_id: number
  offer_id: number
  items: AnalysisItem[]
}

export type AnalysisRequirement = {
  id: number
  skill: string
  required: boolean
  expected_level: string | null
}

export type AnalysisResultCell = {
  result_id: number
  requirement_id: number
  skill: string
  required: boolean
  status: 'found' | 'partial' | 'not_found'
  method: string | null
  evidence: string | null
  explanation: string | null
  similarity: number | null
  review_status: ReviewStatus | null
  initial_status: 'found' | 'partial' | 'not_found' | null
}

export type AnalysisResultCV = {
  cv_id: number
  candidate_name: string
  filename: string
  item_id: number
  item_status: AsyncStatus
  results: AnalysisResultCell[]
}

export type AnalysisResults = {
  batch_id: number
  offer: { id: number; title: string; description: string }
  requirements: AnalysisRequirement[]
  cvs: AnalysisResultCV[]
}

export type ResultDetail = AnalysisResultCell & {
  cv_id: number
  candidate_name: string
  filename: string
  extracted_text: string
  offer_title: string
  corrections: unknown[]
  evidence?: string | null
  explanation?: string | null
  skill?: string
  method?: string | null
  similarity?: number | null
}

export type AiExplanation = {
  message: string
  passages: { quote: string; comment: string }[]
  source: 'ai' | 'fallback'
  model: string | null
}

export type ReviewActionPayload = {
  action: 'CONFIRM' | 'REMOVE' | 'ADD' | 'SET_STATUS'
  evidence_text?: string
  note?: string
  final_status?: 'found' | 'partial' | 'not_found'
}