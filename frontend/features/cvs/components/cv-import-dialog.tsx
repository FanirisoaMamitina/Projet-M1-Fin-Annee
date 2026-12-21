'use client'

import { useRef, useState } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { Check, FileText, LoaderCircle, Upload, X } from 'lucide-react'
import { toast } from 'sonner'
import { Button } from '@/components/ui/button'
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { Progress } from '@/components/ui/progress'
import { cvsService } from '@/features/cvs/services/cvs'
import { cvFileSchema } from '@/features/cvs/schemas/cv-upload-schema'
import { formatApiError } from '@/lib/api/errors'

type UploadRow = { id: string; file: File; state: 'ready' | 'sending' | 'extracting' | 'done' | 'error'; error?: string }

/** Fenêtre d'import : sélection des fichiers, envoi un par un, puis fermeture. Les noms extraits apparaissent directement dans le tableau des CV. */
export function CVImportDialog({ open, onOpenChange }: { open: boolean; onOpenChange: (open: boolean) => void }) {
  const queryClient = useQueryClient()
  const inputRef = useRef<HTMLInputElement>(null)
  const [rows, setRows] = useState<UploadRow[]>([])
  const [dragging, setDragging] = useState(false)
  const [submitting, setSubmitting] = useState(false)
  const updateRow = (id: string, update: Partial<UploadRow>) => setRows((current) => current.map((row) => row.id === id ? { ...row, ...update } : row))
  const pending = rows.filter((row) => row.state === 'ready' || row.state === 'error')

  const addFiles = (files: File[]) => {
    const valid: UploadRow[] = []
    const errors: string[] = []
    for (const file of files) {
      const parsed = cvFileSchema.safeParse(file)
      if (!parsed.success) { errors.push(`${file.name} : ${parsed.error.issues[0]?.message ?? 'format non pris en charge'}`); continue }
      valid.push({ id: `${file.name}-${file.lastModified}-${crypto.randomUUID()}`, file, state: 'ready' })
    }
    setRows((current) => [...current, ...valid])
    if (errors.length) toast.error(errors.join(' · '))
  }

  const handleOpenChange = (next: boolean) => {
    if (!next && submitting) return // pas de fermeture pendant l'envoi
    if (!next) setRows([])
    onOpenChange(next)
  }

  const startUploads = async () => {
    if (submitting || !pending.length) return
    setSubmitting(true)
    let imported = 0
    let toConfirm = 0
    let failed = 0
    for (const row of pending) {
      updateRow(row.id, { state: 'sending', error: undefined })
      try {
        const result = await cvsService.upload(row.file, () => updateRow(row.id, { state: 'extracting' }))
        updateRow(row.id, { state: 'done' })
        imported += 1
        if (result.name_status === 'needs_confirmation') toConfirm += 1
      } catch (error) {
        failed += 1
        updateRow(row.id, { state: 'error', error: formatApiError(error) })
      }
    }
    await queryClient.invalidateQueries({ queryKey: ['cvs'] })
    setSubmitting(false)
    if (imported) {
      toast.success(`${imported} CV importé${imported > 1 ? 's' : ''}.`, toConfirm ? { description: `${toConfirm} nom${toConfirm > 1 ? 's' : ''} à confirmer : ouvrez la fiche du CV pour le corriger.` } : undefined)
    }
    if (!failed) { setRows([]); onOpenChange(false) } // tout est passé : on retrouve les CV directement dans le tableau
    else setRows((current) => current.filter((row) => row.state !== 'done')) // on ne garde que les fichiers en erreur
  }

  return (
    <Dialog open={open} onOpenChange={handleOpenChange}>
      <DialogContent className="sm:max-w-xl">
        <DialogHeader>
          <DialogTitle>Importer des CV</DialogTitle>
          <DialogDescription>PDF ou DOCX, 10 Mo maximum par fichier. Le nom du propriétaire est extrait automatiquement de chaque CV.</DialogDescription>
        </DialogHeader>
        <button type="button" disabled={submitting} onClick={() => inputRef.current?.click()} onDragOver={(event) => { event.preventDefault(); setDragging(true) }} onDragLeave={() => setDragging(false)} onDrop={(event) => { event.preventDefault(); setDragging(false); if (!submitting) addFiles(Array.from(event.dataTransfer.files)) }} className={`flex min-h-36 w-full flex-col items-center justify-center gap-2 rounded-xl border border-dashed px-5 py-6 text-center transition-colors disabled:pointer-events-none disabled:opacity-60 ${dragging ? 'border-primary bg-accent' : 'border-border bg-muted/30 hover:bg-muted/60'}`}>
          <span className="grid size-11 place-items-center rounded-full bg-accent text-primary"><Upload className="size-5"/></span>
          <span className="font-medium">Glissez vos fichiers ici ou parcourez</span>
          <span className="text-sm text-muted-foreground">Vous pouvez sélectionner plusieurs fichiers.</span>
        </button>
        <input ref={inputRef} type="file" accept=".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document" multiple className="sr-only" onChange={(event) => { addFiles(Array.from(event.target.files ?? [])); event.currentTarget.value = '' }}/>
        {rows.length > 0 && <ul className="flex max-h-60 flex-col gap-2 overflow-y-auto pr-1">
          {rows.map((row) => <li key={row.id} className="flex items-start gap-3 rounded-xl border border-border p-3">
            <FileText className="mt-0.5 size-5 shrink-0 text-primary"/>
            <div className="min-w-0 flex-1">
              <p className="truncate text-sm font-medium">{row.file.name}</p>
              <p className="mt-0.5 text-xs text-muted-foreground">{(row.file.size / (1024 * 1024)).toFixed(1)} Mo</p>
              {(row.state === 'sending' || row.state === 'extracting') && <p className="mt-2 flex items-center gap-2 text-xs text-muted-foreground"><LoaderCircle className="size-3.5 animate-spin motion-reduce:animate-none"/>{row.state === 'sending' ? 'Envoi…' : 'Extraction en cours…'}</p>}
              {row.state === 'extracting' && <Progress value={null} className="mt-2 h-1.5" aria-label={`Extraction de ${row.file.name}`}/>}
              {row.state === 'done' && <p className="mt-2 flex items-center gap-1.5 text-xs text-success"><Check className="size-3.5"/>Importé</p>}
              {row.state === 'error' && <p role="alert" className="mt-2 text-xs text-destructive">{row.error}</p>}
            </div>
            {(row.state === 'ready' || row.state === 'error') && !submitting && <Button type="button" variant="ghost" size="icon" aria-label={`Retirer ${row.file.name}`} onClick={() => setRows((current) => current.filter((item) => item.id !== row.id))}><X/></Button>}
          </li>)}
        </ul>}
        <DialogFooter>
          <Button type="button" variant="outline" disabled={submitting} onClick={() => handleOpenChange(false)}>Annuler</Button>
          <Button type="button" onClick={() => void startUploads()} disabled={submitting || !pending.length}>
            <Upload data-icon="inline-start"/>{submitting ? 'Importation…' : pending.length > 1 ? `Importer ${pending.length} fichiers` : 'Importer'}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}