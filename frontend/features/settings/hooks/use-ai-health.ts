'use client'

import { useApiStatus } from '@/hooks/use-api-status'

export function useAiHealth() {
  return useApiStatus()
}
