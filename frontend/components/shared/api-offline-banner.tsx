'use client'

import { WifiOff } from 'lucide-react'
import { useApiStatus } from '@/hooks/use-api-status'
import { ApiError } from '@/lib/api/errors'

export function ApiOfflineBanner() {
  const { isError, error } = useApiStatus()
  const offline = isError && (!(error instanceof ApiError) || error.isNetworkError)
  if (!offline) return null
  return <div role="status" className="flex items-center gap-2 border-b border-warning/30 bg-warning/10 px-4 py-2 text-xs text-foreground sm:px-6 lg:px-8"><WifiOff className="size-4 shrink-0"/><span>L’API est injoignable. Les données affichées ne peuvent pas être actualisées.</span></div>
}
