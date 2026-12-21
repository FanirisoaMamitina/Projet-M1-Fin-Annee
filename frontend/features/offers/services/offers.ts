import { request } from '@/lib/api/client'
import { endpoints } from '@/lib/api/endpoints'
import type { Offer, OfferPayload, OfferRequirement } from '@/types/api'

export const offersService = {
  list: () => request<Offer[]>(endpoints.offers),
  get: (id: number) => request<Offer>(endpoints.offer(id)),
  create: (payload: OfferPayload) => request<Offer>(endpoints.offers, { method: 'POST', body: JSON.stringify(payload) }),
  update: (id: number, payload: Partial<Omit<OfferPayload, 'requirements'>>) => request<Offer>(endpoints.offer(id), { method: 'PATCH', body: JSON.stringify(payload) }),
  setRequirements: (id: number, requirements: OfferRequirement[]) => request<Offer>(endpoints.offerRequirements(id), { method: 'PUT', body: JSON.stringify({ requirements }) }),
  remove: (id: number) => request<void>(endpoints.offer(id), { method: 'DELETE' }),
}
