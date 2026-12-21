import type { AnalysisBatch, CVListItem, Offer } from '@/types/api'

export type DashboardSnapshot = {
  cvs: CVListItem[]
  offers: Offer[]
  analyses: AnalysisBatch[]
}
