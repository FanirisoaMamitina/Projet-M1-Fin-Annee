'use client'

import { useRef, useState } from 'react'
import { motion, useReducedMotion } from 'motion/react'
import Link from 'next/link'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { ArrowLeft, Pencil, Plus, Save, Trash2, X } from 'lucide-react'
import { toast } from 'sonner'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { Textarea } from '@/components/ui/textarea'
import { CVAiCareerPanel, CVAiSkillsPanel } from '@/features/cvs/components/cv-ai-panels'
import { CandidateAvatar } from '@/components/shared/candidate-avatar'
import { EmptyState, ErrorState, LoadingState, PageHeading } from '@/components/shared/page-states'
import { useCV, useCVExtractionCorrections, useCVs } from '@/features/cvs/hooks/use-cvs'
import { cvsService } from '@/features/cvs/services/cvs'
import { formatApiError } from '@/lib/api/errors'
import { formatDate } from '@/types/utils'
import type { CVExtractionField, CVExtractionCorrectionPayload } from '@/types/api'

type EditableItem = { id: number; value: string; evidence?: string | null; status?: string; fields?: Record<string, string> }
type CorrectionDraft = {
  field: CVExtractionField
  action: 'ADD' | 'UPDATE' | 'REMOVE'
  itemId?: number
  value: string
  evidence: string
  note: string
  fields?: Record<string, string>
}

const FIELD_LABEL: Record<CVExtractionField, string> = {
  skills: 'Compétences',
  education: 'Formations',
  experience: 'Expériences',
}

export function CVDetailPage({ id }: { id: number }) {
  const queryClient = useQueryClient()
  const reduceMotion = useReducedMotion()
  const [activeTab, setActiveTab] = useState('skills')
  const [editing, setEditing] = useState(false)
  const [name, setName] = useState('')
  const [correction, setCorrection] = useState<CorrectionDraft | null>(null)
  const textRef = useRef<HTMLDivElement>(null)
  const cv = useCV(id)
  const cvs = useCVs()
  const history = useCVExtractionCorrections(id)

  const rename = useMutation({
    mutationFn: (candidateName: string) => cvsService.rename(id, candidateName.trim()),
    onSuccess: async (updated) => {
      await Promise.all([queryClient.invalidateQueries({ queryKey: ['cvs'] }), queryClient.invalidateQueries({ queryKey: ['cvs', id] })])
      setName(updated.candidate_name)
      setEditing(false)
      toast.success('Nom du candidat mis à jour.')
    },
    onError: (error) => toast.error(formatApiError(error)),
  })
  const correctExtraction = useMutation({
    mutationFn: (payload: CVExtractionCorrectionPayload) => cvsService.correctExtraction(id, payload),
    onSuccess: async (updated) => {
      queryClient.setQueryData(['cvs', id], updated)
      setCorrection(null)
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ['cvs', id] }),
        queryClient.invalidateQueries({ queryKey: ['cvs', id, 'extraction-corrections'] }),
        queryClient.invalidateQueries({ queryKey: ['cvs'] }),
      ])
      toast.success('Correction de l’extraction enregistrée.')
    },
    onError: (error) => toast.error(formatApiError(error)),
  })
  const reviewSkill = useMutation({
    mutationFn: ({ skillId, action }: { skillId: number; action: 'confirm' | 'reject' }) => cvsService.reviewSkill(id, skillId, action),
    onSuccess: async (updated) => {
      queryClient.setQueryData(['cvs', id], (current: typeof cv.data) => current ? ({ ...current, skills: current.skills.map((skill) => skill.id === updated.id ? { ...skill, status: updated.status } : skill) }) : current)
      await queryClient.invalidateQueries({ queryKey: ['cvs', id] })
      toast.success(updated.status === 'confirmed' ? 'Compétence confirmée.' : 'Compétence rejetée.')
    },
    onError: (error) => toast.error(formatApiError(error)),
  })

  if (!Number.isInteger(id) || id <= 0) return <EmptyState icon={Pencil} title="CV introuvable" description="L’identifiant fourni n’est pas valide."/>
  if (cv.isPending) return <><PageHeading title="CV"/><LoadingState rows={4}/></>
  if (cv.isError) return <><Button variant="ghost" size="sm" render={<Link href="/cvs"/>} className="w-fit px-0"><ArrowLeft data-icon="inline-start"/>Retour aux CV</Button><ErrorState message={formatApiError(cv.error)} onRetry={() => void cv.refetch()}/></>

  const data = cv.data
  const tabIndicator = (tab: string) => activeTab === tab && <motion.span layoutId="cv-detail-tab-indicator" aria-hidden="true" transition={reduceMotion ? { duration: 0 } : { type: 'spring', stiffness: 400, damping: 35 }} className="absolute inset-x-2 -bottom-1 h-0.5 rounded-full bg-primary"/>
  const itemsFor = (field: CVExtractionField): EditableItem[] => {
    if (field === 'skills') return data.skills.map((item) => ({ id: item.id, value: item.name, evidence: item.evidence }))
    if (field === 'education') return data.education.map((item) => ({ id: item.id, value: [item.degree, item.institution, item.year].filter(Boolean).join(' · '), evidence: item.evidence, fields: { degree: item.degree ?? '', institution: item.institution ?? '', year: item.year ?? '' } }))
    return data.experience.map((item) => ({ id: item.id, value: [item.position, item.organization, item.period].filter(Boolean).join(' · '), evidence: item.evidence, fields: { position: item.position ?? '', organization: item.organization ?? '', period: item.period ?? '', description: item.description ?? '' } }))
  }
  const startCorrection = (field: CVExtractionField, action: CorrectionDraft['action'], item?: EditableItem) => {
    setCorrection({ field, action, itemId: item?.id, value: item?.value ?? '', evidence: '', note: '', fields: item?.fields ? { ...item.fields } : field === 'education' ? { degree: '', institution: '', year: '' } : field === 'experience' ? { position: '', organization: '', period: '', description: '' } : undefined })
  }
  const captureEvidence = () => {
    if (correction?.field !== 'skills' || correction.action === 'REMOVE' || !textRef.current) return
    const selection = window.getSelection()
    if (!selection?.rangeCount || !textRef.current.contains(selection.anchorNode) || !textRef.current.contains(selection.focusNode)) return
    const selected = selection.toString().trim()
    if (selected && data.extracted_text.includes(selected)) setCorrection((draft) => draft ? { ...draft, evidence: selected } : draft)
  }
  const submitCorrection = () => {
    if (!correction) return
    if (!correction.note.trim()) { toast.error('Une note est obligatoire pour chaque correction.'); return }
    if (correction.action !== 'REMOVE' && !correction.value.trim()) { toast.error('Le contenu ne peut pas être vide.'); return }
    if (correction.field === 'skills' && correction.action !== 'REMOVE' && (!correction.evidence || !data.extracted_text.includes(correction.evidence))) {
      toast.error('Sélectionnez une preuve littérale dans le texte du CV.')
      return
    }
    const payload: CVExtractionCorrectionPayload = {
      field: correction.field,
      action: correction.action,
      ...(correction.itemId ? { item_id: correction.itemId } : {}),
      value: correction.value.trim(),
      ...(correction.field === 'skills' && correction.action !== 'REMOVE' ? { evidence: correction.evidence } : {}),
      ...(correction.fields ? { fields: correction.fields } : {}),
      note: correction.note.trim(),
    }
    correctExtraction.mutate(payload)
  }
  const renderSection = (field: CVExtractionField, emptyText: string) => {
    const items = itemsFor(field)
    const requiresEvidence = field === 'skills'
    return <section key={field} className="rounded-xl border border-border bg-card p-4 sm:p-5">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3"><div><h3 className="font-semibold">{FIELD_LABEL[field]}</h3><p className="mt-1 text-xs text-muted-foreground">{items.length} élément{items.length === 1 ? '' : 's'} extrait{items.length === 1 ? '' : 's'}</p></div><Button size="sm" variant="outline" onClick={() => startCorrection(field, 'ADD')} disabled={correctExtraction.isPending}><Plus data-icon="inline-start"/>Ajouter</Button></div>
      {items.length ? <ul className="space-y-2">{items.map((item) => <li key={item.id} className="rounded-lg bg-muted/40 p-3">
        <div className="flex items-start gap-3"><div className="min-w-0 flex-1">{item.fields ? <dl className="grid gap-x-4 gap-y-1 text-sm sm:grid-cols-2">{Object.entries(item.fields).filter(([, value]) => value).map(([key, value]) => <div key={key}><dt className="inline font-medium">{{ degree: 'Diplôme', institution: 'Établissement', year: 'Année', position: 'Poste', organization: 'Organisme', period: 'Période', description: 'Description' }[key] ?? key} : </dt><dd className="inline whitespace-pre-wrap">{value}</dd></div>)}</dl> : <p className="whitespace-pre-wrap text-sm">{item.value}</p>}{item.status === 'to_verify' && <Badge variant="warning" className="mt-2">À vérifier</Badge>}{item.status === 'rejected' && <Badge variant="outline" className="mt-2">Rejetée</Badge>}{item.evidence && <p className="mt-1 text-xs text-muted-foreground">Preuve : « {item.evidence} »</p>}</div><div className="flex shrink-0 gap-1">{field === 'skills' && item.status === 'to_verify' && <><Button size="sm" variant="outline" onClick={() => reviewSkill.mutate({ skillId: item.id, action: 'confirm' })} disabled={reviewSkill.isPending}>Confirmer</Button><Button size="sm" variant="ghost" onClick={() => reviewSkill.mutate({ skillId: item.id, action: 'reject' })} disabled={reviewSkill.isPending}>Rejeter</Button></>}{!(field === 'skills' && item.status === 'rejected') && <><Button size="icon" variant="ghost" aria-label={`Modifier ${FIELD_LABEL[field].toLowerCase()}`} onClick={() => startCorrection(field, 'UPDATE', item)} disabled={correctExtraction.isPending}><Pencil/></Button><Button size="icon" variant="ghost" aria-label={`Supprimer ${FIELD_LABEL[field].toLowerCase()}`} onClick={() => startCorrection(field, 'REMOVE', item)} disabled={correctExtraction.isPending}><Trash2 className="text-destructive"/></Button></>}</div></div>
        {correction?.field === field && correction.itemId === item.id && <div className="mt-4 border-t border-border pt-4">{renderCorrectionForm(field, requiresEvidence)}</div>}
      </li>)}</ul> : <p className="rounded-lg bg-muted/30 p-3 text-sm text-muted-foreground">{emptyText}</p>}
      {correction?.field === field && correction.action === 'ADD' && <div className="mt-4 border-t border-border pt-4">{renderCorrectionForm(field, requiresEvidence)}</div>}
    </section>
  }
  const renderCorrectionForm = (field: CVExtractionField, requiresEvidence: boolean) => correction && <div className="space-y-3" aria-label={`${correction.action === 'ADD' ? 'Ajouter' : correction.action === 'UPDATE' ? 'Modifier' : 'Supprimer'} ${FIELD_LABEL[field].toLowerCase()}`}>
    {correction.action !== 'REMOVE' && (correction.fields ? <div className="grid gap-3 sm:grid-cols-2">{Object.entries(correction.fields).map(([key, value]) => <label key={key} className="block space-y-1.5 text-sm font-medium"><span>{{ degree: 'Diplôme', institution: 'Établissement', year: 'Année', position: 'Poste', organization: 'Organisme', period: 'Période', description: 'Description' }[key] ?? key}</span>{key === 'description' ? <Textarea value={value} onChange={(event) => setCorrection({ ...correction, fields: { ...correction.fields, [key]: event.target.value } })} maxLength={2000} rows={3}/> : <Input value={value} onChange={(event) => setCorrection({ ...correction, fields: { ...correction.fields, [key]: event.target.value } })}/>}</label>)}</div> : <label className="block space-y-1.5 text-sm font-medium"><span>Compétence</span><Textarea value={correction.value} onChange={(event) => setCorrection({ ...correction, value: event.target.value })} maxLength={2000} rows={2} placeholder="Nom de la compétence" aria-label={`Valeur ${FIELD_LABEL[field].toLowerCase()}`}/></label>)}
    {requiresEvidence && correction.action !== 'REMOVE' && <div className="space-y-1.5"><p className="text-sm font-medium">Preuve littérale obligatoire</p><p className="text-xs text-muted-foreground">Sélectionnez le passage correspondant dans le texte intégral ci-dessous.</p><Textarea readOnly value={correction.evidence} rows={2} placeholder="Aucune preuve sélectionnée" aria-label="Preuve littérale sélectionnée"/><p className="text-xs text-muted-foreground">La preuve doit apparaître exactement dans le texte du CV.</p></div>}
    <label className="block space-y-1.5 text-sm font-medium"><span>Note obligatoire</span><Textarea value={correction.note} onChange={(event) => setCorrection({ ...correction, note: event.target.value })} maxLength={2000} rows={2} placeholder="Expliquez brièvement cette correction…" aria-label="Note obligatoire" required/></label>
    <div className="flex flex-wrap gap-2"><Button size="sm" onClick={submitCorrection} disabled={correctExtraction.isPending || !correction.note.trim() || (correction.action !== 'REMOVE' && !correction.value.trim()) || (requiresEvidence && correction.action !== 'REMOVE' && !correction.evidence)}>{correction.action === 'REMOVE' ? <Trash2 data-icon="inline-start"/> : <Save data-icon="inline-start"/>}{correctExtraction.isPending ? 'Enregistrement…' : correction.action === 'ADD' ? 'Ajouter' : correction.action === 'UPDATE' ? 'Enregistrer' : 'Confirmer la suppression'}</Button><Button size="sm" variant="ghost" onClick={() => setCorrection(null)} disabled={correctExtraction.isPending}><X data-icon="inline-start"/>Annuler</Button></div>
  </div>

  return (
    <div className="flex flex-col gap-5">
      <Button variant="ghost" size="sm" render={<Link href="/cvs"/>} className="w-fit px-0 text-muted-foreground"><ArrowLeft data-icon="inline-start"/>Retour aux CV</Button>
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex min-w-0 items-center gap-3"><CandidateAvatar name={data.candidate_name} className="size-12"/><div className="min-w-0"><div className="flex flex-wrap items-center gap-2">{editing ? <Input value={name || data.candidate_name} onChange={(event) => setName(event.target.value)} aria-label="Nom du propriétaire du CV" className="max-w-sm"/> : <h2 className="truncate text-[26px] font-semibold tracking-tight">{data.candidate_name}</h2>}{editing ? <Button size="sm" onClick={() => rename.mutate(name || data.candidate_name)} disabled={rename.isPending || !(name || data.candidate_name).trim()}><Save data-icon="inline-start"/>Enregistrer</Button> : <Button variant="outline" size="sm" onClick={() => { setName(data.candidate_name); setEditing(true) }}><Pencil data-icon="inline-start"/>Modifier le nom</Button>}</div><p className="mt-1 truncate text-sm text-muted-foreground">{data.filename} · Importé le {formatDate(data.uploaded_at)}</p></div></div>
        {cvs.data?.find((item) => item.id === data.id)?.name_status === 'needs_confirmation' && <Badge variant="warning">Nom à confirmer</Badge>}
      </div>
      <details className="rounded-xl border border-border bg-card">
        <summary className="cursor-pointer px-4 py-3 text-sm font-medium">Texte intégral du CV — sélectionnez un passage comme preuve de compétence</summary>
        <div ref={textRef} onMouseUp={captureEvidence} className="max-h-80 overflow-auto whitespace-pre-wrap border-t border-border bg-muted/20 p-4 text-sm leading-6">{data.extracted_text || 'Texte indisponible.'}</div>
      </details>
      {data.target_title && <section className="rounded-xl border border-border bg-card p-4"><h3 className="text-sm font-semibold">Titre visé</h3><p className="mt-1 text-sm">{data.target_title}</p></section>}
      <Tabs value={activeTab} onValueChange={(value) => setActiveTab(String(value))} className="gap-4">
        <TabsList variant="line" className="w-full justify-start overflow-x-auto"><TabsTrigger value="skills" className="relative after:hidden">Compétences{tabIndicator('skills')}</TabsTrigger><TabsTrigger value="education" className="relative after:hidden">Formations{tabIndicator('education')}</TabsTrigger><TabsTrigger value="experience" className="relative after:hidden">Expériences{tabIndicator('experience')}</TabsTrigger></TabsList>
        <TabsContent value="skills" className="space-y-4">{renderSection('skills', 'Aucune compétence extraite pour ce CV.') }<CVAiSkillsPanel id={id} active={activeTab === 'skills'}/></TabsContent>
        <TabsContent value="education" className="space-y-4">{renderSection('education', 'Aucune formation extraite pour ce CV.')}</TabsContent>
        <TabsContent value="experience" className="space-y-4">{renderSection('experience', 'Aucune expérience extraite pour ce CV.')}<CVAiCareerPanel id={id} active={activeTab === 'experience'}/></TabsContent>
      </Tabs>
      <section className="rounded-xl border border-border bg-card p-4 sm:p-5"><h3 className="font-semibold">Historique des corrections</h3><p className="mt-1 text-sm text-muted-foreground">Journal des modifications de l’extraction de ce CV.</p>
        {history.isPending ? <p role="status" className="mt-4 text-sm text-muted-foreground">Chargement de l’historique…</p> : history.isError ? <div className="mt-4"><ErrorState message={formatApiError(history.error)} onRetry={() => void history.refetch()}/></div> : history.data?.length ? <ol className="mt-4 space-y-3">{history.data.map((entry) => <li key={entry.id} className="rounded-lg border border-border p-3"><div className="flex flex-wrap items-baseline justify-between gap-2"><p className="text-sm font-medium">{FIELD_LABEL[entry.field]} · {entry.action === 'ADD' ? 'Ajout' : entry.action === 'UPDATE' ? 'Modification' : 'Suppression'}</p><time className="text-xs text-muted-foreground" dateTime={entry.corrected_at}>{new Date(entry.corrected_at).toLocaleString('fr-FR')}</time></div><p className="mt-1 whitespace-pre-wrap text-sm">{entry.value}</p>{entry.evidence && <p className="mt-1 text-xs text-muted-foreground">Preuve : « {entry.evidence} »</p>}<p className="mt-2 text-sm"><span className="font-medium">Note :</span> {entry.note}</p></li>)}</ol> : <p className="mt-4 text-sm text-muted-foreground">Aucune correction enregistrée.</p>}
      </section>
    </div>
  )
}
