'use client'

import { useQuery } from '@tanstack/react-query'
import { dashboardService } from '@/features/dashboard/services/dashboard'

export function useDashboardData() {
  return useQuery({ queryKey: ['dashboard'], queryFn: dashboardService.snapshot })
}
