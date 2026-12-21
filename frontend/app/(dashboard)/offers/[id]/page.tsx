import { OfferFormPage } from '@/features/offers/components/offer-form-page'

export default async function OfferDetailRoute({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params
  return <OfferFormPage id={Number(id)} />
}
