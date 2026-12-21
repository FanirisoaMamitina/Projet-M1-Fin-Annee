'use client'

import { useFieldArray, useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import Link from 'next/link'
import { useRouter } from 'next/navigation'
import { ArrowLeft, Plus, Trash2 } from 'lucide-react'
import { toast } from 'sonner'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Checkbox } from '@/components/ui/checkbox'
import { Textarea } from '@/components/ui/textarea'
import { Form, FormControl, FormField, FormItem, FormLabel, FormMessage } from '@/components/ui/form'
import { EmptyState, ErrorState, LoadingState, PageHeading } from '@/components/shared/page-states'
import { useOffer } from '@/features/offers/hooks/use-offers'
import { offersService } from '@/features/offers/services/offers'
import { offerSchema, type OfferFormValues } from '@/features/offers/schemas/offer-schema'
import { formatApiError } from '@/lib/api/errors'
import { useEffect } from 'react'

function OfferForm({ id, initial }: { id?: number; initial?: OfferFormValues }) {
  const router = useRouter()
  const queryClient = useQueryClient()
  const form = useForm<OfferFormValues>({
    resolver: zodResolver(offerSchema),
    defaultValues: initial ?? { title: '', description: '', location: '', requirements: [{ skill: '', required: true, expected_level: '' }] },
  })
  const requirements = useFieldArray({ control: form.control, name: 'requirements' })
  const mutation = useMutation({
    mutationFn: async (values: OfferFormValues) => {
      const payload = { title: values.title, description: values.description, location: values.location?.trim() || null }
      const requirementsPayload = values.requirements.map((item) => ({ ...item, skill: item.skill.trim(), expected_level: item.expected_level?.trim() || null }))
      if (id === undefined) return offersService.create({ ...payload, requirements: requirementsPayload })
      await offersService.update(id, payload)
      return offersService.setRequirements(id, requirementsPayload)
    },
    onSuccess: async () => { await queryClient.invalidateQueries({ queryKey: ['offers'] }); if (id !== undefined) await queryClient.invalidateQueries({ queryKey: ['offers', id] }); toast.success(id === undefined ? 'Offre créée.' : 'Offre mise à jour.'); router.push(id === undefined ? '/offers' : `/offers/${id}`) },
    onError: (error) => toast.error(formatApiError(error)),
  })

  return <Form {...form}><form onSubmit={form.handleSubmit((values) => mutation.mutate(values))} className="flex flex-col gap-5">
    <Card><CardHeader><CardTitle>Informations de l’offre</CardTitle></CardHeader><CardContent className="grid gap-5 md:grid-cols-2">
      <FormField control={form.control} name="title" render={({ field, fieldState }) => <FormItem className="md:col-span-2"><FormLabel>Titre</FormLabel><FormControl><Input {...field} aria-invalid={fieldState.invalid} placeholder="Titre de l’offre"/></FormControl><FormMessage>{fieldState.error?.message}</FormMessage></FormItem>}/>
      <FormField control={form.control} name="location" render={({ field }) => <FormItem className="md:col-span-2"><FormLabel>Lieu</FormLabel><FormControl><Input {...field} value={field.value ?? ''} placeholder="Lieu (facultatif)"/></FormControl><FormMessage/></FormItem>}/>
      <FormField control={form.control} name="description" render={({ field, fieldState }) => <FormItem className="md:col-span-2"><FormLabel>Description</FormLabel><FormControl><Textarea {...field} aria-invalid={fieldState.invalid} rows={6} placeholder="Décrivez le contexte et le poste."/></FormControl><FormMessage>{fieldState.error?.message}</FormMessage></FormItem>}/>
    </CardContent></Card>
    <Card><CardHeader className="flex-row items-start justify-between"><div><CardTitle>Exigences</CardTitle><CardDescription>Définissez le niveau et le caractère obligatoire pour chaque compétence.</CardDescription></div><Badge variant="info">{requirements.fields.length}</Badge></CardHeader><CardContent className="flex flex-col gap-4">
      {requirements.fields.map((field, index) => <div key={field.id} className="grid gap-4 rounded-xl border border-border p-4 md:grid-cols-[minmax(0,1fr)_10rem_12rem_auto] md:items-end">
        <FormField control={form.control} name={`requirements.${index}.skill`} render={({ field: input, fieldState }) => <FormItem><FormLabel>Compétence</FormLabel><FormControl><Input {...input} aria-invalid={fieldState.invalid} placeholder="Ex. React"/></FormControl><FormMessage>{fieldState.error?.message}</FormMessage></FormItem>}/>
        <FormField control={form.control} name={`requirements.${index}.expected_level`} render={({ field: input }) => <FormItem><FormLabel>Niveau attendu</FormLabel><FormControl><Input {...input} value={input.value ?? ''} placeholder="Facultatif"/></FormControl></FormItem>}/>
        <FormField control={form.control} name={`requirements.${index}.required`} render={({ field: input }) => <FormItem className="flex h-9 items-center gap-2"><FormControl><Checkbox checked={input.value} onCheckedChange={input.onChange} onBlur={input.onBlur} inputRef={input.ref}/></FormControl><FormLabel className="font-normal">Obligatoire</FormLabel></FormItem>}/>
        <Button type="button" variant="ghost" size="icon" aria-label={`Retirer l’exigence ${index + 1}`} disabled={requirements.fields.length <= 1} onClick={() => requirements.remove(index)}><Trash2 className="text-muted-foreground"/></Button>
      </div>)}
      {(form.formState.errors.requirements?.root?.message ?? form.formState.errors.requirements?.message) && <p role="alert" className="text-sm text-destructive">{form.formState.errors.requirements?.root?.message ?? form.formState.errors.requirements?.message}</p>}
      <Button type="button" variant="outline" className="w-fit" onClick={() => requirements.append({ skill: '', required: true, expected_level: '' })}><Plus data-icon="inline-start"/>Ajouter une exigence</Button>
    </CardContent></Card>
    <div className="flex flex-col-reverse gap-3 sm:flex-row sm:justify-end"><Button type="button" variant="outline" render={<Link href="/offers"/>}>Annuler</Button><Button type="submit" disabled={mutation.isPending}>{mutation.isPending ? 'Enregistrement…' : id === undefined ? 'Créer l’offre' : 'Enregistrer les modifications'}</Button></div>
  </form></Form>
}

export function OfferFormPage({ id }: { id?: number }) {
  const offer = useOffer(id ?? Number.NaN)
  useEffect(() => { if (offer.error) toast.error(formatApiError(offer.error)) }, [offer.error])

  if (id !== undefined && (!Number.isInteger(id) || id <= 0)) return <EmptyState icon={Plus} title="Offre introuvable" description="L’identifiant fourni n’est pas valide."/>
  if (id !== undefined && offer.isPending) return <><PageHeading title="Modifier l’offre"/><LoadingState rows={3}/></>
  if (id !== undefined && offer.isError) return <><Button variant="ghost" size="sm" render={<Link href="/offers"/>} className="w-fit px-0"><ArrowLeft data-icon="inline-start"/>Retour aux offres</Button><ErrorState message={formatApiError(offer.error)} onRetry={() => void offer.refetch()}/></>
  if (id !== undefined && !offer.data) return <EmptyState icon={Plus} title="Offre introuvable" description="L’offre demandée n’a pas été retournée par l’API."/>

  const initial = offer.data ? { title: offer.data.title, description: offer.data.description, location: offer.data.location ?? '', requirements: offer.data.requirements.map((item) => ({ skill: item.skill, required: item.required, expected_level: item.expected_level ?? '' })) } : undefined
  return <div className="flex flex-col gap-5"><Button variant="ghost" size="sm" render={<Link href="/offers"/>} className="w-fit px-0 text-muted-foreground"><ArrowLeft data-icon="inline-start"/>Retour aux offres</Button><PageHeading title={id === undefined ? 'Nouvelle offre' : 'Modifier l’offre'} description="Les compétences requises sont enregistrées avec leur niveau individuel."/><OfferForm key={id ?? 'new'} id={id} initial={initial}/></div>
}