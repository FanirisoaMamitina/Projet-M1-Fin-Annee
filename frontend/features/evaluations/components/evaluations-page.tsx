'use client'

import { Activity, ClipboardCheck, Target, TrendingUp } from 'lucide-react'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { ErrorState, LoadingState, PageHeading } from '@/components/shared/page-states'
import { useEvaluation } from '@/features/evaluations/hooks/use-evaluation'
import { formatApiError } from '@/lib/api/errors'

const percent = (value: number | null | undefined) => value == null ? '—' : `${Math.round(value * 1000) / 10} %`

export function EvaluationsPage() {
  const evaluation = useEvaluation()
  if (evaluation.isPending) return <><PageHeading title="Évaluations" description="Métriques calculées à partir des relectures humaines."/><LoadingState rows={3}/></>
  if (evaluation.isError) return <><PageHeading title="Évaluations" description="Métriques calculées à partir des relectures humaines."/><ErrorState message={formatApiError(evaluation.error)} onRetry={() => void evaluation.refetch()}/></>

  const { extraction, reference } = evaluation.data
  const refReady = Boolean(reference && reference.evaluated > 0)
  const refCards = reference ? [
    { label: 'Précision', value: percent(reference.precision), icon: Target, hint: 'Parmi les exigences jugées « trouvées » ou « partielles », part réellement présente dans les annotations.' },
    { label: 'Rappel', value: percent(reference.recall), icon: TrendingUp, hint: 'Parmi les compétences réellement présentes, part retrouvée par l’outil.' },
    { label: 'F1', value: percent(reference.f1), icon: Activity, hint: 'Équilibre entre précision et rappel.' },
    { label: 'Comparaisons', value: String(reference.evaluated), icon: ClipboardCheck, hint: `${reference.cvs} CV annotés, un résultat par couple CV et compétence demandée.` },
  ] : []
  const extractionGroups = extraction ? [
    { key: 'skills', title: 'Compétences', values: extraction.skills },
    { key: 'education', title: 'Formations', values: extraction.education },
  ] : []

  return <div className="flex flex-col gap-5">
    <PageHeading title="Évaluations" description="Qualité du matching et de l’extraction des informations depuis les CV."/>

    <section aria-labelledby="matching-heading" className="flex flex-col gap-4">
      <div className="flex flex-col gap-4">
        {reference && refReady ? <>
          <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">{refCards.map(({ label, value, icon: Icon, hint }) => <Card key={label}><CardContent className="flex flex-col gap-3 p-5"><div className="flex items-center justify-between"><div><p className="text-sm text-muted-foreground">{label}</p><p className="mt-2 text-2xl font-semibold tabular-nums">{value}</p></div><span className="grid size-10 place-items-center rounded-xl bg-accent text-primary"><Icon className="size-5"/></span></div><p className="text-xs leading-5 text-muted-foreground">{hint}</p></CardContent></Card>)}</div>
          <Card><CardHeader><CardTitle>Détail des comparaisons</CardTitle><CardDescription>Résultat de l’outil comparé aux annotations manuelles.</CardDescription></CardHeader><CardContent className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">{([
            ['Vrais positifs', reference.tp, 'Trouvé ou partiel, et la compétence est bien annotée dans le CV.'],
            ['Faux positifs', reference.fp, 'Trouvé ou partiel, mais la compétence n’est pas annotée dans le CV.'],
            ['Faux négatifs', reference.fn, 'Non trouvé, alors que la compétence est annotée dans le CV.'],
            ['Vrais négatifs', reference.tn, 'Non trouvé, et la compétence n’est pas annotée dans le CV.'],
          ] as [string, number, string][]).map(([label, count, description]) => <div key={label} className="rounded-xl border border-border p-4"><p className="text-xs text-muted-foreground">{label}</p><p className="mt-1 text-xl font-semibold tabular-nums">{count}</p><p className="mt-1 text-xs leading-5 text-muted-foreground">{description}</p></div>)}</CardContent></Card>
        </> : null}
      </div>
    </section>

    <section aria-labelledby="extraction-heading" className="flex flex-col gap-4">
      <div className="flex flex-col gap-1 sm:flex-row sm:items-end sm:justify-between"><div><h2 id="extraction-heading" className="text-lg font-semibold">Qualité de l’extraction</h2><p className="text-sm text-muted-foreground">Précision, rappel et F1 calculés séparément pour chaque type d’information.</p></div>{extraction && <p className="text-sm text-muted-foreground">{extraction.records} {extraction.records === 1 ? 'CV évalué' : 'CV évalués'}</p>}</div>

      {extraction ? <>
        <div className="grid gap-4 lg:grid-cols-2">{extractionGroups.map(({ key, title, values }) => <Card key={key}><CardHeader className="pb-3"><CardTitle className="text-base">{title}</CardTitle><CardDescription>Mesures sur les éléments extraits et vérifiés.</CardDescription></CardHeader><CardContent className="space-y-4"><div className="grid grid-cols-3 gap-2">{([['Précision', values.precision], ['Rappel', values.recall], ['F1', values.f1]] as const).map(([label, value]) => <div key={label} className="min-w-0 rounded-lg bg-muted/50 p-3"><p className="text-xs text-muted-foreground">{label}</p><p className="mt-1 text-lg font-semibold tabular-nums">{percent(value)}</p>{value == null && <p className="mt-1 text-[11px] leading-4 text-muted-foreground">Non calculable</p>}</div>)}</div><div className="flex flex-wrap gap-x-4 gap-y-1 border-t border-border pt-3 text-xs text-muted-foreground"><span>Vrais positifs : <strong className="font-medium text-foreground">{values.tp}</strong></span><span>Faux positifs : <strong className="font-medium text-foreground">{values.fp}</strong></span><span>Faux négatifs : <strong className="font-medium text-foreground">{values.fn}</strong></span></div></CardContent></Card>)}</div>
      </> : <Card><CardContent className="p-5 text-sm text-muted-foreground">Les métriques d’extraction ne sont pas encore disponibles.</CardContent></Card>}
    </section>
  </div>
}