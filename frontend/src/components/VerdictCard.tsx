import { useQuery } from "@tanstack/react-query"
import apiClient from "@/lib/api"
import { cn } from "@/lib/utils"
import { dataCallLabel } from "@/lib/verdict"

interface Verdict {
    verdict: "Buy" | "Hold" | "Avoid" | "Unrated"
    final_score: number | null
    reasons: string[]
    missing: string[]
    user_risk_level: string
    basis?: "ai" | "data"
    pros?: string[]
    cons?: string[]
}

const TONE: Record<Verdict["verdict"], string> = {
    Buy: "text-q-risk-low border-q-risk-low/40 bg-q-risk-low/10",
    Hold: "text-q-warning border-q-warning/40 bg-q-warning/10",
    Avoid: "text-q-risk-high border-q-risk-high/40 bg-q-risk-high/10",
    Unrated: "text-muted-foreground border-border bg-muted/30",
}
// Not red: it isn't a warning that the price will fall
const WEAK_TONE = "text-muted-foreground border-border bg-muted/40"

/** Buy / Hold / Avoid for the viewer's risk profile, with pros and cons; `version` refetches once research or risk lands. */
export default function VerdictCard({ ticker, version }: { ticker: string; version?: string | number | null }) {
    const { data, isLoading } = useQuery({
        queryKey: ["verdict", ticker, version],
        queryFn: async () => (await apiClient.get<Verdict>(`/recommendations/${ticker}/verdict`)).data,
    })
    // Unknown values (an older or failing API) fall back to Unrated instead of crashing the page
    const verdict = data?.verdict && data.verdict in TONE ? data.verdict : "Unrated"
    const fromData = data?.basis === "data"
    const weakNumbers = fromData && verdict === "Avoid"

    return (
        <section aria-label="Verdict" className="rounded-xl border border-border/60 bg-card p-4">
            <div className="flex items-center justify-between gap-3">
                <h2 className="text-sm font-semibold text-foreground">
                    Verdict{data?.user_risk_level ? ` for a ${data.user_risk_level.toLowerCase()} investor` : ""}
                </h2>
                {data?.final_score != null && (
                    <span className="text-xs text-muted-foreground" title="Overall score behind the verdict">Score <span className="tabular-nums">{data.final_score}/100</span></span>
                )}
            </div>
            <div className={cn("mt-2 inline-block rounded-md border px-3 py-1 text-lg font-semibold", weakNumbers ? WEAK_TONE : TONE[verdict])}>
                {isLoading ? "…" : fromData ? dataCallLabel(verdict) : verdict}
            </div>
            {data && verdict !== "Unrated" && (
                <p className="mt-1 text-xs text-muted-foreground">
                    {fromData ? "From the stock's numbers. The AI verdict replaces this once research is generated." : "From AI research, risk and signals."}
                </p>
            )}
            {weakNumbers && (
                <p className="mt-1 text-[11px] text-muted-foreground">
                    Its returns, profits or debt look weak. In a 2023–25 backtest, stocks like this did no worse than
                    the typical stock, so this describes the numbers and is not a call to sell.
                </p>
            )}
            {data && verdict === "Unrated" && (
                <p className="mt-2 text-xs text-muted-foreground">Not enough data on this stock yet to make a call.</p>
            )}
            {data?.reasons?.length ? (
                <ul className="mt-3 space-y-0.5 text-sm text-muted-foreground list-disc pl-4">
                    {data.reasons.map(r => <li key={r}>{r}</li>)}
                </ul>
            ) : null}
            {(data?.pros?.length || data?.cons?.length) ? (
                <div className="mt-4 grid grid-cols-1 sm:grid-cols-2 gap-4 text-sm">
                    <div>
                        <h3 className="font-medium text-foreground">Pros</h3>
                        {data.pros?.length ? (
                            <ul className="mt-1 space-y-0.5 list-disc pl-4 text-muted-foreground">{data.pros.map(p => <li key={p}>{p}</li>)}</ul>
                        ) : <p className="mt-1 text-muted-foreground">None stand out.</p>}
                    </div>
                    <div>
                        <h3 className="font-medium text-foreground">Cons</h3>
                        {data.cons?.length ? (
                            <ul className="mt-1 space-y-0.5 list-disc pl-4 text-muted-foreground">{data.cons.map(c => <li key={c}>{c}</li>)}</ul>
                        ) : <p className="mt-1 text-muted-foreground">None stand out.</p>}
                    </div>
                </div>
            ) : null}
        </section>
    )
}
