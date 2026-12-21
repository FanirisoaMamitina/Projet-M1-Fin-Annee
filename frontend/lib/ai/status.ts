import { ApiError } from '@/lib/api/errors'
import type { AiStatus } from '@/types/api'

export type StatusTone = 'success' | 'warning' | 'error' | 'neutral'
export type ApiConnectionState = 'offline' | 'error' | 'pending' | 'ready'
export type AiState = { label: string; tone: StatusTone; detail?: string }

export function getApiConnectionState({ isError, isPending, error }: { isError: boolean; isPending: boolean; error: unknown }): ApiConnectionState {
  if (isError) return error instanceof ApiError && error.isNetworkError ? 'offline' : 'error'
  return isPending ? 'pending' : 'ready'
}

function spacyModels(status: AiStatus | undefined) {
  return Array.isArray(status?.spacy) ? status.spacy : []
}

/** Noms des modèles spaCy déjà chargés en mémoire par le backend. */
export function getLoadedSpacyModels(status: AiStatus | undefined) {
  return spacyModels(status).filter((model) => model.loaded).map((model) => model.name)
}

export function getAiOverview(status: AiStatus | undefined, connection: ApiConnectionState): AiState {
  if (connection === 'offline') return { label: 'API hors ligne', tone: 'error', detail: 'Démarrez le backend (scripts\\start-backend.ps1).' }
  if (connection === 'error') return { label: 'API en erreur', tone: 'error' }
  if (connection === 'pending') return { label: 'Connexion API…', tone: 'neutral' }
  const ollama = status?.ollama
  if (!ollama) return { label: 'État inconnu', tone: 'neutral' }
  const model = ollama.model ?? 'LLM'
  if (ollama.provider && ollama.provider !== 'ollama') {
    const name = ollama.label ?? 'LLM en ligne'
    if (ollama.enabled === false) return { label: `${name} désactivé (mode dégradé)`, tone: 'warning', detail: ollama.error ?? 'Vérifiez la configuration du LLM dans backend/.env.' }
    if (!ollama.available) return { label: `${name} suspendu (mode dégradé)`, tone: 'warning', detail: ollama.error ?? 'Quota atteint ou clé refusée : l’analyse continue sans LLM.' }
    return { label: `IA disponible · ${model}`, tone: 'success', detail: ollama.error ?? undefined }
  }
  if (ollama.enabled === false) return { label: 'LLM désactivé (mode dégradé)', tone: 'warning', detail: 'OLLAMA_ENABLED=false dans backend/.env : correspondance par mots-clés uniquement.' }
  if (!ollama.available) return { label: 'Ollama injoignable (mode dégradé)', tone: 'warning', detail: 'Lancez Ollama pour activer l’analyse par LLM.' }
  if (ollama.model_available === false) return { label: `Modèle ${model} absent`, tone: 'warning', detail: `Exécutez : ollama pull ${model}` }
  return { label: `IA disponible · ${model}`, tone: 'success' }
}

export function getAiServiceState(service: 'spacy' | 'embeddings', status: AiStatus | undefined, connection: ApiConnectionState): AiState {
  if (connection === 'offline') return { label: 'API hors ligne', tone: 'error' }
  if (connection === 'error') return { label: 'API en erreur', tone: 'error' }
  if (connection === 'pending') return { label: 'Vérification…', tone: 'neutral' }
  if (service === 'spacy') {
    const models = spacyModels(status)
    if (!models.length) return { label: 'État inconnu', tone: 'neutral' }
    const installed = models.filter((model) => model.installed)
    const missing = models.filter((model) => !model.installed).map((model) => model.name)
    if (!installed.length) return { label: 'Modèles non installés', tone: 'warning', detail: 'python -m spacy download fr_core_news_sm puis en_core_web_sm' }
    const detail = missing.length ? `Manquant : ${missing.join(', ')}` : undefined
    const loaded = getLoadedSpacyModels(status)
    if (loaded.length) return { label: 'Chargé', tone: 'success', detail }
    return { label: 'Installé · chargé à la première analyse', tone: 'neutral', detail }
  }
  const data = status?.embeddings
  if (!data) return { label: 'État inconnu', tone: 'neutral' }
  const detail = [data.model, data.device].filter(Boolean).join(' · ') || undefined
  if (data.loaded) return { label: 'Chargé', tone: 'success', detail }
  if (data.cached) return { label: 'En cache · chargé à la première analyse', tone: 'neutral', detail }
  return { label: 'Modèle non téléchargé', tone: 'warning', detail: 'Téléchargé au premier usage (connexion Internet requise).' }
}