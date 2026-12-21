import { Check, CircleDashed, Minus } from 'lucide-react'
import type { AnalysisResultCell } from '@/types/api'

export type Verdict = 'found' | 'partial' | 'not_found'
export const VERDICTS: Verdict[] = ['found', 'partial', 'not_found']

export const STATUS_LABEL: Record<Verdict, string> = { found: 'Trouvé', partial: 'Partiel', not_found: 'Non trouvé' }
export const STATUS_HELP: Record<Verdict, string> = {
  found: 'La compétence est clairement présente dans le CV.',
  partial: 'Elle est évoquée, mais de façon incomplète ou approximative.',
  not_found: 'Le CV ne mentionne pas cette compétence.',
}
export const STATUS_BADGE: Record<Verdict, 'success' | 'warning' | 'neutral'> = { found: 'success', partial: 'warning', not_found: 'neutral' }
export const STATUS_TINT: Record<Verdict, string> = {
  found: 'bg-success/10 text-success',
  partial: 'bg-warning/10 text-warning',
  not_found: 'bg-muted text-muted-foreground',
}
export const ACTION_LABEL: Record<string, string> = {
  CONFIRM: 'Résultat confirmé',
  REMOVE: 'Preuve retirée',
  ADD: 'Preuve ajoutée',
  SET_STATUS: 'Statut modifié',
}

export function StatusIcon({ status, className }: { status: Verdict; className?: string }) {
  const Icon = status === 'found' ? Check : status === 'partial' ? CircleDashed : Minus
  return <Icon className={className} aria-hidden="true" />
}

export const isReviewed = (cell: Pick<AnalysisResultCell, 'review_status'>) => cell.review_status === 'reviewed'
export const reviewedCount = (results: Pick<AnalysisResultCell, 'review_status'>[]) => results.filter(isReviewed).length