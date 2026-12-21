import { CVDetailPage } from '@/features/cvs/components/cv-detail-page'

export default async function CVDetailRoute({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params
  return <CVDetailPage id={Number(id)} />
}
