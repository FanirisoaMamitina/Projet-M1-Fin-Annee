import type { LucideIcon } from 'lucide-react'
import { AlertCircle, RefreshCw } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'

export function PageHeading({ title, description, actions }: { title: string; description?: string; actions?: React.ReactNode }) {
  return <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between"><div className="min-w-0"><h2 className="text-[26px] font-semibold tracking-tight sm:text-[28px]">{title}</h2>{description && <p className="mt-1.5 max-w-3xl text-sm text-muted-foreground">{description}</p>}</div>{actions && <div className="flex shrink-0 items-center gap-2">{actions}</div>}</div>
}

export function LoadingState({ rows = 3 }: { rows?: number }) {
  return <div className="flex flex-col gap-3" aria-label="Chargement" role="status">{Array.from({ length: rows }, (_, index) => <Skeleton key={index} className="h-16 w-full rounded-xl" />)}<span className="sr-only">Chargement des données</span></div>
}

export function MetricCardsSkeleton() {
  return <div role="status" aria-label="Chargement des indicateurs" className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">{Array.from({ length: 4 }, (_, index) => <div key={index} className="flex h-32 items-center justify-between rounded-xl border border-border bg-card p-5"><div className="flex flex-col gap-3"><Skeleton className="h-4 w-24"/><Skeleton className="h-7 w-16"/></div><Skeleton className="size-10 rounded-xl"/></div>)}</div>
}

export function TableLoadingState({ rows = 5, columns = 5 }: { rows?: number; columns?: number }) {
  return <div role="status" aria-label="Chargement du tableau" className="overflow-hidden rounded-xl border border-border bg-card"><div className="grid gap-4 border-b border-border bg-muted/40 p-4" style={{ gridTemplateColumns: `repeat(${columns}, minmax(0, 1fr))` }}>{Array.from({ length: columns }, (_, index) => <Skeleton key={index} className="h-4 w-3/4"/>)}</div><div className="flex flex-col gap-4 p-4">{Array.from({ length: rows }, (_, row) => <div key={row} className="grid items-center gap-4" style={{ gridTemplateColumns: `repeat(${columns}, minmax(0, 1fr))` }}>{Array.from({ length: columns }, (_, column) => <Skeleton key={column} className="h-8 w-full"/>)}</div>)}</div><span className="sr-only">Chargement des données</span></div>
}

export function MatrixLoadingState() {
  return <div role="status" aria-label="Chargement de la matrice" className="overflow-hidden rounded-xl border border-border bg-card p-4"><div className="grid min-w-[44rem] grid-cols-[minmax(10rem,1fr)_repeat(4,minmax(7rem,1fr))] gap-3">{Array.from({ length: 5 }, (_, column) => <Skeleton key={`head-${column}`} className="h-8"/>)}{Array.from({ length: 20 }, (_, cell) => <Skeleton key={cell} className="h-11 rounded-lg"/>)}</div><span className="sr-only">Chargement des résultats</span></div>
}


export function ErrorState({ message, onRetry }: { message: string; onRetry: () => void }) {
  return <div role="alert" className="flex flex-col items-center justify-center gap-3 rounded-xl border border-destructive/30 bg-card px-6 py-12 text-center"><span className="grid size-11 place-items-center rounded-full bg-destructive/10 text-destructive"><AlertCircle className="size-5" /></span><div><p className="font-medium">Impossible de charger les données</p><p className="mt-1 max-w-lg text-sm text-muted-foreground">{message}</p></div><Button variant="outline" onClick={onRetry}><RefreshCw data-icon="inline-start"/>Réessayer</Button></div>
}

export function EmptyState({ icon: Icon, title, description, action }: { icon: LucideIcon; title: string; description: string; action?: React.ReactNode }) {
  return <div className="flex flex-col items-center justify-center gap-3 rounded-xl border border-dashed border-border bg-card px-6 py-12 text-center"><span className="grid size-12 place-items-center rounded-full bg-accent text-accent-foreground"><Icon className="size-5" /></span><div><p className="font-medium">{title}</p><p className="mt-1 max-w-md text-sm text-muted-foreground">{description}</p></div>{action}</div>
}
