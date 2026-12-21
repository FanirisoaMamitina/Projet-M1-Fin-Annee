export function display(value: unknown): string {
  if (value === null || value === undefined || value === "") return "Non renseigné";
  if (typeof value === "string" || typeof value === "number") return String(value);
  if (typeof value === "boolean") return value ? "Oui" : "Non";
  if (Array.isArray(value)) return value.map(display).join(" · ");
  if (typeof value === "object") {
    const item = value as Record<string, unknown>;
    for (const key of ["name", "title", "skill", "degree", "institution", "role", "company", "text", "value"]) {
      if (item[key] !== undefined && item[key] !== null) return display(item[key]);
    }
    return Object.entries(item).map(([key, val]) => `${key}: ${display(val)}`).join(" · ");
  }
  return String(value);
}

export function dateLabel(value?: string | null): string {
  if (!value) return "";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return new Intl.DateTimeFormat("fr-FR", { dateStyle: "medium", timeStyle: "short" }).format(date);
}
