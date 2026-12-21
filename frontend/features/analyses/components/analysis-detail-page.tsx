'use client'

import { useEffect, useRef, useState } from 'react'
import { motion } from 'motion/react'
import Link from 'next/link'
import { useRouter } from 'next/navigation'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { ArrowLeft, CircleHelp, RotateCw, Trash2 } from 'lucide-react'
import { toast } from 'sonner'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent } from '@/components/ui/card'
import { Progress } from '@/components/ui/progress'
import { AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription, AlertDialogFooter, AlertDialogHeader, AlertDialogTitle } from '@/components/ui/alert-dialog'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { CandidateAvatar } from '@/components/shared/candidate-avatar'
import { EmptyState, ErrorState, LoadingState, MatrixLoadingState, PageHeading } from '@/components/shared/page-states'
import { useAnalysis, useAnalysisResults } from '@/features/analyses/hooks/use-analyses'
import { analysesService } from '@/features/analyses/services/analyses'
import { ResultsExplorer } from '@/features/analyses/components/results-explorer'
import { formatApiError } from '@/lib/api/errors'
import { formatAsyncStatus } from '@/types/utils'
import type { AnalysisItem } from '@/types/api'

function statusVariant(status: string) {
  return status === 'completed' ? 'success' as const : status === 'error' ? 'destructive' as const : 'warning' as const
}

function ProgressItem({ item, requirementsCount, onRetry, retrying }: { item: AnalysisItem; requirementsCount?: number; onRetry: () => void; retrying: boolean }) {
  const analyzed = Math.min(item.result_count, requirementsCount ?? item.result_count)
  const percent = item.status === 'completed' ? 100 : requirementsCount ? Math.round(analyzed / requirementsCount * 100) : undefined
  return <div className="grid gap-3 rounded-xl border border-border p-4 sm:grid-cols-[minmax(0,1fr)_auto] sm:items-center"><div className="flex min-w-0 items-center gap-3"><CandidateAvatar name={item.candidate_name} className="size-9"/><div className="min-w-0 flex-1"><p className="truncate font-medium">{item.candidate_name}</p><p className="truncate text-xs text-muted-foreground">{item.filename}</p>{requirementsCount !== undefined && <p className="mt-1 text-xs text-muted-foreground">Exigences {analyzed}/{requirementsCount}</p>}{item.error && <p role="alert" className="mt-2 text-sm text-destructive">{item.error}</p>}{item.status !== 'error' && <div className="mt-2 flex items-center gap-2"><Progress value={item.status === 'pending' ? 0 : percent ?? null} className="h-1.5 flex-1" aria-label={`Analyse de ${item.candidate_name}`}/><span className="w-10 shrink-0 text-right text-xs font-medium tabular-nums text-muted-foreground">{item.status === 'pending' ? '0 %' : percent === undefined ? '…' : `${percent} %`}</span></div>}</div></div><div className="flex items-center justify-between gap-3 sm:justify-end"><Badge variant={statusVariant(item.status)}>{item.status === 'running' && <span className="relative inline-flex size-2 motion-reduce:animate-none"><span className="absolute size-full animate-ping rounded-full bg-current opacity-50 motion-reduce:animate-none"/><span className="relative size-2 rounded-full bg-current"/></span>}{item.status === 'running' ? 'En cours' : item.status === 'pending' ? 'En attente' : item.status === 'completed' ? 'Terminé' : 'Erreur'}</Badge>{item.status === 'error' && <Button size="sm" variant="outline" onClick={onRetry} disabled={retrying}><RotateCw data-icon="inline-start"/>{retrying ? 'Relance…' : 'Relancer'}</Button>}</div></div>
}

function OverallProgress({ items, requirementsCount }: { items: AnalysisItem[]; requirementsCount?: number }) {
  const finished = items.filter((item) => item.status === 'completed' || item.status === 'error').length
  const percent = requirementsCount
    ? Math.round(items.reduce((sum, item) => sum + (item.status === 'completed' ? requirementsCount : Math.min(item.result_count, requirementsCount)), 0) / (items.length * requirementsCount) * 100)
    : Math.round(items.filter((item) => item.status === 'completed').length / items.length * 100)
  return <div className="rounded-xl bg-muted/40 p-4"><div className="mb-2 flex items-baseline justify-between gap-3"><p className="text-sm font-medium">Progression globale</p><p className="text-sm tabular-nums text-muted-foreground"><span className="text-base font-semibold text-foreground">{percent} %</span> · {finished}/{items.length} CV traités</p></div><Progress value={percent} className="h-2" aria-label="Progression globale de l’analyse"/></div>
}

export function AnalysisDetailPage({ id, initialTab = 'progress' }: { id: number; initialTab?: string }) {
  const queryClient = useQueryClient()
  const router = useRouter()
  const analysis = useAnalysis(id)
  const [confirmDelete, setConfirmDelete] = useState(false)
  const [deleted, setDeleted] = useState(false)
  const deletedRef = useRef(false)
  const batchIsActive = Boolean(analysis.data && (analysis.data.status === 'pending' || analysis.data.status === 'running' || analysis.data.items.some((item) => item.status === 'pending' || item.status === 'running')))
  const results = useAnalysisResults(id, Boolean(analysis.data), batchIsActive)
  const [retryingId, setRetryingId] = useState<number | null>(null)
  const [activeTab, setActiveTab] = useState('progress')
  const previousStatus = useRef<string | null>(null)
  const initialTabApplied = useRef(false)
  const resultsReady = Boolean(results.data)
  useEffect(() => {
    if (initialTab === 'results' && resultsReady && !initialTabApplied.current) {
      initialTabApplied.current = true
      setActiveTab('results')
    }
  }, [initialTab, resultsReady])
  useEffect(() => {
    const status = analysis.data?.status
    const previous = previousStatus.current
    if (status === 'completed' && (previous === 'pending' || previous === 'running')) {
      toast.success('Analyse terminée')
      setActiveTab('results')
    }
    previousStatus.current = status ?? null
  }, [analysis.data?.status])
  useEffect(() => () => { if (deletedRef.current) queryClient.removeQueries({ queryKey: ['analyses', id] }) }, [id, queryClient])
  const remove = useMutation({
    mutationFn: () => analysesService.remove(id),
    onSuccess: async () => { deletedRef.current = true; setDeleted(true); setConfirmDelete(false); toast.success('Analyse supprimée.'); router.replace('/analyses'); await Promise.all([queryClient.invalidateQueries({ queryKey: ['analyses'], exact: true }), queryClient.invalidateQueries({ queryKey: ['results'] }), queryClient.invalidateQueries({ queryKey: ['evaluation'] }), queryClient.invalidateQueries({ queryKey: ['dashboard'] })]) },
    onError: (error) => { toast.error(formatApiError(error)); setConfirmDelete(false) },
  })
  const retry = useMutation({ mutationFn: ({ itemId }: { itemId: number }) => analysesService.retryItem(id, itemId), onSuccess: async () => { await Promise.all([queryClient.invalidateQueries({ queryKey: ['analyses', id] }), queryClient.invalidateQueries({ queryKey: ['analyses', id, 'results'] }), queryClient.invalidateQueries({ queryKey: ['analyses'] })]); toast.success('Analyse relancée.') }, onError: (error) => toast.error(formatApiError(error)), onSettled: () => setRetryingId(null) })

  if (deleted) return <><PageHeading title="Analyse supprimée"/><LoadingState rows={2}/></>
  if (!Number.isInteger(id) || id <= 0) return <EmptyState icon={RotateCw} title="Analyse introuvable" description="L’identifiant fourni n’est pas valide."/>
  if (analysis.isPending) return <><PageHeading title="Analyse"/><LoadingState rows={4}/></>
  if (analysis.isError) return <><Button variant="ghost" size="sm" render={<Link href="/analyses"/>} className="w-fit px-0"><ArrowLeft data-icon="inline-start"/>Retour aux analyses</Button><ErrorState message={formatApiError(analysis.error)} onRetry={() => void analysis.refetch()}/></>
  const batch = analysis.data
  return <div className="flex flex-col gap-5"><Button variant="ghost" size="sm" render={<Link href="/analyses"/>} className="w-fit px-0 text-muted-foreground"><ArrowLeft data-icon="inline-start"/>Retour aux analyses</Button>
    <PageHeading title={`Lot d’analyse #${batch.id}`} description={results.data?.offer.title ?? `Offre #${batch.offer_id}`} actions={<div className="flex flex-wrap items-center gap-2"><Badge variant={statusVariant(batch.status)}>{formatAsyncStatus(batch.status)}</Badge><Button variant="outline" size="sm" onClick={() => setConfirmDelete(true)}><Trash2 data-icon="inline-start"/>Supprimer</Button></div>}/>
    {activeTab !== 'results' && <div role="note" className="flex items-start gap-2 rounded-xl border border-info/20 bg-info/10 p-4 text-sm text-info"><CircleHelp className="mt-0.5 size-4 shrink-0"/>Cette analyse est une aide à l’analyse, pas une décision. Vérifiez les preuves et le contexte de chaque CV.</div>}
    <Tabs value={activeTab} onValueChange={(value) => setActiveTab(String(value))} className="gap-4"><TabsList variant="line"><TabsTrigger value="progress" className="relative after:hidden">Progression{activeTab === 'progress' && <motion.span layoutId="analysis-tab-indicator" aria-hidden="true" className="absolute inset-x-2 -bottom-1 h-0.5 rounded-full bg-primary" transition={{ type: 'spring', stiffness: 400, damping: 35 }}/>}</TabsTrigger><TabsTrigger value="results" disabled={!resultsReady} className="relative after:hidden">Résultats{activeTab === 'results' && <motion.span layoutId="analysis-tab-indicator" aria-hidden="true" className="absolute inset-x-2 -bottom-1 h-0.5 rounded-full bg-primary" transition={{ type: 'spring', stiffness: 400, damping: 35 }}/>}</TabsTrigger></TabsList>
      <TabsContent value="progress"><Card><CardContent className="flex flex-col gap-3 p-4">{batch.items.length > 0 && <OverallProgress items={batch.items} requirementsCount={results.data?.requirements.length}/>}{batch.items.length ? batch.items.map((item) => <ProgressItem key={item.id} item={item} requirementsCount={results.data?.requirements.length} retrying={retryingId === item.id} onRetry={() => { setRetryingId(item.id); retry.mutate({ itemId: item.id }) }}/>) : <EmptyState icon={RotateCw} title="Aucun CV dans ce lot" description="L’API n’a retourné aucun élément pour cette analyse."/>}</CardContent></Card></TabsContent>
      <TabsContent value="results">{results.isError ? <ErrorState message={formatApiError(results.error)} onRetry={() => void results.refetch()}/> : results.data ? <ResultsExplorer batchId={id} data={results.data}/> : <MatrixLoadingState/>}</TabsContent>
    </Tabs>
    <AlertDialog open={confirmDelete} onOpenChange={(open) => !open && !remove.isPending && setConfirmDelete(false)}><AlertDialogContent><AlertDialogHeader><AlertDialogTitle>Supprimer cette analyse ?</AlertDialogTitle><AlertDialogDescription>Le lot #{batch.id} sera supprimé avec ses résultats et les relectures associées. L’offre et les CV ne sont pas supprimés. Cette action est irréversible.</AlertDialogDescription></AlertDialogHeader><AlertDialogFooter><AlertDialogCancel disabled={remove.isPending}>Annuler</AlertDialogCancel><AlertDialogAction disabled={remove.isPending} onClick={(event) => { event.preventDefault(); remove.mutate() }}>{remove.isPending ? 'Suppression…' : 'Supprimer'}</AlertDialogAction></AlertDialogFooter></AlertDialogContent></AlertDialog>
  </div>
}