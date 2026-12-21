'use client'

import { useEffect, useRef, useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Bot, Eye, EyeOff, LoaderCircle, Quote, X } from 'lucide-react'
import { toast } from 'sonner'
import { Button } from '@/components/ui/button'
import { Textarea } from '@/components/ui/textarea'
import { AiVoice } from '@/features/analyses/components/ai-voice'
import { ACTION_LABEL, STATUS_HELP, STATUS_LABEL, StatusIcon, VERDICTS, type Verdict } from '@/features/review/components/status'
import { useReviewResult } from '@/features/review/hooks/use-review-result'
import { reviewService } from '@/features/review/services/review'
import { formatApiError } from '@/lib/api/errors'
import type { AnalysisRequirement, AnalysisResultCell } from '@/types/api'
import type { ReviewActionPayload } from '@/types/api'

type Correction = { id: number; action: string; note?: string | null; evidence_text?: string | null }

/** Texte du CV : l’extrait trouvé est surligné et l’évaluateur peut sélectionner un passage comme preuve. */
function CvText({ text, highlight, onSelect }: { text: string; highlight: string; onSelect?: (passage: string) => void }) {
  const ref = useRef<HTMLDivElement>(null)
  const segments = highlight ? text.split(highlight) : [text]
  useEffect(() => {
    const container = ref.current
    const mark = container?.querySelector('mark') as HTMLElement | null
    if (container && mark) container.scrollTop = Math.max(mark.offsetTop - container.clientHeight / 2, 0)
  }, [text, highlight])
  const pickSelection = () => {
    if (!onSelect) return
    const selection = window.getSelection()
    const value = selection?.toString().trim() ?? ''
    if (value && selection?.anchorNode && ref.current?.contains(selection.anchorNode)) onSelect(value)
  }
  return <div ref={ref} onMouseUp={pickSelection} className={`relative max-h-64 overflow-auto whitespace-pre-wrap rounded-lg border border-border bg-muted/30 p-4 text-sm leading-6 ${onSelect ? 'cursor-text selection:bg-primary/30' : ''}`}>
    {segments.flatMap((segment, index) => index < segments.length - 1
      ? [<span key={`s${index}`}>{segment}</span>, <mark key={`m${index}`} className="rounded bg-warning/40 px-0.5 text-foreground">{highlight}</mark>]
      : [<span key={`s${index}`}>{segment}</span>])}
  </div>
}

/** Relecture d’un critère : 1) ce que l’outil a trouvé, 2) le verdict de l’évaluateur. */
export function RequirementReview({ batchId, cell, requirement, onSaved }: { batchId: number; cell: AnalysisResultCell; requirement?: AnalysisRequirement; onSaved: (resultId: number) => void }) {
  const queryClient = useQueryClient()
  const detail = useReviewResult(cell.result_id, true)
  const [verdict, setVerdict] = useState<Verdict>(cell.status)
  const [note, setNote] = useState('')
  const [passage, setPassage] = useState('')
  const [showCv, setShowCv] = useState(false)
  const [askAi, setAskAi] = useState(false)
  const [error, setError] = useState('')

  const status: Verdict = detail.data?.status ?? cell.status
  const evidence = detail.data?.evidence ?? cell.evidence ?? ''
  const extractedText = detail.data?.extracted_text ?? ''
  const history = (detail.data?.corrections ?? []) as Correction[]
  const changed = verdict !== status
  const needsPassage = verdict !== 'not_found' && !evidence
  const cvOpen = showCv || needsPassage

  const mutation = useMutation({
    mutationFn: (payload: ReviewActionPayload) => reviewService.submit(cell.result_id, payload),
    onSuccess: async () => {
      toast.success('Relecture enregistrée.')
      onSaved(cell.result_id)
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ['results', cell.result_id] }),
        queryClient.invalidateQueries({ queryKey: ['analyses', batchId, 'results'] }),
        queryClient.invalidateQueries({ queryKey: ['analyses'] }),
      ])
    },
    onError: (failure) => setError(formatApiError(failure)),
  })

  const submit = () => {
    const trimmed = note.trim()
    if (changed && trimmed.length < 3) { setError('Expliquez votre correction en quelques mots (3 caractères minimum).'); return }
    if (trimmed && trimmed.length < 3) { setError('La note doit contenir au moins 3 caractères.'); return }
    if (needsPassage && !passage) { setError('Sélectionnez dans le texte du CV le passage qui prouve la compétence.'); setShowCv(true); return }
    setError('')
    const optionalNote = trimmed || undefined
    if (!changed) return mutation.mutate({ action: 'CONFIRM', note: optionalNote })
    if (verdict === 'not_found') return mutation.mutate({ action: 'REMOVE', evidence_text: evidence || undefined, note: trimmed })
    if (status === 'not_found' && verdict === 'found') return mutation.mutate({ action: 'ADD', evidence_text: passage, note: trimmed })
    return mutation.mutate({ action: 'SET_STATUS', final_status: verdict, evidence_text: needsPassage ? passage : undefined, note: trimmed })
  }

  const submitLabel = !changed ? (status === 'not_found' ? 'Confirmer l’absence' : 'Confirmer ce résultat') : 'Enregistrer ma correction'

  return <div className="space-y-6 border-t border-border bg-muted/20 px-5 py-5">
    <section aria-labelledby={`found-${cell.result_id}`} className="space-y-3">
      <h4 id={`found-${cell.result_id}`} className="flex items-center gap-2 text-sm font-semibold"><span className="grid size-5 place-items-center rounded-full bg-primary text-[11px] text-primary-foreground">1</span>Ce que l’outil a trouvé</h4>
      {evidence ? <blockquote className="flex gap-3 rounded-lg border-l-2 border-primary bg-card p-4 text-sm leading-6"><Quote className="mt-0.5 size-4 shrink-0 text-primary" aria-hidden="true"/><span>{evidence}</span></blockquote> : <p className="rounded-lg border border-dashed border-border bg-card p-4 text-sm text-muted-foreground">Aucun passage du CV n’a été retenu pour ce critère.</p>}
      {requirement?.expected_level && <p className="text-xs text-muted-foreground">Niveau attendu : {requirement.expected_level}</p>}
      <div className="flex flex-wrap items-center gap-2">
        {extractedText && !needsPassage && <Button type="button" size="sm" variant="outline" onClick={() => setShowCv((value) => !value)} aria-expanded={cvOpen}>{cvOpen ? <EyeOff data-icon="inline-start"/> : <Eye data-icon="inline-start"/>}{cvOpen ? 'Masquer le CV' : 'Voir dans le CV'}</Button>}
        {!askAi && <Button type="button" size="sm" variant="ghost" onClick={() => setAskAi(true)}><Bot data-icon="inline-start"/>Demander l’avis de l’IA (optionnel)</Button>}
      </div>
      {askAi && <AiVoice resultId={cell.result_id} skill={cell.skill} defaultOpen/>}
    </section>

    <section aria-labelledby={`verdict-${cell.result_id}`} className="space-y-3">
      <h4 id={`verdict-${cell.result_id}`} className="flex items-center gap-2 text-sm font-semibold"><span className="grid size-5 place-items-center rounded-full bg-primary text-[11px] text-primary-foreground">2</span>Votre verdict</h4>
      <div role="radiogroup" aria-label="Verdict de l’évaluateur" className="grid gap-2 sm:grid-cols-3">{VERDICTS.map((value) => {
        const active = verdict === value
        return <button key={value} type="button" role="radio" aria-checked={active} onClick={() => { setVerdict(value); setError('') }} className={`flex flex-col gap-1 rounded-lg border p-3 text-left transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring motion-reduce:transition-none ${active ? 'border-primary bg-primary/5 ring-1 ring-primary/40' : 'border-border bg-card hover:bg-muted/50'}`}>
          <span className="flex items-center gap-2 text-sm font-medium"><StatusIcon status={value} className="size-4"/>{STATUS_LABEL[value]}{value === status && <span className="ml-auto rounded bg-muted px-1.5 py-0.5 text-[10px] font-normal text-muted-foreground">Proposé par l’outil</span>}</span>
          <span className="text-xs leading-5 text-muted-foreground">{STATUS_HELP[value]}</span>
        </button>
      })}</div>

      {needsPassage && <div className="space-y-2 rounded-lg border border-primary/30 bg-primary/5 p-3">
        <p className="text-sm font-medium">Quel passage du CV prouve cette compétence ?</p>
        <p className="text-xs text-muted-foreground">Sélectionnez le texte avec la souris dans le CV ci-dessous. Il doit être recopié à l’identique.</p>
        {passage ? <div className="flex items-start gap-2 rounded-md bg-card p-3 text-sm"><Quote className="mt-0.5 size-4 shrink-0 text-primary" aria-hidden="true"/><span className="flex-1">{passage}</span><button type="button" onClick={() => setPassage('')} aria-label="Effacer le passage choisi" className="rounded p-0.5 text-muted-foreground hover:text-foreground"><X className="size-4"/></button></div> : <p className="text-xs italic text-muted-foreground">Aucun passage sélectionné pour le moment.</p>}
      </div>}

      {cvOpen && (detail.isPending ? <p role="status" className="flex items-center gap-2 text-sm text-muted-foreground"><LoaderCircle className="size-4 animate-spin" aria-hidden="true"/>Chargement du CV…</p> : extractedText ? <CvText text={extractedText} highlight={evidence} onSelect={needsPassage ? setPassage : undefined}/> : <p className="text-sm text-muted-foreground">Texte du CV indisponible.</p>)}

      <div className="space-y-1.5">
        <label htmlFor={`note-${cell.result_id}`} className="text-sm font-medium">{changed ? 'Pourquoi corrigez-vous ce résultat ? ' : 'Note (facultative) '}{changed && <span className="text-destructive" aria-hidden="true">*</span>}</label>
        <Textarea id={`note-${cell.result_id}`} value={note} onChange={(event) => { setNote(event.target.value); setError('') }} rows={2} placeholder={changed ? 'Ex. : le CV cite bien cette compétence dans la rubrique Projets.' : 'Ajoutez un commentaire si besoin.'} aria-required={changed}/>
      </div>
    </section>

    {error && <p role="alert" className="rounded-lg border border-destructive/30 bg-destructive/5 p-3 text-sm text-destructive">{error}</p>}

    <div className="flex flex-wrap items-center gap-3">
      <Button onClick={submit} disabled={mutation.isPending}>{mutation.isPending && <LoaderCircle data-icon="inline-start" className="animate-spin"/>}{submitLabel}</Button>
      <span className="text-xs text-muted-foreground">Aide à l’analyse : la décision finale revient à une personne.</span>
    </div>

    {history.length > 0 && <details className="rounded-lg border border-border bg-card px-4 py-3 text-sm"><summary className="cursor-pointer font-medium">Historique des corrections ({history.length})</summary><ol className="mt-3 space-y-2">{history.map((item) => <li key={item.id} className="text-xs"><span className="font-medium">{ACTION_LABEL[item.action] ?? item.action}</span>{item.note ? ` — ${item.note}` : ''}{item.evidence_text && <span className="mt-0.5 block text-muted-foreground">Preuve : « {item.evidence_text} »</span>}</li>)}</ol></details>}
  </div>
}