import { AnalysisDetailPage } from '@/features/analyses/components/analysis-detail-page'

export default async function AnalysisDetailRoute({ params, searchParams }: { params: Promise<{ id: string }>; searchParams: Promise<{ tab?: string }> }) {
  const [routeParams, query] = await Promise.all([params, searchParams])
  return <AnalysisDetailPage id={Number(routeParams.id)} initialTab={query.tab} />
}
