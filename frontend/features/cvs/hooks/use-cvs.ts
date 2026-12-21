'use client'

import { useQuery } from '@tanstack/react-query'
import { cvsService } from '@/features/cvs/services/cvs'
import type { CVAiCareer, CVAiSkills } from '@/types/api'

export function useCVs() {
  return useQuery({ queryKey: ['cvs'], queryFn: cvsService.list })
}

export function useCV(id: number) {
  return useQuery({ queryKey: ['cvs', id], queryFn: () => cvsService.get(id), enabled: Number.isInteger(id) && id > 0 })
}

export function useCVExtractionCorrections(id: number) {
  return useQuery({
    queryKey: ['cvs', id, 'extraction-corrections'],
    queryFn: () => cvsService.extractionCorrections(id),
    enabled: Number.isInteger(id) && id > 0,
  })
}

/** Réponse rédigée par l’IA pour un onglet de la fiche CV. Appel lent : déclenché seulement quand l’onglet est ouvert, puis mis en cache. */
export function useCVAiSummary<S extends 'skills' | 'career'>(id: number, section: S, enabled: boolean, nonce = 0) {
  return useQuery<S extends 'skills' ? CVAiSkills : CVAiCareer>({
    queryKey: ['cvs', id, 'ai', section, nonce],
    queryFn: () => (section === 'skills' ? cvsService.aiSkills(id, nonce > 0) : cvsService.aiCareer(id, nonce > 0)) as Promise<S extends 'skills' ? CVAiSkills : CVAiCareer>,
    enabled: enabled && Number.isInteger(id) && id > 0,
    retry: false,
    staleTime: Infinity,
  })
}
