export function candidateNameIsConfirmed(status: 'extracted' | 'needs_confirmation') {
  return status === 'extracted'
}

export function candidateLabel(name: string, needsConfirmation: boolean) {
  return needsConfirmation ? `${name} (nom à confirmer)` : name
}
