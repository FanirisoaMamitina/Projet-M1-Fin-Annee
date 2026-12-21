'use client'

import { useQuery } from '@tanstack/react-query'
import { evaluationService } from '@/features/evaluations/services/evaluation'

export function useEvaluation() {
  return useQuery({ queryKey: ['evaluation'], queryFn: evaluationService.get })
}
