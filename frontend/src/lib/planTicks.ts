/** Monthly-plan ticks: a per-device convenience for this month only (the plan itself comes from the server). */
export const DONE_KEY = `quantara-plan-done-${new Date().toISOString().slice(0, 7)}`

export function loadDone(): string[] {
    try { return JSON.parse(localStorage.getItem(DONE_KEY) ?? "[]") } catch { return [] }
}

export const stepKey = (s: { action: string; code: string }) => `${s.action}:${s.code}`
