const id = (value: string | number) => encodeURIComponent(String(value))

export const endpoints = {
  aiStatus: '/ai/status',
  evaluation: '/evaluation',
  offers: '/offers',
  offer: (offerId: string | number) => `/offers/${id(offerId)}`,
  offerRequirements: (offerId: string | number) => `/offers/${id(offerId)}/requirements`,
  cvs: '/cvs',
  cv: (cvId: string | number) => `/cvs/${id(cvId)}`,
  cvAiSummary: (cvId: string | number) => `/cvs/${id(cvId)}/ai-summary`,
  cvExtractionCorrections: (cvId: string | number) => `/cvs/${id(cvId)}/extraction-corrections`,
  analyses: '/analyses',
  createAnalysisBatch: '/analyses/batch',
  analysis: (analysisId: string | number) => `/analyses/${id(analysisId)}`,
  analysisItemRetry: (analysisId: string | number, itemId: string | number) => `/analyses/${id(analysisId)}/items/${id(itemId)}/retry`,
  analysisResults: (analysisId: string | number) => `/analyses/${id(analysisId)}/results`,
  result: (resultId: string | number) => `/results/${id(resultId)}`,
  resultAiExplanation: (resultId: string | number) => `/results/${id(resultId)}/ai-explanation`,
  resultReview: (resultId: string | number) => `/results/${id(resultId)}/review`,
} as const