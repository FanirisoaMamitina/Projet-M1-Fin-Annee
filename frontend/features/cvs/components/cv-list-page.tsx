'use client'

import { useEffect, useMemo, useState } from 'react'
import { useRouter } from 'next/navigation'
import { motion, useReducedMotion } from 'motion/react'
import { useQueryClient, useMutation } from '@tanstack/react-query'
import { ArrowDown, ArrowUp, ArrowUpDown, FileText, Plus, Search, Trash2, X } from 'lucide-react'
import { toast } from 'sonner'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription, AlertDialogFooter, AlertDialogHeader, AlertDialogTitle } from '@/components/ui/alert-dialog'
import { CandidateAvatar } from '@/components/shared/candidate-avatar'
import { EmptyState, ErrorState, PageHeading, TableLoadingState } from '@/components/shared/page-states'
import { CVImportDialog } from '@/features/cvs/components/cv-import-dialog'
import { useCVs } from '@/features/cvs/hooks/use-cvs'
import { cvsService } from '@/features/cvs/services/cvs'
import { DEFAULT_PAGE_SIZE } from '@/lib/constants'
import { formatApiError } from '@/lib/api/errors'
import { formatDate } from '@/types/utils'
import type { CVListItem } from '@/types/api'

export function CVListPage({ initialStatus = 'all', autoOpenImport = false }: { initialStatus?: string; autoOpenImport?: boolean }) {
  const queryClient = useQueryClient()
  const router = useRouter()
  const reduceMotion = useReducedMotion()
  const cvs = useCVs()
  const [sortKey, setSortKey] = useState<'name' | 'date' | 'skills'>('date')
  const [sortDirection, setSortDirection] = useState<'asc' | 'desc'>('desc')
  const [search, setSearch] = useState('')
  const [status, setStatus] = useState(initialStatus === 'needs_confirmation' || initialStatus === 'extracted' ? initialStatus : 'all')
  const [page, setPage] = useState(1)
  const [deleting, setDeleting] = useState<CVListItem | null>(null)
  const [importOpen, setImportOpen] = useState(autoOpenImport)
  useEffect(() => { if (autoOpenImport) router.replace('/cvs', { scroll: false }) }, [autoOpenImport, router])
  const deleteMutation = useMutation({
    mutationFn: (id: number) => cvsService.remove(id),
    onSuccess: async (_data, id) => { queryClient.removeQueries({ queryKey: ['cvs', id] }); await Promise.all([queryClient.invalidateQueries({ queryKey: ['cvs'] }), queryClient.invalidateQueries({ queryKey: ['analyses'] }), queryClient.invalidateQueries({ queryKey: ['results'] })]); toast.success('CV supprimé, ainsi que ses analyses.'); setDeleting(null) },
    onError: (error) => toast.error(formatApiError(error)),
  })

  const filtered = useMemo(() => (cvs.data ?? []).filter((cv) => {
    const matchesSearch = `${cv.candidate_name} ${cv.filename}`.toLocaleLowerCase('fr').includes(search.toLocaleLowerCase('fr'))
    const matchesStatus = status === 'all' || cv.name_status === status
    return matchesSearch && matchesStatus
  }).sort((a, b) => {
    const comparison = sortKey === 'name' ? a.candidate_name.localeCompare(b.candidate_name, 'fr') : sortKey === 'date' ? Date.parse(a.uploaded_at) - Date.parse(b.uploaded_at) : a.skills_count - b.skills_count
    return sortDirection === 'asc' ? comparison : -comparison
  }), [cvs.data, search, status, sortDirection, sortKey])
  const pageCount = Math.max(1, Math.ceil(filtered.length / DEFAULT_PAGE_SIZE))
  const currentPage = Math.min(page, pageCount)
  const visible = filtered.slice((currentPage - 1) * DEFAULT_PAGE_SIZE, currentPage * DEFAULT_PAGE_SIZE)
  const sortBy = (key: 'name' | 'date' | 'skills') => {
    if (sortKey === key) setSortDirection((current) => current === 'asc' ? 'desc' : 'asc')
    else { setSortKey(key); setSortDirection(key === 'date' ? 'desc' : 'asc') }
  }
  const sortButton = (label: string, key: 'name' | 'date' | 'skills') => {
    const Icon = sortKey === key ? sortDirection === 'asc' ? ArrowUp : ArrowDown : ArrowUpDown
    return <Button type="button" variant="ghost" size="sm" className="-ml-2" onClick={() => sortBy(key)}>{label}<Icon data-icon="inline-end"/></Button>
  }

  if (cvs.isPending) return <><PageHeading title="CV" description="Consultez les fichiers et les informations extraites par l’API."/><TableLoadingState columns={5}/></>
  if (cvs.isError) return <><PageHeading title="CV" description="Consultez les fichiers et les informations extraites par l’API."/><ErrorState message={formatApiError(cvs.error)} onRetry={() => void cvs.refetch()}/></>

  return (
    <div className="flex flex-col gap-5">
      <PageHeading title="CV" description="Consultez les fichiers et les informations extraites par l’API." actions={<Button onClick={() => setImportOpen(true)}><Plus data-icon="inline-start"/>Importer des CV</Button>}/>
      <Card><CardContent className="p-0">
        <div className="flex flex-col gap-3 border-b border-border p-4 sm:flex-row sm:items-center">
          <label className="relative min-w-0 flex-1"><Search className="absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground"/><Input value={search} onChange={(event) => { setSearch(event.target.value); setPage(1) }} placeholder="Rechercher un nom ou un fichier…" className="pl-9" aria-label="Rechercher un CV"/></label>
          {status !== 'all' && <Button type="button" variant="outline" size="sm" onClick={() => { setStatus('all'); setPage(1) }}>{status === 'needs_confirmation' ? 'Nom à confirmer' : 'Nom extrait'}<X data-icon="inline-end"/></Button>}
          <span className="whitespace-nowrap text-sm text-muted-foreground">{filtered.length} CV</span>
        </div>
        {filtered.length ? <>
          <div className="overflow-x-auto"><Table><TableHeader><TableRow><TableHead aria-sort={sortKey === 'name' ? sortDirection === 'asc' ? 'ascending' : 'descending' : 'none'}>{sortButton('Propriétaire', 'name')}</TableHead><TableHead>Fichier</TableHead><TableHead aria-sort={sortKey === 'date' ? sortDirection === 'asc' ? 'ascending' : 'descending' : 'none'}>{sortButton('Date d’import', 'date')}</TableHead><TableHead aria-sort={sortKey === 'skills' ? sortDirection === 'asc' ? 'ascending' : 'descending' : 'none'}>{sortButton('Compétences', 'skills')}</TableHead><TableHead className="w-20 text-right">Actions</TableHead></TableRow></TableHeader><TableBody>{visible.map((cv, index) => <motion.tr key={cv.id} tabIndex={0} aria-label={`Ouvrir le CV de ${cv.candidate_name}`} onClick={() => router.push(`/cvs/${cv.id}`)} onKeyDown={(event) => { if (event.target === event.currentTarget && event.key === 'Enter') router.push(`/cvs/${cv.id}`) }} initial={reduceMotion ? false : { opacity: 0, y: 5 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.16, delay: reduceMotion ? 0 : Math.min(index * 0.025, 0.18) }} className="cursor-pointer border-b border-border transition-colors hover:bg-muted/50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring">
            <TableCell><span className="flex items-center gap-3 font-medium"><CandidateAvatar name={cv.candidate_name} className="size-8"/><span className="max-w-48 truncate">{cv.candidate_name}</span>{cv.name_status === 'needs_confirmation' && <Badge variant="warning" className="shrink-0">À confirmer</Badge>}</span></TableCell>
            <TableCell className="max-w-64 truncate text-muted-foreground">{cv.filename}</TableCell><TableCell className="whitespace-nowrap text-muted-foreground">{formatDate(cv.uploaded_at)}</TableCell><TableCell>{cv.skills_count}</TableCell>
            <TableCell className="text-right"><Button variant="ghost" size="icon" aria-label={`Supprimer le CV ${cv.candidate_name}`} onClick={(event) => { event.stopPropagation(); setDeleting(cv) }} onKeyDown={(event) => event.stopPropagation()}><Trash2 className="text-muted-foreground"/></Button></TableCell>
          </motion.tr>)}</TableBody></Table></div>
          <div className="flex items-center justify-between border-t border-border px-4 py-3 text-sm"><span className="text-muted-foreground">Page {currentPage} sur {pageCount}</span><div className="flex gap-2"><Button variant="outline" size="sm" disabled={currentPage <= 1} onClick={() => setPage(currentPage - 1)}>Précédent</Button><Button variant="outline" size="sm" disabled={currentPage >= pageCount} onClick={() => setPage(currentPage + 1)}>Suivant</Button></div></div>
        </> : <div className="p-4"><EmptyState icon={FileText} title={search || status !== 'all' ? 'Aucun résultat' : 'Aucun CV importé'} description={search || status !== 'all' ? 'Modifiez la recherche ou le filtre.' : 'Les CV retournés par l’API apparaîtront ici.'} action={!search && status === 'all' ? <Button onClick={() => setImportOpen(true)}><Plus data-icon="inline-start"/>Importer des CV</Button> : undefined}/></div>}
      </CardContent></Card>
      <AlertDialog open={Boolean(deleting)} onOpenChange={(open) => !open && setDeleting(null)}><AlertDialogContent><AlertDialogHeader><AlertDialogTitle>Supprimer ce CV ?</AlertDialogTitle><AlertDialogDescription>Le CV de {deleting?.candidate_name ?? 'ce candidat'} sera supprimé, ainsi que tout l’historique d’analyse (résultats et relectures) qui le concerne. Cette action est définitive.</AlertDialogDescription></AlertDialogHeader><AlertDialogFooter><AlertDialogCancel disabled={deleteMutation.isPending}>Annuler</AlertDialogCancel><AlertDialogAction disabled={deleteMutation.isPending} onClick={() => deleting && deleteMutation.mutate(deleting.id)}>Supprimer</AlertDialogAction></AlertDialogFooter></AlertDialogContent></AlertDialog>
      <CVImportDialog open={importOpen} onOpenChange={setImportOpen}/>
    </div>
  )
}