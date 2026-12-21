'use client'

import { useEffect, useMemo, useState } from 'react'
import { ClipboardCheck } from 'lucide-react'
import { EmptyState } from '@/components/shared/page-states'
import { ResultsCandidateDetail } from '@/features/analyses/components/results-candidate-detail'
import { ResultsCandidateList } from '@/features/analyses/components/results-candidate-list'
import type { AnalysisResults } from '@/types/api'

/** Onglet Résultats : vue d’ensemble du lot, puis un candidat à la fois (liste à gauche, détail à droite). */
export function ResultsExplorer({ batchId, data }: { batchId: number; data: AnalysisResults }) {
  const cvs = useMemo(() => [...data.cvs].sort((a, b) => a.candidate_name.localeCompare(b.candidate_name, 'fr')), [data.cvs])
  const [selectedCvId, setSelectedCvId] = useState<number | null>(null)
  // Sur mobile, un seul panneau est visible à la fois : la liste ou le détail.
  const [listOpen, setListOpen] = useState(true)
  const selectedCv = cvs.find((cv) => cv.cv_id === selectedCvId) ?? null

  useEffect(() => {
    if (cvs.length && !cvs.some((cv) => cv.cv_id === selectedCvId)) setSelectedCvId(cvs[0].cv_id)
  }, [cvs, selectedCvId])

  if (!cvs.length) return <EmptyState icon={ClipboardCheck} title="Aucun résultat" description="Ce lot ne contient pas encore de résultats d’analyse."/>

  return <div className="flex flex-col gap-4">
    <div className="grid items-start gap-4 lg:grid-cols-[21rem_minmax(0,1fr)]">
      <div className={`lg:sticky lg:top-4 ${listOpen ? '' : 'hidden lg:block'}`}><ResultsCandidateList cvs={cvs} selectedCvId={selectedCvId} onSelect={(cvId) => { setSelectedCvId(cvId); setListOpen(false) }}/></div>
      <div className={`min-w-0 ${listOpen ? 'hidden lg:block' : ''}`}>{selectedCv && <ResultsCandidateDetail key={selectedCv.cv_id} batchId={batchId} cv={selectedCv} requirements={data.requirements} onBack={() => setListOpen(true)}/>}</div>
    </div>
    <p className="text-xs text-muted-foreground">Les résultats sont présentés par ordre alphabétique, sans classement de candidats. Une personne doit vérifier chaque preuve.</p>
  </div>
}