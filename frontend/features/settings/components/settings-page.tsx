'use client'

import { useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import { BrainCircuit, CheckCircle2, CircleHelp, Wifi, WifiOff } from 'lucide-react'
import { toast } from 'sonner'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { PageHeading } from '@/components/shared/page-states'
import { useApiStatus } from '@/hooks/use-api-status'
import { DEFAULT_API_BASE_URL, getApiBaseUrl } from '@/lib/api/client'
import { settingsService } from '@/features/settings/services/settings'
import { formatApiError } from '@/lib/api/errors'
import { getAiOverview, getApiConnectionState } from '@/lib/ai/status'

export function SettingsPage() {
  const api = useApiStatus()
  const [url, setUrl] = useState(getApiBaseUrl())
  const [testState, setTestState] = useState<'idle' | 'connected' | 'error'>('idle')
  const test = useMutation({ mutationFn: () => settingsService.testConnection(url.trim()), onSuccess: () => { setTestState('connected'); toast.success('Connexion à l’API établie.') }, onError: (error) => { setTestState('error'); toast.error(formatApiError(error)) } })
  const state = api.data
  const connection = getApiConnectionState({ isError: api.isError, isPending: api.isPending, error: api.error })
  const aiOverview = getAiOverview(state, connection)
  const badgeVariant = (tone: 'success' | 'warning' | 'error' | 'neutral') => tone === 'error' ? 'destructive' as const : tone
  const ollamaDetail = aiOverview.detail ?? state?.ollama?.model ?? undefined

  return <div className="flex flex-col gap-5"><PageHeading title="Paramètres" description="Configurez l’URL d’API et vérifiez l’état du service IA."/>
    <Card><CardHeader><CardTitle className="flex items-center gap-2"><Wifi className="size-5 text-primary"/>Connexion à l’API</CardTitle><CardDescription>La connexion est testée sur GET /ai/status. La valeur du champ sert au test courant.</CardDescription></CardHeader><CardContent className="flex flex-col gap-4">
      <label className="flex flex-col gap-2 text-sm font-medium">URL de l’API<Input value={url} onChange={(event) => { setUrl(event.target.value); setTestState('idle') }} placeholder={DEFAULT_API_BASE_URL} inputMode="url"/></label>
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center"><Button onClick={() => test.mutate()} disabled={test.isPending || !url.trim()}>{test.isPending ? 'Test en cours…' : 'Tester la connexion'}</Button><span role="status" className="flex items-center gap-2 text-sm text-muted-foreground">{testState === 'connected' ? <><CheckCircle2 className="size-4 text-success"/>Connexion réussie</> : testState === 'error' ? <><WifiOff className="size-4 text-destructive"/>Échec de connexion</> : api.isError ? <><WifiOff className="size-4 text-destructive"/>{connection === 'offline' ? 'API hors ligne' : 'API en erreur'}</> : api.isPending ? 'Vérification…' : <><Wifi className="size-4 text-success"/>API connectée</>}</span></div>
      <p className="flex items-start gap-2 text-xs text-muted-foreground"><CircleHelp className="mt-0.5 size-4 shrink-0"/>Pour modifier l’URL utilisée par l’application, configurez NEXT_PUBLIC_API_URL dans les variables du projet. Modifier ce champ ne change que le test.</p>
    </CardContent></Card>
    <Card><CardHeader><CardTitle className="flex items-center gap-2"><BrainCircuit className="size-5 text-primary"/>Services IA</CardTitle><CardDescription>État lu depuis GET /ai/status.</CardDescription></CardHeader><CardContent className="flex flex-col gap-3">
      <div className="flex items-start gap-3 rounded-xl border border-border p-4"><span className="grid size-9 place-items-center rounded-lg bg-accent text-primary"><BrainCircuit className="size-4"/></span><div className="min-w-0 flex-1"><div className="flex flex-wrap items-center gap-2"><p className="font-medium">{state?.ollama?.label ?? (state?.ollama?.provider && state.ollama.provider !== 'ollama' ? 'LLM en ligne' : 'Ollama')}</p><Badge variant={badgeVariant(aiOverview.tone)}>{aiOverview.label}</Badge></div>{ollamaDetail && <p className={`mt-1 break-words text-sm ${aiOverview.tone === 'error' ? 'text-destructive' : 'text-muted-foreground'}`}>{ollamaDetail}</p>}</div></div>
      {api.isError && <p role="alert" className="text-sm text-destructive">{formatApiError(api.error)}</p>}
    </CardContent></Card>
  </div>
}