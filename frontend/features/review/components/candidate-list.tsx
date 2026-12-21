'use client'

import { useEffect, useMemo, useState } from 'react'
import { CheckCircle2, Search } from 'lucide-react'
import { CandidateAvatar } from '@/components/shared/candidate-avatar'
import { Input } from '@/components/ui/input'
import { reviewedCount } from '@/features/review/components/status'
import type { AnalysisResultCV } from '@/types/api'

type Filter = 'all' | 'todo' | 'done'
const FILTERS: { value: Filter; label: string }[] = [{ value: 'all', label: 'Tous' }, { value: 'todo', label: 'À relire' }, { value: 'done', label: 'Terminés' }]

/** Panneau de gauche : tous les candidats du lot, avec l’avancement de la relecture de chacun. */
export function CandidateList({ cvs, selectedCvId, onSelect }: { cvs: AnalysisResultCV[]; selectedCvId: number | null; onSelect: (cvId: number) => void }) {
  const [query, setQuery] = useState('')
  const [filter, setFilter] = useState<Filter>('all')
  const stats = useMemo(() => cvs.map((cv) => {
    const total = cv.results.length
    const reviewed = reviewedCount(cv.results)
    return { cv, total, reviewed, done: total > 0 && reviewed === total }
  }), [cvs])
  const counts: Record<Filter, number> = { all: stats.length, todo: stats.filter((item) => !item.done).length, done: stats.filter((item) => item.done).length }
  const needle = query.trim().toLowerCase()
  const visible = stats.filter((item) => (filter === 'all' || (filter === 'done' ? item.done : !item.done)) && (!needle || `${item.cv.candidate_name} ${item.cv.filename}`.toLowerCase().includes(needle)))

  useEffect(() => {
    if (selectedCvId === null) return
    document.getElementById(`candidate-${selectedCvId}`)?.scrollIntoView({ block: 'nearest' })
  }, [selectedCvId])

  const onKeyDown = (event: React.KeyboardEvent<HTMLDivElement>) => {
    if (event.key !== 'ArrowDown' && event.key !== 'ArrowUp') return
    event.preventDefault()
    const index = visible.findIndex((item) => item.cv.cv_id === selectedCvId)
    const next = visible[Math.min(Math.max(index + (event.key === 'ArrowDown' ? 1 : -1), 0), visible.length - 1)]
    if (!next) return
    onSelect(next.cv.cv_id)
    requestAnimationFrame(() => document.getElementById(`candidate-${next.cv.cv_id}`)?.focus())
  }

  return <section aria-label="Candidats du lot" className="flex min-h-0 flex-col rounded-xl bg-card ring-1 ring-foreground/10">
    <div className="space-y-3 border-b border-border p-4">
      <div className="flex items-baseline justify-between gap-2"><h2 className="text-sm font-semibold">Candidats</h2><span className="text-xs text-muted-foreground">{counts.done}/{counts.all} terminés</span></div>
      <div className="relative"><Search className="pointer-events-none absolute left-2.5 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" aria-hidden="true"/><Input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Rechercher un candidat" aria-label="Rechercher un candidat" className="pl-8"/></div>
      <div role="radiogroup" aria-label="Filtrer les candidats" className="grid grid-cols-3 rounded-lg bg-muted p-0.5">{FILTERS.map(({ value, label }) => <button key={value} type="button" role="radio" aria-checked={filter === value} onClick={() => setFilter(value)} className={`rounded-md px-2 py-1.5 text-xs font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring motion-reduce:transition-none ${filter === value ? 'bg-card text-foreground shadow-sm' : 'text-muted-foreground hover:text-foreground'}`}>{label} <span className="tabular-nums opacity-70">{counts[value]}</span></button>)}</div>
    </div>
    <div role="listbox" aria-label="Liste des candidats" onKeyDown={onKeyDown} className="max-h-[60vh] min-h-0 flex-1 space-y-1 overflow-y-auto p-2 lg:max-h-[calc(100vh-22rem)]">
      {visible.length === 0 ? <p className="px-3 py-8 text-center text-sm text-muted-foreground">Aucun candidat ne correspond.</p> : visible.map(({ cv, total, reviewed, done }) => {
        const active = cv.cv_id === selectedCvId
        const percent = total ? Math.round(reviewed / total * 100) : 0
        return <button key={cv.cv_id} id={`candidate-${cv.cv_id}`} type="button" role="option" aria-selected={active} tabIndex={active || (selectedCvId === null && cv === visible[0].cv) ? 0 : -1} onClick={() => onSelect(cv.cv_id)} className={`flex w-full items-center gap-3 rounded-lg px-3 py-2.5 text-left transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring motion-reduce:transition-none ${active ? 'bg-primary/10 ring-1 ring-primary/30' : 'hover:bg-muted/60'}`}>
          <CandidateAvatar name={cv.candidate_name} className="size-9"/>
          <span className="min-w-0 flex-1">
            <span className="block truncate text-sm font-medium">{cv.candidate_name}</span>
            {total === 0 ? <span className="mt-1 block text-xs text-muted-foreground">Analyse en cours…</span> : <span className="mt-1.5 flex items-center gap-2"><span className="h-1.5 flex-1 overflow-hidden rounded-full bg-muted" aria-hidden="true"><span className={`block h-full rounded-full transition-[width] motion-reduce:transition-none ${done ? 'bg-success' : 'bg-primary'}`} style={{ width: `${percent}%` }}/></span><span className="text-xs tabular-nums text-muted-foreground">{reviewed}/{total}</span></span>}
          </span>
          {done && <CheckCircle2 className="size-4 shrink-0 text-success" aria-label="Relecture terminée"/>}
        </button>
      })}
    </div>
  </section>
}