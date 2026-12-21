import { STATUS_LABEL, type Verdict } from '@/features/review/components/status'

export type StatusCounts = Record<Verdict, number>

export const SEGMENT_CLASS: Record<Verdict, string> = { found: 'bg-success', partial: 'bg-warning', not_found: 'bg-muted-foreground/30' }
const TEXT_CLASS: Record<Verdict, string> = { found: 'text-success', partial: 'text-warning', not_found: 'text-muted-foreground' }

export function countStatuses(results: { status: Verdict }[]): StatusCounts {
  const counts: StatusCounts = { found: 0, partial: 0, not_found: 0 }
  for (const result of results) counts[result.status] += 1
  return counts
}

export function countLabel(status: Verdict, count: number) {
  return `${count} ${STATUS_LABEL[status].toLowerCase()}${count > 1 ? 's' : ''}`
}

/** Barre empilée : la largeur de chaque segment est proportionnelle au nombre de critères du statut. */
export function StatusBar({ counts, className = 'h-2' }: { counts: StatusCounts; className?: string }) {
  const total = counts.found + counts.partial + counts.not_found
  const label = (['found', 'partial', 'not_found'] as Verdict[]).map((status) => countLabel(status, counts[status])).join(', ')
  return <div role="img" aria-label={label} className={`flex gap-0.5 overflow-hidden rounded-full bg-muted ${className}`}>
    {total > 0 && (['found', 'partial', 'not_found'] as Verdict[]).map((status) => counts[status] > 0 && <span key={status} className={`block h-full ${SEGMENT_CLASS[status]}`} style={{ flex: counts[status] }}/>)}
  </div>
}

export function StatusLegend({ counts }: { counts: StatusCounts }) {
  return <ul className="flex flex-wrap gap-x-4 gap-y-1 text-xs">{(['found', 'partial', 'not_found'] as Verdict[]).map((status) => <li key={status} className="inline-flex items-center gap-1.5"><span className={`size-2.5 rounded-full ${SEGMENT_CLASS[status]}`} aria-hidden="true"/><span className={`font-medium ${TEXT_CLASS[status]}`}>{countLabel(status, counts[status])}</span></li>)}</ul>
}