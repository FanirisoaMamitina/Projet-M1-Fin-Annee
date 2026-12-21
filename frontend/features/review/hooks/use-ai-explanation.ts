'use client'

import { useQuery } from '@tanstack/react-query'
import { reviewService } from '@/features/review/services/review'

/** Demande à l'IA de présenter ce qu'elle a trouvé dans le CV (appel lent : déclenché seulement à la demande). */
export function useAiExplanation(id: number, enabled: boolean, nonce = 0) {
  return useQuery({
    queryKey: ['results', id, 'ai-explanation', nonce],
    queryFn: () => reviewService.explain(id, nonce > 0),
    enabled: enabled && Number.isFinite(id) && id > 0,
    retry: false,
    staleTime: Infinity,
  })
}