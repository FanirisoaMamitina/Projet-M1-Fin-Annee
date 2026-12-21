'use client'

import { useQuery } from '@tanstack/react-query'
import { ANALYSIS_POLL_INTERVAL } from '@/lib/constants'
import { analysesService } from '@/features/analyses/services/analyses'
import type { AnalysisBatch } from '@/types/api'

const isActive = (batch: AnalysisBatch) => batch.status === 'pending' || batch.status === 'running' || batch.items.some((item) => item.status === 'pending' || item.status === 'running')

export function useAnalyses() {
  return useQuery({
    queryKey: ['analyses'],
    queryFn: analysesService.list,
    refetchInterval: (query) => (query.state.data?.some(isActive) ? ANALYSIS_POLL_INTERVAL : false),
  })
}

export function useAnalysis(id: number) {
  return useQuery({
    queryKey: ['analyses', id],
    queryFn: () => analysesService.get(id),
    enabled: Number.isInteger(id) && id > 0,
    refetchInterval: (query) => {
      const batch = query.state.data
      return batch && isActive(batch) ? ANALYSIS_POLL_INTERVAL : false
    },
  })
}

export function useAnalysisResults(id: number, enabled = true, keepPolling = false) {
  return useQuery({
    queryKey: ['analyses', id, 'results'],
    queryFn: () => analysesService.results(id),
    enabled,
    refetchInterval: (query) => {
      const hasActiveItems = queryClientBatch(query.state.data)
      return keepPolling || hasActiveItems ? ANALYSIS_POLL_INTERVAL : false
    },
  })
}

function queryClientBatch(results: unknown) {
  if (!results || typeof results !== 'object' || !('cvs' in results)) return false
  const cvs = (results as { cvs: { item_status: string }[] }).cvs
  return cvs.some((item) => item.item_status === 'pending' || item.item_status === 'running')
}
