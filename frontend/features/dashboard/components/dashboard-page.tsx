'use client'

import Link from 'next/link'
import { motion } from 'motion/react'
import { Activity, ArrowRight, BriefcaseBusiness, FileText, Sparkles, UserRoundCheck } from 'lucide-react'
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Progress } from '@/components/ui/progress'
import { AnimatedCount } from '@/features/dashboard/components/animated-count'
import { CandidateAvatar } from '@/components/shared/candidate-avatar'
import { EmptyState, ErrorState, MetricCardsSkeleton, PageHeading } from '@/components/shared/page-states'
import { Skeleton } from '@/components/ui/skeleton'
import { useAnalyses } from '@/features/analyses/hooks/use-analyses'
import { useCVs } from '@/features/cvs/hooks/use-cvs'
import { useOffers } from '@/features/offers/hooks/use-offers'
import { formatDate } from '@/types/utils'
import { formatAsyncStatus } from '@/types/utils'

function activityFromDates(dates: string[]) {
  const groups = new Map<string, { date: string; count: number; timestamp: number }>()
  for (const value of dates) {
    const date = new Date(value)
    if (Number.isNaN(date.getTime())) continue
    const key = date.toISOString().slice(0, 10)
    const current = groups.get(key)
    groups.set(key, { date: new Intl.DateTimeFormat('fr-FR', { day: 'numeric', month: 'short' }).format(date), count: (current?.count ?? 0) + 1, timestamp: date.getTime() })
  }
  return [...groups.values()].sort((a, b) => a.timestamp - b.timestamp).slice(-7)
}

export function DashboardPage() {
  const cvs = useCVs()
  const offers = useOffers()
  const analyses = useAnalyses()

  if (cvs.isPending && offers.isPending && analyses.isPending) return <><PageHeading title="Tableau de bord" description="Vue d’ensemble de votre espace de travail."/><MetricCardsSkeleton/><Card><CardContent className="flex h-72 flex-col gap-4 pt-5"><Skeleton className="h-5 w-40"/><Skeleton className="h-4 w-64"/><Skeleton className="h-40 w-full"/></CardContent></Card></>
  const firstError = cvs.error ?? offers.error ?? analyses.error
  const recentCvs = [...(cvs.data ?? [])].sort((a, b) => Date.parse(b.uploaded_at) - Date.parse(a.uploaded_at)).slice(0, 5)
  const recentAnalyses = [...(analyses.data ?? [])].sort((a, b) => Date.parse(b.created_at) - Date.parse(a.created_at)).slice(0, 5)
  const activity = activityFromDates((analyses.data ?? []).map((item) => item.created_at))
  const metrics = [
    { label: 'CV importés', value: cvs.data?.length, icon: FileText, href: '/cvs' },
    { label: 'Offres', value: offers.data?.length, icon: BriefcaseBusiness, href: '/offers' },
    { label: 'Analyses', value: analyses.data?.length, icon: Activity, href: '/analyses' },
    { label: 'Nom à confirmer', value: cvs.data?.filter((cv) => cv.name_status === 'needs_confirmation').length, icon: UserRoundCheck, href: '/cvs?status=needs_confirmation' },
  ]
  return (
    <div className="flex flex-col gap-6">
      <section className="flex flex-col gap-5 rounded-2xl border border-primary/10 bg-gradient-to-r from-accent via-card to-background p-6 sm:flex-row sm:items-center sm:justify-between sm:p-8">
        <div className="max-w-2xl"><p className="mb-2 text-xs font-semibold uppercase tracking-[0.12em] text-primary">Espace de travail</p><h2 className="text-[26px] font-semibold tracking-tight sm:text-[28px]">Analysez les compétences, gardez les preuves.</h2><p className="mt-2 text-sm text-muted-foreground">Suivez vos CV, vos offres et les lots d’analyse envoyés au backend.</p></div>
        <Button render={<Link href="/analyses/new"/>} size="lg"><Sparkles data-icon="inline-start"/>Nouvelle analyse</Button>
      </section>

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {metrics.map(({ label, value, icon: Icon, href }, index) => <motion.div key={label} initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: index * 0.04 }}><Link href={href} className="block"><Card className="transition-transform hover:-translate-y-0.5 motion-reduce:transition-none motion-reduce:hover:transform-none"><CardContent className="flex items-center justify-between gap-3 p-5"><div><p className="text-sm text-muted-foreground">{label}</p><p className="mt-2 text-2xl font-semibold tabular-nums"><AnimatedCount value={value}/></p></div><span className="grid size-10 place-items-center rounded-xl bg-accent text-primary"><Icon className="size-5"/></span></CardContent></Card></Link></motion.div>)}
      </div>

      {firstError && <ErrorState message={firstError instanceof Error ? firstError.message : 'Les données du tableau de bord sont partiellement indisponibles.'} onRetry={() => { void cvs.refetch(); void offers.refetch(); void analyses.refetch() }} />}

      <Card>
        <CardHeader className="flex-row items-start justify-between"><div><CardTitle>Activité des analyses</CardTitle><p className="mt-1 text-sm text-muted-foreground">Nombre de lots par date réelle de création.</p></div><Activity className="size-5 text-muted-foreground"/></CardHeader>
        <CardContent className="h-72">
          {activity.length ? <ResponsiveContainer width="100%" height="100%"><LineChart data={activity} margin={{ left: -20, right: 8, top: 8, bottom: 4 }}><CartesianGrid stroke="var(--border)" strokeDasharray="3 3" vertical={false}/><XAxis dataKey="date" axisLine={false} tickLine={false} tick={{ fill: 'var(--muted-foreground)', fontSize: 12 }}/><YAxis allowDecimals={false} axisLine={false} tickLine={false} tick={{ fill: 'var(--muted-foreground)', fontSize: 12 }}/><Tooltip contentStyle={{ background: 'var(--popover)', borderColor: 'var(--border)', borderRadius: 'var(--radius)', color: 'var(--popover-foreground)' }}/><Line type="monotone" dataKey="count" name="Lots" stroke="var(--chart-1)" strokeWidth={2.5} dot={{ fill: 'var(--chart-1)', r: 3 }}/></LineChart></ResponsiveContainer> : <EmptyState icon={Activity} title="Aucune activité" description="Le graphique apparaîtra lorsque l’API renverra des analyses."/>}
        </CardContent>
      </Card>

      <div className="grid gap-4 xl:grid-cols-2">
        <Card>
          <CardHeader className="flex-row items-center justify-between"><CardTitle>Analyses récentes</CardTitle><Button variant="ghost" size="sm" render={<Link href="/analyses"/>}>Tout voir<ArrowRight data-icon="inline-end"/></Button></CardHeader>
          <CardContent className="p-0">
            {recentAnalyses.length ? <div className="divide-y divide-border">{recentAnalyses.map((analysis) => { const finished = analysis.items.filter((item) => item.status === 'completed').length; const total = analysis.items.length; return <Link key={analysis.id} href={`/analyses/${analysis.id}`} className="flex items-center justify-between gap-4 px-5 py-4 transition-colors hover:bg-muted/50"><div className="min-w-0 flex-1"><p className="truncate font-medium">Lot #{analysis.id}</p><p className="mt-1 text-xs text-muted-foreground">{formatDate(analysis.created_at)} · {total} CV</p><div className="mt-2 flex items-center gap-2"><Progress value={total ? finished / total * 100 : 0} className="h-1.5 max-w-40" aria-label={`${finished} CV terminés sur ${total}`}/><span className="whitespace-nowrap text-xs text-muted-foreground">{finished}/{total} terminés</span></div></div><Badge variant={analysis.status === 'completed' ? 'success' : analysis.status === 'error' ? 'destructive' : 'warning'}>{formatAsyncStatus(analysis.status)}</Badge></Link>})}</div> : <div className="p-5"><EmptyState icon={Activity} title="Aucune analyse" description="Les lots réels apparaîtront ici après leur lancement." action={<Button size="sm" render={<Link href="/analyses/new"/>}>Lancer une analyse</Button>}/></div>}
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="flex-row items-center justify-between"><CardTitle>CV récemment importés</CardTitle><Button variant="ghost" size="sm" render={<Link href="/cvs"/>}>Tout voir<ArrowRight data-icon="inline-end"/></Button></CardHeader>
          <CardContent className="p-0">
            {recentCvs.length ? <div className="divide-y divide-border">{recentCvs.map((cv) => <Link key={cv.id} href={`/cvs/${cv.id}`} className="flex items-center gap-3 px-5 py-3.5 transition-colors hover:bg-muted/50"><CandidateAvatar name={cv.candidate_name} className="size-9"/><div className="min-w-0 flex-1"><p className="truncate font-medium">{cv.candidate_name}</p><p className="truncate text-xs text-muted-foreground">{cv.filename} · {formatDate(cv.uploaded_at)}</p></div>{cv.name_status === 'needs_confirmation' && <Badge variant="warning">Nom à confirmer</Badge>}</Link>)}</div> : <div className="p-5"><EmptyState icon={FileText} title="Aucun CV" description="Les fichiers enregistrés par l’API apparaîtront ici." action={<Button size="sm" render={<Link href="/cvs?import=1"/>}>Importer des CV</Button>}/></div>}
          </CardContent>
        </Card>
      </div>
    </div>
  )
}