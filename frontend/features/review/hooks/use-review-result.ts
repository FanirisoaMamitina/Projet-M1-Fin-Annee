'use client'

import { useQuery } from '@tanstack/react-query'
import { reviewService } from '@/features/review/services/review'

export function useReviewResult(id: number, enabled: boolean) {
  return useQuery({ queryKey: ['results', id], queryFn: () => reviewService.getResult(id), enabled: enabled && Number.isFinite(id) })
}
