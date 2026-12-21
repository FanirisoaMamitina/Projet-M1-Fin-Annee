import { CVListPage } from '@/features/cvs/components/cv-list-page'

export default async function CVsRoute({ searchParams }: { searchParams: Promise<{ status?: string; import?: string }> }) {
  const query = await searchParams
  return <CVListPage initialStatus={query.status} autoOpenImport={query.import === '1'} />
}