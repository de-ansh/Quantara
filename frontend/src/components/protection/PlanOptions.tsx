import { useState } from "react"
import { CheckCircle2 } from "lucide-react"
import Panel from "@/components/Panel"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Checkbox } from "@/components/ui/checkbox"
import { Table, TBody, Td, Th, THead, Tr } from "@/components/ui/table"
import { lakhs, type PlanOption, type PlanOptions as Options } from "@/hooks/useProtection"
import { cn } from "@/lib/utils"

const MAX_COMPARE = 4

function Option({ o, picked, onPick }: { o: PlanOption; picked: boolean; onPick: (on: boolean) => void }) {
    const [open, setOpen] = useState(false)
    return (
        <li className={cn("rounded-lg border p-3", o.recommended ? "border-primary/60 bg-primary/5" : "border-border")}>
            <div className="flex flex-wrap items-start justify-between gap-2">
                <div className="min-w-0">
                    <p className="flex flex-wrap items-center gap-2 text-sm font-medium text-foreground">{o.name}
                        {o.recommended && <Badge variant="info"><CheckCircle2 className="size-3" aria-hidden="true" />Recommended</Badge>}
                    </p>
                    <p className="text-xs text-muted-foreground">{o.structure}{o.note ? ` · ${o.note}` : ""}</p>
                </div>
                <p className="text-right text-sm tabular-nums">
                    <span className="font-semibold text-foreground">{lakhs(o.annual_premium)}</span><span className="text-muted-foreground"> a year</span>
                    <span className="block text-xs text-muted-foreground">{lakhs(o.monthly_premium)} a month · {lakhs(o.cover)} cover</span>
                </p>
            </div>
            <div className="mt-2 flex flex-wrap items-center gap-4 text-xs">
                <Button variant="link" size="xs" className="px-0" aria-expanded={open} onClick={() => setOpen(!open)}>{open ? "Hide details" : "Details"}</Button>
                <Checkbox checked={picked} onCheckedChange={onPick} label="Compare" className="text-xs text-muted-foreground" />
            </div>
            {open && (
                <dl className="mt-3 grid gap-3 text-xs sm:grid-cols-2">
                    <div><dt className="font-medium text-foreground">What you get</dt><dd><ul className="list-disc pl-4 text-muted-foreground">{o.features.map(f => <li key={f}>{f}</li>)}</ul></dd></div>
                    <div><dt className="font-medium text-foreground">Trade-offs</dt><dd><ul className="list-disc pl-4 text-muted-foreground">{o.trade_offs.map(f => <li key={f}>{f}</li>)}</ul></dd></div>
                    <div><dt className="font-medium text-foreground">Not covered</dt><dd><ul className="list-disc pl-4 text-muted-foreground">{o.exclusions.map(f => <li key={f}>{f}</li>)}</ul></dd></div>
                    <div className="space-y-1 text-muted-foreground">
                        <p><span className="font-medium text-foreground">Waiting period:</span> {o.waiting_period}</p>
                        <p><span className="font-medium text-foreground">Best for:</span> {o.best_for}</p>
                        <p><span className="font-medium text-foreground">Clarity of wording:</span> {o.clarity_score}/100</p>
                        <p><span className="font-medium text-foreground">Sold by:</span> {o.insurer}</p>
                    </div>
                </dl>
            )}
        </li>
    )
}

function Compare({ options, onClear }: { options: PlanOption[]; onClear: () => void }) {
    const best = options.reduce((a, b) => (b.clarity_score > a.clarity_score ? b : a))
    const rows: [string, (o: PlanOption) => React.ReactNode][] = [
        ["Cost a year", o => lakhs(o.annual_premium)], ["Cover", o => lakhs(o.cover)], ["Structure", o => o.structure],
        ["Waiting period", o => o.waiting_period], ["Clarity", o => `${o.clarity_score}/100`],
        ["What you get", o => o.features.join("; ")], ["Trade-offs", o => o.trade_offs.join("; ")], ["Not covered", o => o.exclusions.join("; ")],
    ]
    return (
        <Panel id="plan-compare" title="Compare" description={`${best.name} states its benefits and exclusions most plainly of these (clarity ${best.clarity_score}/100).`}
            action={<Button variant="outline" size="sm" onClick={onClear}>Clear</Button>}>
            <Table className="min-w-[560px] text-xs">
                <THead><tr><Th sticky className="w-28"><span className="sr-only">Plan</span></Th>{options.map(o => <Th key={o.id} className="text-sm text-foreground">{o.name}</Th>)}</tr></THead>
                <TBody>
                    {rows.map(([label, cell]) => (
                        <Tr key={label}>
                            <Td sticky rowHeader className="align-top font-medium text-muted-foreground">{label}</Td>
                            {options.map(o => <Td key={o.id} className="align-top text-foreground">{cell(o)}</Td>)}
                        </Tr>
                    ))}
                </TBody>
            </Table>
        </Panel>
    )
}

/** Four ways to buy each cover, priced for this household, the recommended one marked; any of them side by side. */
export default function PlanOptions({ data }: { data: Options }) {
    const [picked, setPicked] = useState<string[]>([])
    const all = data.types.flatMap(t => t.options)
    const compared = picked.map(id => all.find(o => o.id === id)!).filter(Boolean)
    const pick = (id: string, on: boolean) => setPicked(p => (on ? [...p, id].slice(-MAX_COMPARE) : p.filter(x => x !== id)))
    return (
        <div className="space-y-6">
            {compared.length >= 2 && <Compare options={compared} onClear={() => setPicked([])} />}
            {data.types.map(t => (
                <Panel key={t.type} id={`plans-${t.type}`} title={`${t.label} · ${lakhs(t.cover)}`} description={t.cover_rationale}>
                    <div className="space-y-3 px-4 pb-4">
                        <p className="text-sm text-foreground">{t.recommendation_reason}</p>
                        <ul className="space-y-2">{t.options.map(o => <Option key={o.id} o={o} picked={picked.includes(o.id)} onPick={on => pick(o.id, on)} />)}</ul>
                    </div>
                </Panel>
            ))}
            <p className="text-[11px] text-muted-foreground">{data.disclaimer} Tick up to {MAX_COMPARE} plans to compare them.</p>
        </div>
    )
}
