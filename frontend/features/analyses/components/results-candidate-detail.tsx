'use client'

import { useState } from 'react'
import Link from 'next/link'
import { ArrowLeft, CheckCircle2, ClipboardCheck } from 'lucide-react'
import { CandidateAvatar } from '@/components/shared/candidate-avatar'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Switch } from '@/components/ui/switch'
import { StatusBar, StatusLegend, countStatuses } from '@/features/analyses/components/status-bar'
import { STATUS_TINT, StatusIcon, VERDICTS, isReviewed, reviewedCount, type Verdict } from '@/features/review/components/status'
import type { AnalysisRequirement, AnalysisResultCV } from '@/types/api'

const SECTION: Record<Verdict, { title: string; hint: string }> = {
  found: { title: 'Retrouvées dans le CV', hint: 'Une preuve a été identifiée dans le texte du CV.' },
  partial: { title: 'Partiellement retrouvées', hint: 'La compétence est évoquée de façon incomplète ou approximative.' },
  not_found: { title: 'Non mentionnées', hint: 'Aucune mention de ces compétences n’a été trouvée dans le CV.' },
}
const SECTION_TEXT: Record<Verdict, string> = { found: 'text-success', partial: 'text-warning', not_found: 'text-muted-foreground' }

/** Panneau de droite : la grille de correspondance factuelle du candidat sélectionné. */
export function ResultsCandidateDetail({ batchId, cv, requirements, onBack }: { batchId: number; cv: AnalysisResultCV; requirements: AnalysisRequirement[]; onBack: () => void }) {
  const [requiredOnly, setRequiredOnly] = useState(false)
  const requirementById = new Map(requirements.map((requirement) => [requirement.id, requirement]))
  const counts = countStatuses(cv.results)
  const total = cv.results.length
  const reviewed = reviewedCount(cv.results)
  const shown = requiredOnly ? cv.results.filter((cell) => cell.required) : cv.results

  return <article className="min-w-0 rounded-xl bg-card ring-1 ring-foreground/10">
    <header className="space-y-4 border-b border-border p-5">
      <Button variant="ghost" size="sm" onClick={onBack} className="-ml-2 lg:hidden"><ArrowLeft data-icon="inline-start"/>Retour à la liste</Button>
      <div className="flex flex-wrap items-center gap-4">
        <CandidateAvatar name={cv.candidate_name} className="size-12"/>
        <div className="min-w-0 flex-1"><h3 className="truncate text-lg font-semibold tracking-tight">{cv.candidate_name}</h3></div>
        <div className="flex flex-wrap gap-2">
          <Button size="sm" render={<Link href={`/review?batch=${batchId}&cv=${cv.cv_id}`}/>}><ClipboardCheck data-icon="inline-start"/>Relire ce candidat</Button>
        </div>
      </div>
      {total > 0 && <div className="space-y-2"><StatusBar counts={counts} className="h-3"/><div className="flex flex-wrap items-center justify-between gap-2"><StatusLegend counts={counts}/><span className="text-xs text-muted-foreground tabular-nums">{reviewed}/{total} critères relus par une personne</span></div></div>}
      <label className="flex items-center justify-between gap-3 rounded-lg border border-border px-3 py-2 text-sm"><span className="font-medium">Afficher seulement les exigences obligatoires</span><Switch checked={requiredOnly} onCheckedChange={setRequiredOnly} aria-label="Afficher seulement les exigences obligatoires"/></label>
    </header>

    {total === 0 ? <p className="p-8 text-center text-sm text-muted-foreground">L’analyse de ce CV n’est pas encore terminée.</p> : <div className="space-y-6 p-5">
      {VERDICTS.map((status) => {
        const group = shown.filter((cell) => cell.status === status).sort((a, b) => Number(b.required) - Number(a.required))
        if (!group.length) return null
        return <section key={status} aria-label={SECTION[status].title}>
          <div className="mb-2 flex flex-wrap items-baseline gap-x-2"><h4 className={`flex items-center gap-2 text-sm font-semibold ${SECTION_TEXT[status]}`}><span className={`grid size-5 place-items-center rounded-full ${STATUS_TINT[status]}`}><StatusIcon status={status} className="size-3"/></span>{SECTION[status].title}<span className="font-normal text-muted-foreground">· {group.length}</span></h4><p className="text-xs text-muted-foreground">{SECTION[status].hint}</p></div>
          <ul className="divide-y divide-border overflow-hidden rounded-lg border border-border">{group.map((cell) => {
            const requirement = requirementById.get(cell.requirement_id)
            return <li key={cell.result_id} className="px-4 py-3">
              <span className="flex flex-wrap items-center gap-x-2 gap-y-1 text-sm font-medium">{cell.skill}{cell.required && <Badge variant="warning">Obligatoire</Badge>}{requirement?.expected_level && <span className="text-xs font-normal text-muted-foreground">Niveau attendu : {requirement.expected_level}</span>}{isReviewed(cell) && <span className="inline-flex items-center gap-1 text-xs font-normal text-success"><CheckCircle2 className="size-3.5" aria-hidden="true"/>Relu</span>}</span>
              <span className="mt-0.5 block text-xs text-muted-foreground">{cell.evidence ? `« ${cell.evidence} »` : status === 'not_found' ? 'Aucune mention de cette compétence dans le CV.' : 'Aucune preuve disponible.'}</span>
            </li>
          })}</ul>
        </section>
      })}
      {!shown.length && <p className="text-sm text-muted-foreground">Aucune exigence obligatoire pour cette offre.</p>}
    </div>}
  </article>
}