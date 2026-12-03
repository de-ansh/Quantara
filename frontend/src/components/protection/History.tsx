import { useState } from "react"
import { Download, Trash2 } from "lucide-react"
import Panel, { PanelMessage } from "@/components/Panel"
import { lakhs, useDeleteSnapshot, useSaveSnapshot, useSnapshots, type Snapshot, type Strategy } from "@/hooks/useProtection"

function csv(rows: Snapshot[]): string {
    const cell = (x: string | number) => (typeof x === "string" && /[",\n]/.test(x) ? `"${x.replaceAll('"', '""')}"` : String(x))
    const head = ["Name", "Saved on", "Score", "Rating", "Life gap", "Health gap", "Premium a year"]
    return [head, ...rows.map(r => [r.name, r.saved_on, r.score, r.rating, r.life_gap, r.health_gap, r.annual_premium])].map(r => r.map(cell).join(",")).join("\n")
}

/** Dated snapshots of the score, gaps and premium, to see the effect of buying cover over time. */
export default function History({ strategy }: { strategy: Strategy }) {
    const { data: snaps = [], isLoading } = useSnapshots()
    const save = useSaveSnapshot()
    const remove = useDeleteSnapshot()
    const [name, setName] = useState("")
    const today: Snapshot = {
        id: "now", name: "Today", saved_on: new Date().toISOString().slice(0, 10), score: strategy.score, rating: strategy.rating,
        life_gap: strategy.life.gap, health_gap: strategy.health.gap + (strategy.parents_health?.gap ?? 0), annual_premium: strategy.affordability.estimated_annual_premium,
    }
    const download = () => {
        const url = URL.createObjectURL(new Blob([csv([today, ...snaps])], { type: "text/csv" }))
        const a = Object.assign(document.createElement("a"), { href: url, download: `insurance-cover-history-${today.saved_on}.csv` })
        a.click()
        URL.revokeObjectURL(url)
    }
    return (
        <Panel id="history" title="History" description="Save a snapshot before and after you buy cover to see the gaps close."
            action={<button type="button" onClick={download} className="flex items-center gap-1.5 rounded-md border border-border px-3 py-1.5 text-sm hover:bg-muted"><Download className="size-4" aria-hidden="true" />CSV</button>}>
            <form className="flex flex-wrap items-end gap-2 px-4 pb-3" onSubmit={e => { e.preventDefault(); if (name.trim()) save.mutate(name.trim(), { onSuccess: () => setName("") }) }}>
                <label className="flex flex-1 flex-col gap-1 text-sm font-medium text-foreground">Snapshot name
                    <input value={name} onChange={e => setName(e.target.value)} maxLength={200} placeholder="e.g. Before buying term cover"
                        className="h-9 min-w-48 px-3 bg-background border border-border rounded-md text-sm font-normal outline-none focus:border-primary" />
                </label>
                <button type="submit" disabled={save.isPending || !name.trim()} className="h-9 rounded-md border border-border px-3 text-sm hover:bg-muted disabled:opacity-50">Save snapshot</button>
            </form>
            {isLoading ? <PanelMessage>Loading…</PanelMessage> : (
                <div className="overflow-x-auto px-4 pb-4">
                    <table className="w-full text-sm">
                        <thead>
                            <tr className="text-xs text-muted-foreground">
                                <th scope="col" className="py-1 pr-4 text-left font-medium">Snapshot</th>
                                <th scope="col" className="py-1 pr-4 text-right font-medium">Score</th>
                                <th scope="col" className="py-1 pr-4 text-right font-medium">Life gap</th>
                                <th scope="col" className="py-1 pr-4 text-right font-medium">Health gap</th>
                                <th scope="col" className="py-1 pr-2 text-right font-medium">Premium a year</th>
                                <th scope="col"><span className="sr-only">Delete</span></th>
                            </tr>
                        </thead>
                        <tbody className="divide-y divide-border">
                            {[today, ...snaps].map(s => (
                                <tr key={s.id}>
                                    <td className="py-1.5 pr-4"><span className="font-medium text-foreground">{s.name}</span><span className="block text-xs text-muted-foreground">{s.saved_on}</span></td>
                                    <td className="py-1.5 pr-4 text-right tabular-nums">{s.score} <span className="text-xs text-muted-foreground">{s.rating}</span></td>
                                    <td className="py-1.5 pr-4 text-right tabular-nums">{s.life_gap ? lakhs(s.life_gap) : "—"}</td>
                                    <td className="py-1.5 pr-4 text-right tabular-nums">{s.health_gap ? lakhs(s.health_gap) : "—"}</td>
                                    <td className="py-1.5 pr-2 text-right tabular-nums">{lakhs(s.annual_premium)}</td>
                                    <td className="py-1.5 text-right">{s.id !== "now" &&
                                        <button type="button" aria-label={`Delete ${s.name}`} onClick={() => remove.mutate(s.id)} className="rounded p-1 text-muted-foreground hover:bg-muted"><Trash2 className="size-4" /></button>}</td>
                                </tr>
                            ))}
                        </tbody>
                    </table>
                </div>
            )}
        </Panel>
    )
}
