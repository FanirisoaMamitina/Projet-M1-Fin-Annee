import { redirect } from 'next/navigation'

// Page masquée : l'accès direct à /evaluations renvoie vers le tableau de bord.
// Pour la réactiver : retirer la redirection, rendre <EvaluationsPage /> et remettre le lien dans components/layout/navigation.tsx.
export default function EvaluationsRoute() {
  redirect('/dashboard')
}