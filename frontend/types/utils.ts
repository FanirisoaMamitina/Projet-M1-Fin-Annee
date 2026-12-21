export function getInitials(name: string) {
  return name.trim().split(/\s+/).slice(0, 2).map((part) => part[0] ?? '').join('').toUpperCase()
}

export function getStableAvatarColor(name: string) {
  const palette = ['bg-primary/10 text-primary', 'bg-success/10 text-success', 'bg-info/10 text-info', 'bg-warning/10 text-warning']
  const hash = [...name].reduce((total, character) => (total * 31 + character.charCodeAt(0)) >>> 0, 0)
  return palette[hash % palette.length]
}

export function formatDate(value: string) {
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return value
  return new Intl.DateTimeFormat('fr-FR', { dateStyle: 'medium', timeStyle: 'short' }).format(date)
}

export function formatAsyncStatus(status: string) {
  const labels: Record<string, string> = { pending: 'En attente', running: 'En cours', completed: 'Terminé', error: 'Erreur' }
  return labels[status] ?? 'État inconnu'
}

export function formatSimilarity(value: number | null | undefined) {
  return value == null ? null : `${Math.round(value * 100)} % · indicatif`
}
