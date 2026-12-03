import Panel from "@/components/Panel"
import type { MeasureValue, PlanOptions } from "@/hooks/useProtection"
import { cn } from "@/lib/utils"

const MEASURES: Record<string, { label: string; show: (v: number) => string }> = {
    claimValuePaid: { label: "claim value paid", show: v => `${v.toFixed(1)}%` },
    claimsPaid: { label: "claims paid", show: v => `${v.toFixed(1)}%` },
    paidWithin30Days: { label: "paid within 30 days", show: v => `${v.toFixed(1)}%` },
    claimsRejected: { label: "claims rejected", show: v => `${v.toFixed(1)}%` },
    complaints: { label: "complaints per 10,000 policies", show: v => v.toFixed(1) },
    solvency: { label: "solvency ratio", show: v => v.toFixed(2) },
    offices: { label: "offices", show: v => v.toLocaleString("en-IN") },
}
const ADJUSTMENTS: Record<string, string> = {
    largeCover: "your cover runs past ₹1 Cr, so the share of claim value paid counts more (big claims are the ones most often refused)",
    parents: "you cover parents, so rejected claims count more",
    conditions: "you have health conditions, so rejected claims count more",
    smallerCity: "outside a metro, nearby offices count",
}

const measure = (m: MeasureValue) => `${MEASURES[m.id]?.show(m.value) ?? m.value} ${MEASURES[m.id]?.label ?? m.id}`

function Ranking({ rows, figures }: { rows: { insurer: string; rank: number; score: number; strengths: MeasureValue[]; watch_out: MeasureValue | null }[]; figures: (i: number) => string }) {
    return (
        <ol className="divide-y divide-border/60 px-4 pb-2">
            {rows.map((r, i) => (
                <li key={r.insurer} className="flex gap-3 py-2.5 text-sm">
                    <span className="w-6 shrink-0 tabular-nums text-muted-foreground">{r.rank}</span>
                    <div className="min-w-0 flex-1">
                        <p className="flex justify-between gap-3 font-medium text-foreground">{r.insurer}
                            <span className={cn("tabular-nums", r.score >= 75 ? "text-q-risk-low" : r.score < 50 ? "text-q-risk-high" : "text-foreground")}>{r.score}</span></p>
                        <p className="text-xs text-muted-foreground">{figures(i)}</p>
                        {r.strengths.length > 0 && <p className="text-xs text-q-risk-low">Strong: {r.strengths.map(measure).join(", ")}</p>}
                        {r.watch_out && <p className="text-xs text-q-risk-high">Watch out: {measure(r.watch_out)}</p>}
                    </div>
                </li>
            ))}
        </ol>
    )
}

/** Insurers ranked on their official IRDAI claim and service records, weighted for this household. */
export default function InsurerRanking({ data }: { data: PlanOptions["insurers"] }) {
    const why = data.adjustments.map(a => ADJUSTMENTS[a]).filter(Boolean)
    const basis = `Scored 0-100 on ${data.source.three_year_period} records, ${data.source.publisher}${why.length ? `; for you, ${why.join("; ")}` : ""}.`
    return (
        <div className="space-y-6">
            <Panel id="insurers-life" title="Life insurers" description={basis}>
                <Ranking rows={data.life} figures={i => {
                    const r = data.life[i]
                    return `${r.three_year.paid_by_amount_pct.toFixed(1)}% of claim value paid, ${r.three_year.settled_within30_days_pct.toFixed(0)}% within 30 days · ${r.claims_handled.toLocaleString("en-IN")} claims in ${data.source.period}`
                }} />
            </Panel>
            <Panel id="insurers-health" title="Standalone health insurers" description="Ranked the same way, on claims paid and rejected, complaints and solvency.">
                <Ranking rows={data.health} figures={i => {
                    const r = data.health[i]
                    return `${r.three_year.paid_pct.toFixed(1)}% of claims paid, ${r.three_year.repudiated_pct.toFixed(1)}% rejected · claims ratio ${r.incurred_claims_ratio_pct.toFixed(0)}%`
                }} />
            </Panel>
            <Panel id="insurers-general" title="General insurers selling health" description="Not ranked: IRDAI publishes no insurer-wise health claim settlement figures for them. A claims ratio over 100% means paying out more than they earn; solvency below 1.5 is under IRDAI's minimum.">
                <div className="overflow-x-auto px-4 pb-4">
                    <table className="w-full text-sm">
                        <thead>
                            <tr className="text-xs text-muted-foreground">
                                <th scope="col" className="py-1 pr-4 text-left font-medium">Insurer</th>
                                <th scope="col" className="py-1 pr-4 text-right font-medium">Retail health premium</th>
                                <th scope="col" className="py-1 pr-4 text-right font-medium">Claims ratio (3y)</th>
                                <th scope="col" className="py-1 text-right font-medium">Solvency</th>
                            </tr>
                        </thead>
                        <tbody className="divide-y divide-border">
                            {data.general_health.map(g => (
                                <tr key={g.insurer}>
                                    <td className="py-1.5 pr-4">{g.insurer}{g.government_owned && <span className="text-xs text-muted-foreground"> · government</span>}</td>
                                    <td className="py-1.5 pr-4 text-right tabular-nums">₹{g.retail_health_premium_cr.toLocaleString("en-IN")} Cr</td>
                                    <td className="py-1.5 pr-4 text-right tabular-nums">{g.retail_claims_ratio_pct3y.toFixed(1)}%</td>
                                    <td className={cn("py-1.5 text-right tabular-nums", g.solvency_ratio < 1.5 && "text-q-risk-high")}>{g.solvency_ratio.toFixed(2)}</td>
                                </tr>
                            ))}
                        </tbody>
                    </table>
                </div>
            </Panel>
            <p className="text-[11px] text-muted-foreground">Source: <a href={data.source.url} target="_blank" rel="noreferrer" className="underline">{data.source.documents}</a>.</p>
        </div>
    )
}
