import type { ReactNode } from "react";

export function PageTitle({ title, description, action }: { title: string; description?: string; action?: ReactNode }) {
  return <div className="mb-6 flex flex-col justify-between gap-4 sm:flex-row sm:items-start"><div><h1 className="text-2xl font-semibold tracking-tight text-slate-950 sm:text-3xl">{title}</h1>{description && <p className="mt-2 max-w-3xl text-sm leading-6 text-slate-600">{description}</p>}</div>{action && <div className="shrink-0">{action}</div>}</div>;
}

export function Panel({ children, className = "" }: { children: ReactNode; className?: string }) {
  return <section className={`rounded-xl border border-slate-200 bg-white p-5 shadow-soft sm:p-6 ${className}`}>{children}</section>;
}

export function Notice({ children, tone = "info" }: { children: ReactNode; tone?: "info" | "error" | "success" | "warning" }) {
  const styles = { info: "border-blue-200 bg-blue-50 text-blue-900", error: "border-rose-200 bg-rose-50 text-rose-900", success: "border-emerald-200 bg-emerald-50 text-emerald-900", warning: "border-amber-200 bg-amber-50 text-amber-950" };
  return <div role={tone === "error" ? "alert" : "status"} className={`rounded-lg border px-4 py-3 text-sm leading-6 ${styles[tone]}`}>{children}</div>;
}

export function EmptyState({ title, children }: { title: string; children?: ReactNode }) {
  return <div className="rounded-xl border border-dashed border-slate-300 bg-white px-5 py-10 text-center"><h2 className="text-base font-semibold text-slate-800">{title}</h2>{children && <div className="mx-auto mt-2 max-w-xl text-sm leading-6 text-slate-600">{children}</div>}</div>;
}

export function Button({ children, variant = "primary", className = "", ...props }: React.ButtonHTMLAttributes<HTMLButtonElement> & { variant?: "primary" | "secondary" | "danger" | "quiet" }) {
  const common = "inline-flex min-h-10 items-center justify-center rounded-lg px-4 py-2 text-sm font-semibold transition-colors disabled:cursor-not-allowed disabled:opacity-50";
  const styles = { primary: "bg-blue-600 text-white hover:bg-blue-700", secondary: "border border-slate-300 bg-white text-slate-700 hover:bg-slate-50", danger: "bg-rose-700 text-white hover:bg-rose-800", quiet: "text-slate-700 hover:bg-slate-100" };
  return <button {...props} className={`${common} ${styles[variant]} ${className}`}>{children}</button>;
}

export function Field({ label, hint, id, className = "", ...props }: React.InputHTMLAttributes<HTMLInputElement> & { label: string; hint?: string }) {
  const fieldId = id || props.name || label.toLowerCase().replace(/[^a-z0-9]+/g, "-");
  return <div className={className}><label htmlFor={fieldId} className="mb-1.5 block text-sm font-medium text-slate-800">{label}</label><input {...props} id={fieldId} className="min-h-10 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 placeholder:text-slate-400 focus:border-blue-600" />{hint && <p className="mt-1 text-xs text-slate-500">{hint}</p>}</div>;
}

export function StatusLabel({ value }: { value: string }) {
  const map: Record<string, { label: string; style: string }> = {
    pending: { label: "En attente", style: "bg-slate-100 text-slate-800" },
    running: { label: "En cours", style: "bg-blue-100 text-blue-900" },
    completed: { label: "Terminé", style: "bg-emerald-100 text-emerald-900" },
    error: { label: "Erreur", style: "bg-rose-100 text-rose-900" },
    found: { label: "Trouvé", style: "bg-emerald-100 text-emerald-900" },
    partial: { label: "Partiel", style: "bg-amber-100 text-amber-950" },
    not_found: { label: "Non trouvé", style: "bg-slate-100 text-slate-800" },
  };
  const item = map[value] || { label: value || "Non renseigné", style: "bg-slate-100 text-slate-800" };
  return <span className={`inline-flex rounded-full px-2.5 py-1 text-xs font-semibold ${item.style}`}>{item.label}</span>;
}

export function Loading({ label = "Chargement…" }: { label?: string }) {
  return <div className="py-10 text-center text-sm text-slate-600" role="status"><span className="mr-2 inline-block h-4 w-4 animate-spin rounded-full border-2 border-blue-600 border-r-transparent align-[-3px]" aria-hidden="true" />{label}</div>;
}

export function ErrorBlock({ message, retry }: { message: string; retry?: () => void }) {
  return <div className="space-y-3"><Notice tone="error">{message}</Notice>{retry && <Button variant="secondary" onClick={retry}>Réessayer</Button>}</div>;
}
