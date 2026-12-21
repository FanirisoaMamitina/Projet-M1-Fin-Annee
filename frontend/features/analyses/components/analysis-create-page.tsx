'use client'

import { useMemo, useState } from 'react'
import Link from 'next/link'
import { useRouter } from 'next/navigation'
import { useMutation } from '@tanstack/react-query'
import { ArrowLeft, ArrowRight, Check, FileText, Search, ShieldAlert, Sparkles } from 'lucide-react'
import { toast } from 'sonner'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Checkbox } from '@/components/ui/checkbox'
import { Input } from '@/components/ui/input'
import { Select, SelectContent, SelectGroup, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { CandidateAvatar } from '@/components/shared/candidate-avatar'
import { ErrorState, LoadingState, PageHeading } from '@/components/shared/page-states'
import { useCVs } from '@/features/cvs/hooks/use-cvs'
import { useOffers } from '@/features/offers/hooks/use-offers'
import { analysesService } from '@/features/analyses/services/analyses'
import { formatApiError } from '@/lib/api/errors'
import { useUIStore } from '@/stores/ui-store'

export function AnalysisCreatePage() {
  const router = useRouter()
  const sidebarCollapsed = useUIStore((state) => state.sidebarCollapsed)
  const cvs = useCVs()
  const offers = useOffers()
  const [step, setStep] = useState<1 | 2>(1)
  const [search, setSearch] = useState('')
  const [selectedCvs, setSelectedCvs] = useState<number[]>([])
  const [selectedOffer, setSelectedOffer] = useState('')
  const launch = useMutation({ mutationFn: () => analysesService.createBatch(Number(selectedOffer), selectedCvs), onSuccess: (batch) => { toast.success('Lot d’analyse créé.'); router.push(`/analyses/${batch.batch_id}`) }, onError: (error) => toast.error(formatApiError(error)) })
  const eligible = (cvs.data ?? []).filter((cv) => cv.name_status === 'extracted')
  const filtered = useMemo(() => eligible.filter((cv) => `${cv.candidate_name} ${cv.filename}`.toLocaleLowerCase('fr').includes(search.toLocaleLowerCase('fr'))), [eligible, search])
  const selectedOfferData = offers.data?.find((offer) => String(offer.id) === selectedOffer)
  const loading = cvs.isPending || offers.isPending
  const error = cvs.error ?? offers.error
  const toggle = (id: number) => setSelectedCvs((current) => current.includes(id) ? current.filter((value) => value !== id) : [...current, id])

  if (loading) return <><PageHeading title="Nouvelle analyse" description="Choisissez les CV puis l’offre à comparer."/><LoadingState rows={3}/></>
  if (error) return <><PageHeading title="Nouvelle analyse" description="Choisissez les CV puis l’offre à comparer."/><ErrorState message={formatApiError(error)} onRetry={() => { void cvs.refetch(); void offers.refetch() }}/></>

  return <div className="flex flex-col gap-5 pb-28"><Button variant="ghost" size="sm" render={<Link href="/analyses"/>} className="w-fit px-0 text-muted-foreground"><ArrowLeft data-icon="inline-start"/>Retour aux analyses</Button><PageHeading title="Nouvelle analyse" description="Sélectionnez des CV enregistrés"/>
    <Card><CardHeader className="flex-row items-center gap-3"><span className="grid size-10 place-items-center rounded-xl bg-accent text-primary"><Sparkles className="size-5"/></span><div><CardTitle>Construire un lot</CardTitle><CardDescription>Étape {step} sur 2</CardDescription></div></CardHeader><CardContent>
      <div className="mb-6 flex items-center gap-2" aria-label="Étapes de création"><span className={`h-1.5 flex-1 rounded-full ${step >= 1 ? 'bg-primary' : 'bg-muted'}`}/><span className={`h-1.5 flex-1 rounded-full ${step >= 2 ? 'bg-primary' : 'bg-muted'}`}/></div>
      {step === 1 ? <section aria-labelledby="select-cvs-heading"><div className="mb-4 flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between"><div><h3 id="select-cvs-heading" className="font-semibold">Choisir les CV</h3><p className="mt-1 text-sm text-muted-foreground">{selectedCvs.length} sélectionné{selectedCvs.length === 1 ? '' : 's'} sur {eligible.length} CV éligibles.</p></div><Button type="button" variant="outline" size="sm" onClick={() => setSelectedCvs(selectedCvs.length === eligible.length ? [] : eligible.map((cv) => cv.id))} disabled={!eligible.length}>{selectedCvs.length === eligible.length ? 'Tout désélectionner' : 'Tout sélectionner'}</Button></div>
        <label className="relative mb-4 block"><Search className="absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground"/><Input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Rechercher un nom ou un fichier…" className="pl-9" aria-label="Rechercher un CV"/></label>
        {filtered.length ? <div className="grid gap-2 sm:grid-cols-2">{filtered.map((cv) => <label key={cv.id} className={`flex cursor-pointer items-center gap-3 rounded-xl border p-3 transition-colors motion-reduce:transition-none ${selectedCvs.includes(cv.id) ? 'border-primary bg-accent/60' : 'border-border hover:bg-muted/40'}`}><Checkbox checked={selectedCvs.includes(cv.id)} onCheckedChange={() => toggle(cv.id)} aria-label={`Sélectionner ${cv.candidate_name}`}/><CandidateAvatar name={cv.candidate_name} className="size-9"/><span className="min-w-0 flex-1"><span className="block truncate font-medium">{cv.candidate_name}</span><span className="block truncate text-xs text-muted-foreground">{cv.filename}</span></span><Badge variant="neutral">{cv.skills_count}</Badge></label>)}</div> : <p className="rounded-lg bg-muted/50 p-4 text-sm text-muted-foreground">Aucun CV éligible retourné. Les CV « Nom à confirmer » sont désactivés jusqu’à leur correction.</p>}
        {(cvs.data ?? []).filter((cv) => cv.name_status === 'needs_confirmation').length > 0 && <div className="mt-4 flex items-start gap-2 rounded-lg border border-warning/20 bg-warning/10 p-3 text-sm text-warning"><ShieldAlert className="mt-0.5 size-4 shrink-0"/><span>{(cvs.data ?? []).filter((cv) => cv.name_status === 'needs_confirmation').length} CV avec nom à confirmer ne peuvent pas être sélectionnés. Corrigez leur nom depuis la fiche du CV.</span></div>}
      </section> : <section aria-labelledby="select-offer-heading"><h3 id="select-offer-heading" className="font-semibold">Choisir une offre</h3><p className="mb-4 mt-1 text-sm text-muted-foreground">L’offre sélectionnée sera comparée à {selectedCvs.length} CV.</p>{offers.data?.length ? <Select value={selectedOffer} onValueChange={(value) => setSelectedOffer(value ?? '')}><SelectTrigger className="w-full"><SelectValue placeholder="Sélectionner une offre"/></SelectTrigger><SelectContent><SelectGroup>{offers.data.map((offer) => <SelectItem key={offer.id} value={String(offer.id)}>{offer.title}</SelectItem>)}</SelectGroup></SelectContent></Select> : <p className="rounded-lg bg-muted/50 p-4 text-sm text-muted-foreground">Aucune offre retournée par l’API. Créez une offre avant de lancer une analyse.</p>}{selectedOfferData && <div className="mt-4 rounded-xl border border-border bg-muted/30 p-4"><p className="font-medium">{selectedOfferData.title}</p><p className="mt-1 line-clamp-3 text-sm text-muted-foreground">{selectedOfferData.description}</p><p className="mt-3 text-xs text-muted-foreground">{selectedOfferData.requirements.length} exigences · identifiant {selectedOfferData.id}</p></div>}</section>}
      <div className="mt-6 flex justify-between border-t border-border pt-4">{step === 2 ? <Button type="button" variant="outline" onClick={() => setStep(1)}>Précédent</Button> : <span/>}{step === 1 ? <Button type="button" disabled={!selectedCvs.length} onClick={() => setStep(2)}>Continuer<ArrowRight data-icon="inline-end"/></Button> : <Button type="button" disabled={!selectedOffer || !selectedCvs.length || launch.isPending} onClick={() => launch.mutate()}>{launch.isPending ? 'Création…' : 'Lancer l’analyse'}<Sparkles data-icon="inline-end"/></Button>}</div>
    </CardContent></Card>
    <div className={`fixed inset-x-0 bottom-0 z-20 border-t border-border bg-background/95 px-4 py-3 backdrop-blur-xl ${sidebarCollapsed ? 'md:left-[76px]' : 'md:left-64'}`}><div className="mx-auto flex max-w-[1600px] items-center justify-between gap-3 sm:px-2"><p className="truncate text-sm"><span className="font-medium">{selectedCvs.length} CV</span><span className="text-muted-foreground"> · {selectedOfferData?.title ?? 'Aucune offre sélectionnée'}</span></p><Button disabled={!selectedCvs.length || !selectedOffer || launch.isPending} onClick={() => launch.mutate()}>{launch.isPending ? 'Création…' : 'Lancer l’analyse'}<ArrowRight data-icon="inline-end"/></Button></div></div>
  </div>
}
