'use client'

import { useState } from 'react'
import { LoaderCircle, RotateCw, Sparkles } from 'lucide-react'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent } from '@/components/ui/card'
import { EmptyState } from '@/components/shared/page-states'
import { useCVAiSummary } from '@/features/cvs/hooks/use-cvs'
import { formatApiError } from '@/lib/api/errors'
import type { CVAiCareerItem } from '@/features/cvs/types'

/** Cadre commun : chargement, erreur, pied de carte (origine de la réponse + « Régénérer »). */
function AiPanel<T extends { source: 'ai' | 'fallback'; model: string | null; summary: string }>({ query, onRegenerate, loadingLabel, children }: {
  query: { data?: T; isFetching: boolean; isError: boolean; error: unknown; refetch: () => unknown }
  onRegenerate: () => void
  loadingLabel: string
  children: (data: T) => React.ReactNode
}) {
  const { data, isFetching, isError, error, refetch } = query
  if (isFetching) return <Card><CardContent role="status" className="flex items-center gap-3 p-6 text-sm text-muted-foreground"><LoaderCircle className="size-4 animate-spin" aria-hidden="true"/>{loadingLabel} Cela peut prendre jusqu’à une minute.</CardContent></Card>
  if (isError) return <Card><CardContent role="alert" className="flex flex-col items-start gap-3 p-6 text-sm"><p className="text-destructive">{formatApiError(error)}</p><Button size="sm" variant="outline" onClick={() => void refetch()}><RotateCw data-icon="inline-start"/>Réessayer</Button></CardContent></Card>
  if (!data) return null
  return <Card>
    <CardContent className="flex flex-col gap-6 p-5 sm:p-6">
      <div className="flex items-start gap-3"><span className="mt-0.5 grid size-8 shrink-0 place-items-center rounded-full bg-primary/10 text-primary"><Sparkles className="size-4" aria-hidden="true"/></span><p className="text-[15px] leading-7">{data.summary}</p></div>
      {children(data)}
      <div className="flex flex-wrap items-center justify-between gap-2 border-t border-border pt-4 text-xs text-muted-foreground">
        <span>{data.source === 'ai' ? `Rédigé par ${data.model ?? 'l’IA'} · contenu vérifié dans le CV` : 'IA indisponible : synthèse automatique à partir du texte du CV'}</span>
        <Button size="sm" variant="ghost" onClick={onRegenerate}><RotateCw data-icon="inline-start"/>Régénérer</Button>
      </div>
    </CardContent>
  </Card>
}

export function CVAiSkillsPanel({ id, active }: { id: number; active: boolean }) {
  const [nonce, setNonce] = useState(0)
  const query = useCVAiSummary(id, 'skills', active, nonce)
  return <AiPanel query={query} onRegenerate={() => setNonce((value) => value + 1)} loadingLabel="L’IA analyse les compétences du CV…">
    {(data) => data.groups.length ? <div className="flex flex-col gap-5">
      {data.groups.map((group) => <section key={group.category} className="flex flex-col gap-2.5">
        <h3 className="text-sm font-semibold">{group.category}</h3>
        <p className="text-sm leading-6 text-muted-foreground">{group.sentence}</p>
        <div className="flex flex-wrap gap-2">{group.skills.map((skill) => <Badge key={skill} variant="neutral">{skill}</Badge>)}</div>
      </section>)}
    </div> : <EmptyState icon={Sparkles} title="Aucune compétence identifiée" description="Le CV du candidat ne mentionne aucune compétence identifiable."/>}
  </AiPanel>
}

function CareerColumn({ title, items, empty }: { title: string; items: CVAiCareerItem[]; empty: string }) {
  return <section className="flex flex-col gap-3">
    <h3 className="font-semibold">{title}</h3>
    {items.length ? <ol className="flex flex-col gap-3">{items.map((item, index) => <li key={`${item.title}-${index}`} className="rounded-lg bg-muted/50 p-4">
      <p className="text-sm font-medium">{item.title}</p>
      <p className="mt-1 text-sm leading-6 text-muted-foreground">{item.sentence}</p>
      {item.quote && <blockquote className="mt-2 border-l-2 border-primary/30 pl-3 text-xs leading-5 text-muted-foreground">« {item.quote} »</blockquote>}
    </li>)}</ol> : <p className="text-sm text-muted-foreground">{empty}</p>}
  </section>
}

export function CVAiCareerPanel({ id, active }: { id: number; active: boolean }) {
  const [nonce, setNonce] = useState(0)
  const query = useCVAiSummary(id, 'career', active, nonce)
  return <AiPanel query={query} onRegenerate={() => setNonce((value) => value + 1)} loadingLabel="L’IA analyse les formations et expériences du CV…">
    {(data) => <div className="grid gap-6 md:grid-cols-2">
      <CareerColumn title="Formations" items={data.education} empty="Le CV du candidat ne mentionne aucune formation clairement identifiable."/>
      <CareerColumn title="Expériences" items={data.experience} empty="Le CV du candidat ne mentionne aucune expérience clairement identifiable."/>
    </div>}
  </AiPanel>
}