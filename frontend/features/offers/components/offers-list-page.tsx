'use client'

import { useMemo, useState } from 'react'
import Link from 'next/link'
import { motion, useReducedMotion } from 'motion/react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { BriefcaseBusiness, MapPin, Plus, Search, Trash2 } from 'lucide-react'
import { toast } from 'sonner'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription, AlertDialogFooter, AlertDialogHeader, AlertDialogTitle } from '@/components/ui/alert-dialog'
import { EmptyState, ErrorState, PageHeading, TableLoadingState } from '@/components/shared/page-states'
import { useOffers } from '@/features/offers/hooks/use-offers'
import { offersService } from '@/features/offers/services/offers'
import { formatApiError } from '@/lib/api/errors'
import type { Offer } from '@/types/api'

export function OffersListPage() {
  const queryClient = useQueryClient()
  const offers = useOffers()
  const reduceMotion = useReducedMotion()
  const [search, setSearch] = useState('')
  const [deleting, setDeleting] = useState<Offer | null>(null)
  const deleteMutation = useMutation({
    mutationFn: (id: number) => offersService.remove(id),
    onSuccess: async () => { await Promise.all([queryClient.invalidateQueries({ queryKey: ['offers'] }), queryClient.invalidateQueries({ queryKey: ['analyses'] }), queryClient.invalidateQueries({ queryKey: ['results'] }), queryClient.invalidateQueries({ queryKey: ['evaluation'] }), queryClient.invalidateQueries({ queryKey: ['dashboard'] })]); toast.success('Offre supprimée, ainsi que son historique d’analyses.'); setDeleting(null) },
    onError: (error) => toast.error(formatApiError(error)),
  })
  const filtered = useMemo(() => (offers.data ?? []).filter((offer) => `${offer.title} ${offer.location ?? ''} ${offer.description}`.toLocaleLowerCase('fr').includes(search.toLocaleLowerCase('fr'))), [offers.data, search])

  if (offers.isPending) return <><PageHeading title="Offres" description="Gérez les exigences qui seront comparées aux CV."/><TableLoadingState columns={4}/></>
  if (offers.isError) return <><PageHeading title="Offres" description="Gérez les exigences qui seront comparées aux CV."/><ErrorState message={formatApiError(offers.error)} onRetry={() => void offers.refetch()}/></>

  return (
    <div className="flex flex-col gap-5">
      <PageHeading title="Offres" description="Gérez les exigences qui seront comparées aux CV." actions={<Button render={<Link href="/offers/new"/>}><Plus data-icon="inline-start"/>Nouvelle offre</Button>}/>
      <Card><CardContent className="p-0">
        <div className="flex flex-col gap-3 border-b border-border p-4 sm:flex-row sm:items-center"><label className="relative min-w-0 flex-1"><Search className="absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground"/><Input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Rechercher une offre…" className="pl-9" aria-label="Rechercher une offre"/></label><span className="text-sm text-muted-foreground">{filtered.length} offres</span></div>
        {filtered.length ? <div className="overflow-x-auto"><Table><TableHeader><TableRow><TableHead>Offre</TableHead><TableHead>Lieu</TableHead><TableHead>Exigences</TableHead><TableHead className="w-24 text-right">Actions</TableHead></TableRow></TableHeader><TableBody>{filtered.map((offer, index) => <motion.tr key={offer.id} initial={reduceMotion ? false : { opacity: 0, y: 5 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.16, delay: reduceMotion ? 0 : Math.min(index * 0.025, 0.18) }}>
          <TableCell><Link href={`/offers/${offer.id}`} className="flex items-start gap-3 hover:text-primary"><span className="mt-0.5 grid size-9 shrink-0 place-items-center rounded-lg bg-accent text-primary"><BriefcaseBusiness className="size-4"/></span><span className="min-w-0"><span className="block truncate font-medium">{offer.title}</span><span className="mt-1 line-clamp-2 max-w-2xl text-xs text-muted-foreground">{offer.description}</span></span></Link></TableCell>
          <TableCell>{offer.location ? <span className="flex items-center gap-1.5 text-muted-foreground"><MapPin className="size-3.5"/>{offer.location}</span> : <span className="text-muted-foreground">—</span>}</TableCell>
          <TableCell><div className="flex flex-wrap gap-1.5"><Badge variant="info">{offer.requirements.length} exigences</Badge><span className="text-xs text-muted-foreground">{offer.requirements.filter((item) => item.required).length} obligatoires</span></div></TableCell>
          <TableCell className="text-right"><Button variant="ghost" size="icon" aria-label={`Supprimer l’offre ${offer.title}`} onClick={() => setDeleting(offer)}><Trash2 className="text-muted-foreground"/></Button></TableCell>
        </motion.tr>)}</TableBody></Table></div> : <div className="p-4"><EmptyState icon={BriefcaseBusiness} title={search ? 'Aucune offre trouvée' : 'Aucune offre'} description={search ? 'Essayez une autre recherche.' : 'Les offres créées via l’API apparaîtront ici.'} action={!search ? <Button render={<Link href="/offers/new"/>}><Plus data-icon="inline-start"/>Créer une offre</Button> : undefined}/></div>}
      </CardContent></Card>
      <AlertDialog open={Boolean(deleting)} onOpenChange={(open) => !open && setDeleting(null)}><AlertDialogContent><AlertDialogHeader><AlertDialogTitle>Supprimer cette offre ?</AlertDialogTitle><AlertDialogDescription>{deleting?.title} sera supprimée, ainsi que toutes les analyses (lots, résultats et relectures) qui s’y rapportent. Les CV ne sont pas supprimés. Cette action est irréversible.</AlertDialogDescription></AlertDialogHeader><AlertDialogFooter><AlertDialogCancel disabled={deleteMutation.isPending}>Annuler</AlertDialogCancel><AlertDialogAction disabled={deleteMutation.isPending} onClick={() => deleting && deleteMutation.mutate(deleting.id)}>Supprimer</AlertDialogAction></AlertDialogFooter></AlertDialogContent></AlertDialog>
    </div>
  )
}