'use client'

import { useState } from 'react'
import { ArrowLeft, ArrowRight, CheckCircle2, ChevronDown } from 'lucide-react'
import { CandidateAvatar } from '@/components/shared/candidate-avatar'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Progress } from '@/components/ui/progress'
import { RequirementReview } from '@/features/review/components/requirement-review'
import { STATUS_BADGE, STATUS_LABEL, STATUS_TINT, StatusIcon, VERDICTS, isReviewed, reviewedCount } from '@/features/review/components/status'
import type { AnalysisRequirement, AnalysisResultCV } from '@/types/api'

/** Panneau de droite : le candidat sélectionné et, un par un, les critères de l’offre à relire. */
export function CandidateDetail({ batchId, cv, requirements, hasNextCandidate, onNextCandidate, onBack }: {
  batchId: number
  cv: AnalysisResultCV
  requirements: AnalysisRequirement[]
  hasNextCandidate: boolean
  onNextCandidate: () => void
  onBack: () => void
}) {
  const firstTodo = cv.results.find((result) => !isReviewed(result))
  const [openId, setOpenId] = useState<number | null>(firstTodo?.result_id ?? null)
  const total = cv.results.length
  const reviewed = reviewedCount(cv.results)
  const percent = total ? Math.round(reviewed / total * 100) : 0
  const allDone = total > 0 && reviewed === total
  const requirementById = new Map(requirements.map((requirement) => [requirement.id, requirement]))
  const counts = { found: 0, partial: 0, not_found: 0 }
  for (const result of cv.results) counts[result.status] += 1

  const afterSave = (resultId: number) => {
    const index = cv.results.findIndex((result) => result.result_id === resultId)
    const following = [...cv.results.slice(index + 1), ...cv.results.slice(0, Math.max(index, 0))]
    setOpenId(following.find((result) => !isReviewed(result))?.result_id ?? null)
  }

  return <article className="min-w-0 rounded-xl bg-card ring-1 ring-foreground/10">
    <header className="space-y-4 border-b border-border p-5">
      <Button variant="ghost" size="sm" onClick={onBack} className="-ml-2 lg:hidden"><ArrowLeft data-icon="inline-start"/>Retour à la liste</Button>
      <div className="flex flex-wrap items-center gap-4">
        <CandidateAvatar name={cv.candidate_name} className="size-12"/>
        <div className="min-w-0 flex-1"><h2 className="truncate text-lg font-semibold tracking-tight">{cv.candidate_name}</h2></div>
        <div className="w-full sm:w-48"><p className="mb-1.5 text-sm font-medium tabular-nums">{reviewed}/{total} critères relus</p><Progress value={percent} className="h-2" aria-label={`Avancement de la relecture de ${cv.candidate_name}`}/></div>
      </div>
      <p className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground"><span>Résultat de l’analyse automatique :</span>{VERDICTS.map((value) => <span key={value} className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 font-medium ${STATUS_TINT[value]}`}><StatusIcon status={value} className="size-3"/>{counts[value]} {STATUS_LABEL[value].toLowerCase()}{counts[value] > 1 && value !== 'partial' ? 's' : ''}</span>)}</p>
      {allDone && <div role="status" className="flex flex-wrap items-center gap-3 rounded-lg border border-success/30 bg-success/10 p-3 text-sm"><CheckCircle2 className="size-4 text-success" aria-hidden="true"/><span className="flex-1 font-medium">Tous les critères de ce candidat sont relus.</span>{hasNextCandidate && <Button size="sm" onClick={onNextCandidate}>Candidat suivant à relire<ArrowRight data-icon="inline-end"/></Button>}</div>}
      {!allDone && <p className="text-sm text-muted-foreground">Pour chaque critère, comparez ce que l’outil a trouvé avec le CV, puis confirmez ou corrigez.</p>}
    </header>

    {total === 0 ? <p className="p-8 text-center text-sm text-muted-foreground">L’analyse de ce CV n’est pas encore terminée.</p> : <ol className="divide-y divide-border">{cv.results.map((cell) => {
      const open = openId === cell.result_id
      const done = isReviewed(cell)
      return <li key={cell.result_id}>
        <button type="button" onClick={() => setOpenId(open ? null : cell.result_id)} aria-expanded={open} aria-controls={`review-${cell.result_id}`} className="flex w-full items-center gap-3 px-5 py-3.5 text-left transition-colors hover:bg-muted/40 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ring motion-reduce:transition-none">
          <span className={`grid size-7 shrink-0 place-items-center rounded-full ${STATUS_TINT[cell.status]}`}><StatusIcon status={cell.status} className="size-4"/></span>
          <span className="min-w-0 flex-1">
            <span className="flex flex-wrap items-center gap-2"><span className="font-medium">{cell.skill}</span>{cell.required && <Badge variant="warning">Obligatoire</Badge>}</span>
            {!open && cell.evidence && <span className="mt-0.5 block truncate text-xs text-muted-foreground">« {cell.evidence} »</span>}
          </span>
          <Badge variant={STATUS_BADGE[cell.status]} className="hidden sm:inline-flex">{STATUS_LABEL[cell.status]}</Badge>
          {done ? <span className="inline-flex shrink-0 items-center gap-1 text-xs font-medium text-success"><CheckCircle2 className="size-4" aria-hidden="true"/>Relu</span> : <span className="shrink-0 text-xs text-muted-foreground">À relire</span>}
          <ChevronDown className={`size-4 shrink-0 text-muted-foreground transition-transform motion-reduce:transition-none ${open ? 'rotate-180' : ''}`} aria-hidden="true"/>
        </button>
        {open && <div id={`review-${cell.result_id}`}><RequirementReview key={cell.result_id} batchId={batchId} cell={cell} requirement={requirementById.get(cell.requirement_id)} onSaved={afterSave}/></div>}
      </li>
    })}</ol>}
  </article>
}