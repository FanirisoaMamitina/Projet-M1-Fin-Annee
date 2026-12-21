'use client'

import { useEffect, useState } from 'react'
import { Check, ChevronDown, LoaderCircle, RotateCw, Sparkles } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { useAiExplanation } from '@/features/review/hooks/use-ai-explanation'
import { formatApiError } from '@/lib/api/errors'

export function AiVoice({ resultId, skill, defaultOpen = false }: { resultId: number; skill: string; defaultOpen?: boolean }) {
  const [open, setOpen] = useState(defaultOpen)
  const [nonce, setNonce] = useState(0)
  const [armed, setArmed] = useState(false)
  // L'analyse démarre dès que l'exigence est sélectionnée (légère temporisation pour ne pas analyser les éléments simplement survolés avec J/K).
  useEffect(() => {
    setOpen(defaultOpen); setNonce(0); setArmed(false)
    const timer = window.setTimeout(() => setArmed(true), 500)
    return () => window.clearTimeout(timer)
  }, [resultId, defaultOpen])
  const ai = useAiExplanation(resultId, armed || open, nonce)
  return <div className="mt-3 overflow-hidden rounded-xl border border-border">
    <button type="button" onClick={() => setOpen((value) => !value)} aria-expanded={open} className="flex w-full items-center gap-3 px-4 py-3 text-left text-sm font-medium transition-colors hover:bg-muted/50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring motion-reduce:transition-none"><span className="grid size-7 place-items-center rounded-full bg-primary/10 text-primary"><Sparkles className="size-4" aria-hidden="true"/></span><span className="flex-1">Voir la preuve trouvée dans le CV</span>
      {ai.isFetching ? <span role="status" className="inline-flex items-center gap-1.5 text-xs font-normal text-muted-foreground"><LoaderCircle className="size-3.5 animate-spin" aria-hidden="true"/>Analyse…</span> : ai.data ? <span className="inline-flex items-center gap-1.5 text-xs font-normal text-success"><Check className="size-3.5" aria-hidden="true"/>Prête</span> : null}
      <ChevronDown className={`size-4 text-muted-foreground transition-transform motion-reduce:transition-none ${open ? 'rotate-180' : ''}`} aria-hidden="true"/></button>
    {open && <div className="border-t border-border bg-muted/30 p-5">
      {ai.isFetching ? <div role="status" className="flex items-center gap-3 text-sm text-muted-foreground"><LoaderCircle className="size-4 animate-spin" aria-hidden="true"/>L’IA relit le CV à propos de « {skill} »… cela peut prendre jusqu’à une minute.</div>
      : ai.isError ? <div role="alert" className="space-y-2 text-sm"><p className="text-destructive">{formatApiError(ai.error)}</p><Button size="sm" variant="outline" onClick={() => void ai.refetch()}><RotateCw data-icon="inline-start"/>Réessayer</Button></div>
      : ai.data ? <div className="space-y-4">
          <p className="text-[15px] leading-7">{ai.data.message}</p>
          {ai.data.passages.length > 0 && <ul className="space-y-2">{ai.data.passages.map((passage, index) => <li key={index} className="rounded-lg bg-card px-4 py-3 ring-1 ring-border"><p className="text-sm leading-6"><mark className="rounded bg-warning/20 px-1 py-0.5 text-foreground">« {passage.quote} »</mark></p>{passage.comment && <p className="mt-1.5 text-xs text-muted-foreground">{passage.comment}</p>}</li>)}</ul>}
          <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-muted-foreground"><span>{ai.data.source === 'ai' ? `Généré par ${ai.data.model ?? 'l’IA'} · extraits vérifiés dans le CV` : 'IA indisponible : synthèse automatique à partir du résultat'}</span><Button size="sm" variant="ghost" onClick={() => setNonce((value) => value + 1)}><RotateCw data-icon="inline-start"/>Régénérer</Button></div>
        </div> : null}
    </div>}
  </div>
}