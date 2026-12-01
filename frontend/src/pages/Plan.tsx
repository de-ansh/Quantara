import { useState } from "react"
import { Link } from "react-router-dom"
import AdviceNotice from "@/components/AdviceNotice"
import PageHeader from "@/components/PageHeader"
import Panel, { PanelMessage, PanelSkeleton } from "@/components/Panel"
import { useActionPlan, type PlanStep } from "@/hooks/usePortfolios"
import { fundName } from "@/lib/format"
import { money } from "@/lib/money"
import { cn } from "@/lib/utils"

const MONTH = new Date().toLocaleDateString("en-IN", { month: "long", year: "numeric" })
const DONE_KEY = `quantara-plan-done-${new Date().toISOString().slice(0, 7)}`

// Ticks are a per-device convenience for this month only; the plan itself comes from the server
function loadDone(): string[] {
    try { return JSON.parse(localStorage.getItem(DONE_KEY) ?? "[]") } catch { return [] }
}

const SECTIONS = [
    { action: "buy", title: "Buy", empty: "Nothing to buy: enter what you invest this month above." },
    { action: "sell", title: "Sell", empty: "Nothing to sell: no company is over your limit." },
    { action: "review", title: "Look again", empty: "Nothing to look at again: everything keeps up with its peers." },
] as const

function Step({ s, done, onToggle }: { s: PlanStep; done: boolean; onToggle: () => void }) {
    const id = `step-${s.action}-${s.code}`
    const name = s.kind === "fund" ? fundName(s.name) : s.name
    return (
        <li className="flex items-start gap-3 py-2.5">
            <input id={id} type="checkbox" checked={done} onChange={onToggle} className="mt-1 size-4 accent-primary" />
            <label htmlFor={id} className={cn("min-w-0 flex-1 text-sm", done && "text-muted-foreground line-through")}>
                <span className="flex justify-between gap-3">
                    <span className="font-medium text-foreground">
                        {s.kind === "stock" ? <Link to={`/research/${s.code}`} className="hover:underline">{name}</Link> : name}
                    </span>
                    {s.amount != null && <span className="shrink-0 tabular-nums font-medium">{money(s.amount, "INR")}</span>}
                </span>
                <span className="block text-xs text-muted-foreground">
                    {s.why}{s.where.length ? ` · in ${s.where.join(", ")}` : s.action === "buy" ? " · new" : ""}
                </span>
            </label>
        </li>
    )
}

/** This month's checklist: what to buy with the SIP, what to trim, what to look at again. You place the orders. */
export default function Plan() {
    const [draft, setDraft] = useState("")
    const [monthly, setMonthly] = useState<number | undefined>()
    const [done, setDone] = useState<string[]>(loadDone)
    const { data, isLoading, isError } = useActionPlan(monthly)
    const steps = data?.steps ?? []
    const toggle = (key: string) => setDone(d => {
        const next = d.includes(key) ? d.filter(k => k !== key) : [...d, key]
        try { localStorage.setItem(DONE_KEY, JSON.stringify(next)) } catch { /* private window: ticks just don't persist */ }
        return next
    })

    return (
        <div className="p-4 md:p-6 space-y-6 max-w-4xl mx-auto">
            <PageHeader title="Monthly plan" description={`What to do in ${MONTH}, across every portfolio. Quantara doesn't place orders: tick each one off as you do it in Kite, Coin or Groww. It also arrives on Slack at the start of each month.`} />
            <form className="flex flex-wrap items-end gap-2" onSubmit={e => { e.preventDefault(); const n = Number(draft); setMonthly(n > 0 ? n : undefined) }}>
                <label className="flex flex-col gap-1 text-sm font-medium text-foreground">
                    Investing this month (₹)
                    <input type="number" inputMode="numeric" min={1} value={draft} onChange={e => setDraft(e.target.value)}
                        placeholder={data?.monthly ? String(data.monthly) : "e.g. 20000"}
                        className="h-9 w-48 px-3 bg-background border border-border rounded-md text-sm font-normal tabular-nums outline-none focus:border-primary" />
                </label>
                <button type="submit" className="h-9 rounded-md border border-border px-3 text-sm hover:bg-muted">Update plan</button>
                {!data?.monthly && !monthly && (
                    <p className="w-full text-xs text-muted-foreground">
                        Or save it once in <Link to="/calculators" className="underline">Calculators, Retirement</Link> and the plan (and the Slack message) uses it every month.
                    </p>
                )}
            </form>
            {isLoading ? <Panel id="plan" title="This month"><PanelSkeleton rows={5} /></Panel>
                : isError || !data ? <Panel id="plan" title="This month"><PanelMessage alert>Couldn't work out this month's plan.</PanelMessage></Panel>
                : SECTIONS.map(sec => {
                    const rows = steps.filter(s => s.action === sec.action)
                    const total = rows.reduce((t, s) => t + (s.amount ?? 0), 0)
                    return (
                        <Panel key={sec.action} id={`plan-${sec.action}`} title={sec.title}
                            description={sec.action === "buy" && data.monthly ? `${money(data.monthly, "INR")} SIP, aimed at ${data.basis}.`
                                : sec.action === "review" && data.review_count > rows.length ? `The ${rows.length} most pressing of ${data.review_count}: rated Avoid and behind their peers first. The rest are in the balance check and laggards on the Portfolios page.`
                                : undefined}
                            action={total > 0 ? <span className="text-sm tabular-nums text-muted-foreground">{money(total, "INR")}</span> : undefined}>
                            {rows.length ? (
                                <ul className="px-4 pb-2 divide-y divide-border/60">
                                    {rows.map(s => {
                                        const key = `${s.action}:${s.code}`
                                        return <Step key={key} s={s} done={done.includes(key)} onToggle={() => toggle(key)} />
                                    })}
                                </ul>
                            ) : <PanelMessage>{sec.empty}</PanelMessage>}
                        </Panel>
                    )
                })}
            <AdviceNotice />
        </div>
    )
}
