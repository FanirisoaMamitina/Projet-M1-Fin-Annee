'use client'

import { useEffect, useMemo, useState } from 'react'
import { Check, ClipboardCheck } from 'lucide-react'
import { Progress } from '@/components/ui/progress'
import { Select, SelectContent, SelectGroup, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { EmptyState, ErrorState, LoadingState, PageHeading } from '@/components/shared/page-states'
import { useAnalyses, useAnalysisResults } from '@/features/analyses/hooks/use-analyses'
import { CandidateDetail } from '@/features/review/components/candidate-detail'
import { CandidateList } from '@/features/review/components/candidate-list'
import { isReviewed, reviewedCount } from '@/features/review/components/status'
import { formatApiError } from '@/lib/api/errors'

const TITLE = 'Vérification humaine'
const DESCRIPTION = 'Choisissez un candidat, puis contrôlez chaque critère : l’outil prépare l’analyse, vous gardez la décision.'

export function ReviewPage() {
  const analyses = useAnalyses()
  const batches = useMemo(() => [...(analyses.data ?? [])].sort((a, b) => Date.parse(b.created_at) - Date.parse(a.created_at)), [analyses.data])
  const [batchId, setBatchId] = useState<number | null>(null)
  const [selectedCvId, setSelectedCvId] = useState<number | null>(null)
  // Sur mobile, un seul panneau est visible à la fois : la liste ou le détail.
  const [listOpen, setListOpen] = useState(true)
  const activeBatch = batches.find((batch) => batch.id === batchId)
  const keepPolling = Boolean(activeBatch && (activeBatch.status === 'pending' || activeBatch.status === 'running' || activeBatch.items.some((item) => item.status === 'pending' || item.status === 'running')))
  const resultsQuery = useAnalysisResults(batchId ?? 0, batchId !== null, keepPolling)
  const cvs = useMemo(() => resultsQuery.data?.cvs ?? [], [resultsQuery.data])
  const requirements = resultsQuery.data?.requirements ?? []
  const selectedCv = cvs.find((cv) => cv.cv_id === selectedCvId) ?? null

  const totalResults = cvs.reduce((sum, cv) => sum + cv.results.length, 0)
  const totalReviewed = cvs.reduce((sum, cv) => sum + reviewedCount(cv.results), 0)
  const doneCandidates = cvs.filter((cv) => cv.results.length > 0 && reviewedCount(cv.results) === cv.results.length).length
  const progressPercent = totalResults ? Math.round(totalReviewed / totalResults * 100) : 0

  // Candidat suivant à relire (après le candidat courant, en repartant du début si besoin).
  const nextTodo = useMemo(() => {
    const index = cvs.findIndex((cv) => cv.cv_id === selectedCvId)
    const ordered = [...cvs.slice(index + 1), ...cvs.slice(0, Math.max(index, 0))]
    return ordered.find((cv) => cv.cv_id !== selectedCvId && cv.results.some((result) => !isReviewed(result))) ?? null
  }, [cvs, selectedCvId])

  // Lien direct depuis la page Résultats d’un lot : /review?batch=12&cv=34
  useEffect(() => {
    const params = new URLSearchParams(window.location.search)
    const batch = Number(params.get('batch'))
    const cv = Number(params.get('cv'))
    if (Number.isInteger(batch) && batch > 0) setBatchId(batch)
    if (Number.isInteger(cv) && cv > 0) { setSelectedCvId(cv); setListOpen(false) }
  }, [])

  useEffect(() => {
    if (batchId === null && batches.length) setBatchId(batches[0].id)
  }, [batchId, batches])

  // Sélectionne automatiquement le premier candidat à relire (ou le premier de la liste).
  useEffect(() => {
    if (!cvs.length || cvs.some((cv) => cv.cv_id === selectedCvId)) return
    setSelectedCvId((cvs.find((cv) => cv.results.some((result) => !isReviewed(result))) ?? cvs[0]).cv_id)
  }, [cvs, selectedCvId])

  if (analyses.isPending) return <><PageHeading title={TITLE} description={DESCRIPTION}/><LoadingState/></>
  if (analyses.isError) return <><PageHeading title={TITLE}/><ErrorState message={formatApiError(analyses.error)} onRetry={() => void analyses.refetch()}/></>

  const currentBatchId = batchId ?? batches[0]?.id
  const batchSelect = currentBatchId ? <Select value={String(currentBatchId)} onValueChange={(value) => { setBatchId(Number(value)); setSelectedCvId(null); setListOpen(true) }}>
    <SelectTrigger className="w-full sm:w-64" aria-label="Choisir un lot"><SelectValue placeholder="Choisir un lot">{(value: string) => { const batch = batches.find((item) => String(item.id) === value); return batch ? `Lot #${batch.id} · ${batch.items.length} CV` : 'Choisir un lot' }}</SelectValue></SelectTrigger>
    <SelectContent><SelectGroup>{batches.map((batch) => <SelectItem key={batch.id} value={String(batch.id)}>Lot #{batch.id} · {batch.items.length} CV</SelectItem>)}</SelectGroup></SelectContent>
  </Select> : undefined

  return <div className="flex flex-col gap-5">
    <PageHeading title={TITLE} description={DESCRIPTION} actions={batchSelect}/>
    {!batches.length ? <EmptyState icon={Check} title="Aucun lot à relire" description="Lancez d’abord une analyse (page Analyses) : ses résultats apparaîtront ici."/> : resultsQuery.isPending ? <LoadingState/> : resultsQuery.isError ? <ErrorState message={formatApiError(resultsQuery.error)} onRetry={() => void resultsQuery.refetch()}/> : <>
      <section aria-label="Avancement global" className="flex flex-col gap-3 rounded-xl bg-card p-4 ring-1 ring-foreground/10 sm:flex-row sm:items-center sm:gap-6">
        <div className="min-w-0 flex-1">
          <p className="truncate text-sm text-muted-foreground">Offre : <span className="font-medium text-foreground">{resultsQuery.data?.offer.title}</span></p>
          <div className="mt-2 flex items-center gap-3"><Progress value={progressPercent} className="h-2 flex-1" aria-label="Avancement de la relecture du lot"/><span className="text-sm font-semibold tabular-nums">{progressPercent} %</span></div>
        </div>
        <p className="text-sm tabular-nums text-muted-foreground"><span className="font-semibold text-foreground">{totalReviewed}/{totalResults}</span> critères relus · <span className="font-semibold text-foreground">{doneCandidates}/{cvs.length}</span> candidats terminés</p>
      </section>
      {!cvs.length ? <EmptyState icon={ClipboardCheck} title="Aucun CV dans ce lot" description="Ce lot ne contient pas encore de résultats à relire."/> : <div className="grid items-start gap-4 lg:grid-cols-[21rem_minmax(0,1fr)]">
        <div className={`lg:sticky lg:top-4 ${listOpen ? '' : 'hidden lg:block'}`}><CandidateList cvs={cvs} selectedCvId={selectedCvId} onSelect={(cvId) => { setSelectedCvId(cvId); setListOpen(false) }}/></div>
        <div className={`min-w-0 ${listOpen ? 'hidden lg:block' : ''}`}>{selectedCv ? <CandidateDetail key={`${currentBatchId}-${selectedCv.cv_id}`} batchId={currentBatchId ?? 0} cv={selectedCv} requirements={requirements} hasNextCandidate={Boolean(nextTodo)} onNextCandidate={() => nextTodo && setSelectedCvId(nextTodo.cv_id)} onBack={() => setListOpen(true)}/> : <EmptyState icon={ClipboardCheck} title="Sélectionnez un candidat" description="Choisissez un candidat dans la liste pour afficher ses critères à relire."/>}</div>
      </div>}
    </>}
  </div>
}