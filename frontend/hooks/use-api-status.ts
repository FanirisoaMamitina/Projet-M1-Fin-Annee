'use client'

import { useQuery } from '@tanstack/react-query'
import { request } from '@/lib/api/client'
import { endpoints } from '@/lib/api/endpoints'
import type { AiStatus } from '@/types/api'

export function useApiStatus() {
  return useQuery({
    queryKey: ['ai-status'],
    queryFn: () => request<AiStatus>(endpoints.aiStatus, {}, undefined, 20_000),
    refetchInterval: 15_000,
    retry: 1,
  })
}