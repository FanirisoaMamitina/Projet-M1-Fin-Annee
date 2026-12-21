'use client'

import { useState } from 'react'
import Link from 'next/link'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { toast } from 'sonner'
import { motion, useReducedMotion } from 'motion/react'
import { Activity, Plus, ArrowUpRight, Trash2 } from 'lucide-react'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent } from '@/components/ui/card'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription, AlertDialogFooter, AlertDialogHeader, AlertDialogTitle } from '@/components/ui/alert-dialog'
import { EmptyState, ErrorState, PageHeading, TableLoadingState } from '@/components/shared/page-states'
import { useAnalyses } from '@/features/analyses/hooks/use-analyses'
import { analysesService } from '@/features/analyses/services/analyses'
import { useOffers } from '@/features/offers/hooks/use-offers'
import { formatApiError } from '@/lib/api/errors'
import { formatAsyncStatus, formatDate } from '@/types/utils'
import type { AnalysisBatch } from '@/types/api'

function statusVariant(status: string) {
  if (status === 'completed') return 'success' as const
  if (status === 'error') return 'destructive' as const
  return 'warning' as const
}

export function AnalysesListPage() {
  const reduceMotion = useReducedMotion()
  const queryClient = useQueryClient()
  const analyses = useAnalyses()
  const offers = useOffers()
  const [deleting, setDeleting] = useState<AnalysisBatch | null>(null)
  const deleteMutation = useMutation({
    mutationFn: (batchId: number) => analysesService.remove(batchId),
    onSuccess: async (_data, batchId) => { queryClient.removeQueries({ queryKey: ['analyses', batchId] }); await Promise.all([queryClient.invalidateQueries({ queryKey: ['analyses'] }), queryClient.invalidateQueries({ queryKey: ['results'] }), queryClient.invalidateQueries({ queryKey: ['evaluation'] }), queryClient.invalidateQueries({ queryKey: ['dashboard'] })]); toast.success('Analyse supprimée.'); setDeleting(null) },
    onError: (error) => { toast.error(formatApiError(error)); setDeleting(null) },
  })
  if (analyses.isPending || offers.isPending) return <><PageHeading title="Analyses" description="Historique des lots envoyés au backend."/><TableLoadingState columns={5}/></>
  if (analyses.isError) return <><PageHeading title="Analyses" description="Historique des lots envoyés au backend."/><ErrorState message={formatApiError(analyses.error)} onRetry={() => void analyses.refetch()}/></>
  if (offers.isError) return <><PageHeading title="Analyses" description="Historique des lots envoyés au backend."/><ErrorState message={formatApiError(offers.error)} onRetry={() => void offers.refetch()}/></>
  const offerById = new Map((offers.data ?? []).map((offer) => [offer.id, offer.title]))
  const rows = [...(analyses.data ?? [])].sort((a, b) => Date.parse(b.created_at) - Date.parse(a.created_at))
  return <div className="flex flex-col gap-5"><PageHeading title="Analyses" description="Historique des lots envoyés au backend." actions={<Button render={<Link href="/analyses/new"/>}><Plus data-icon="inline-start"/>Nouvelle analyse</Button>}/><Card><CardContent className="p-0">{rows.length ? <div className="overflow-x-auto"><Table><TableHeader><TableRow><TableHead>Offre</TableHead><TableHead>Date</TableHead><TableHead>CV</TableHead><TableHead>Statut</TableHead><TableHead className="text-right">Résultats</TableHead><TableHead className="w-16 text-right">Actions</TableHead></TableRow></TableHeader><TableBody>{rows.map((batch, index) => <motion.tr key={batch.id} initial={reduceMotion ? false : { opacity: 0, y: 5 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.16, delay: reduceMotion ? 0 : Math.min(index * 0.025, 0.18) }}><TableCell><Link href={`/analyses/${batch.id}`} className="font-medium hover:text-primary">{offerById.get(batch.offer_id) ?? `Offre #${batch.offer_id}`}</Link></TableCell><TableCell className="whitespace-nowrap text-muted-foreground">{formatDate(batch.created_at)}</TableCell><TableCell>{batch.items.length}</TableCell><TableCell><Badge variant={statusVariant(batch.status)}>{formatAsyncStatus(batch.status)}</Badge></TableCell><TableCell className="text-right"><Button variant="outline" size="sm" render={<Link href={`/analyses/${batch.id}?tab=results`}/>}>Résultats<ArrowUpRight data-icon="inline-end"/></Button></TableCell><TableCell className="text-right"><Button variant="ghost" size="icon" aria-label={`Supprimer le lot d’analyse #${batch.id}`} onClick={() => setDeleting(batch)}><Trash2 className="text-muted-foreground"/></Button></TableCell></motion.tr>)}</TableBody></Table></div> : <div className="p-4"><EmptyState icon={Activity} title="Aucun lot" description="Les analyses réelles apparaîtront ici après leur lancement." action={<Button render={<Link href="/analyses/new"/>}><Plus data-icon="inline-start"/>Lancer une analyse</Button>}/></div>}</CardContent></Card><AlertDialog open={Boolean(deleting)} onOpenChange={(open) => !open && !deleteMutation.isPending && setDeleting(null)}><AlertDialogContent><AlertDialogHeader><AlertDialogTitle>Supprimer cette analyse ?</AlertDialogTitle><AlertDialogDescription>Le lot #{deleting?.id} ({deleting ? offerById.get(deleting.offer_id) ?? `Offre #${deleting.offer_id}` : ''}) sera supprimé avec ses résultats et les relectures associées. L’offre et les CV ne sont pas supprimés. Cette action est irréversible.</AlertDialogDescription></AlertDialogHeader><AlertDialogFooter><AlertDialogCancel disabled={deleteMutation.isPending}>Annuler</AlertDialogCancel><AlertDialogAction disabled={deleteMutation.isPending} onClick={(event) => { event.preventDefault(); if (deleting) deleteMutation.mutate(deleting.id) }}>{deleteMutation.isPending ? 'Suppression…' : 'Supprimer'}</AlertDialogAction></AlertDialogFooter></AlertDialogContent></AlertDialog></div>
}