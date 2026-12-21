'use client'

import { useQuery } from '@tanstack/react-query'
import { offersService } from '@/features/offers/services/offers'

export function useOffers() {
  return useQuery({ queryKey: ['offers'], queryFn: offersService.list })
}

export function useOffer(id: number) {
  return useQuery({ queryKey: ['offers', id], queryFn: () => offersService.get(id), enabled: Number.isInteger(id) && id > 0 })
}
