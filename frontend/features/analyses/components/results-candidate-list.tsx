'use client'

import { useEffect, useMemo, useState } from 'react'
import { CheckCircle2, Search } from 'lucide-react'
import { CandidateAvatar } from '@/components/shared/candidate-avatar'
import { Input } from '@/components/ui/input'
import { StatusBar, countLabel, countStatuses } from '@/features/analyses/components/status-bar'
import { reviewedCount } from '@/features/review/components/status'
import type { AnalysisResultCV } from '@/types/api'

/** Panneau de gauche : les candidats du lot, par ordre alphabétique (aucun classement). */
export function ResultsCandidateList({ cvs, selectedCvId, onSelect }: { cvs: AnalysisResultCV[]; selectedCvId: number | null; onSelect: (cvId: number) => void }) {
  const [query, setQuery] = useState('')
  const stats = useMemo(() => cvs.map((cv) => {
    const total = cv.results.length
    return { cv, total, counts: countStatuses(cv.results), done: total > 0 && reviewedCount(cv.results) === total }
  }), [cvs])
  const needle = query.trim().toLowerCase()
  const visible = stats.filter((item) => !needle || `${item.cv.candidate_name} ${item.cv.filename}`.toLowerCase().includes(needle))

  useEffect(() => {
    if (selectedCvId !== null) document.getElementById(`result-candidate-${selectedCvId}`)?.scrollIntoView({ block: 'nearest' })
  }, [selectedCvId])

  const onKeyDown = (event: React.KeyboardEvent<HTMLDivElement>) => {
    if (event.key !== 'ArrowDown' && event.key !== 'ArrowUp') return
    event.preventDefault()
    const index = visible.findIndex((item) => item.cv.cv_id === selectedCvId)
    const next = visible[Math.min(Math.max(index + (event.key === 'ArrowDown' ? 1 : -1), 0), visible.length - 1)]
    if (!next) return
    onSelect(next.cv.cv_id)
    requestAnimationFrame(() => document.getElementById(`result-candidate-${next.cv.cv_id}`)?.focus())
  }

  return <section aria-label="Candidats du lot" className="flex min-h-0 flex-col rounded-xl bg-card ring-1 ring-foreground/10">
    <div className="space-y-3 border-b border-border p-4">
      <h3 className="text-sm font-semibold">Candidats <span className="font-normal text-muted-foreground">({stats.length})</span></h3>
      <div className="relative"><Search className="pointer-events-none absolute left-2.5 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" aria-hidden="true"/><Input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Rechercher un candidat" aria-label="Rechercher un candidat" className="pl-8"/></div>
    </div>
    <div role="listbox" aria-label="Liste des candidats" onKeyDown={onKeyDown} className="max-h-[60vh] min-h-0 flex-1 space-y-1 overflow-y-auto p-2 lg:max-h-[calc(100vh-20rem)]">
      {visible.length === 0 ? <p className="px-3 py-8 text-center text-sm text-muted-foreground">Aucun candidat ne correspond.</p> : visible.map(({ cv, total, counts: statusCounts, done }) => {
        const active = cv.cv_id === selectedCvId
        return <button key={cv.cv_id} id={`result-candidate-${cv.cv_id}`} type="button" role="option" aria-selected={active} tabIndex={active || (selectedCvId === null && cv.cv_id === visible[0].cv.cv_id) ? 0 : -1} onClick={() => onSelect(cv.cv_id)} className={`flex w-full items-center gap-3 rounded-lg px-3 py-2.5 text-left transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring motion-reduce:transition-none ${active ? 'bg-primary/10 ring-1 ring-primary/30' : 'hover:bg-muted/60'}`}>
          <CandidateAvatar name={cv.candidate_name} className="size-9"/>
          <span className="min-w-0 flex-1">
            <span className="block truncate text-sm font-medium">{cv.candidate_name}</span>
            {total === 0 ? <span className="mt-1 block text-xs text-muted-foreground">Analyse en cours…</span> : <>
              <span className="mt-1.5 block"><StatusBar counts={statusCounts} className="h-1.5"/></span>
              <span className="mt-1 block truncate text-xs text-muted-foreground">{countLabel('found', statusCounts.found)} · {countLabel('partial', statusCounts.partial)} · {countLabel('not_found', statusCounts.not_found)}</span>
            </>}
          </span>
          {done && <CheckCircle2 className="size-4 shrink-0 text-success" aria-label="Relecture terminée"/>}
        </button>
      })}
    </div>
  </section>
}