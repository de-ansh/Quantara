import { Link } from "react-router-dom"
import { ArrowDownRight, ArrowUpRight } from "lucide-react"
import { PanelMessage, PanelSkeleton } from "@/components/Panel"
import { usePortfolioUpdates } from "@/hooks/usePortfolios"
import { dayPct, money, pct, sumTotals, tone } from "@/lib/money"
import { cn } from "@/lib/utils"

/** The dashboard's headline: what all your portfolios are worth now, today's move and the gain so far. */
export default function NetWorth() {
    const { data: portfolios, isLoading, isError } = usePortfolioUpdates()
    const totals = sumTotals((portfolios ?? []).map(p => p.performance.totals))
        .sort((a, b) => (a.currency === "INR" ? -1 : b.currency === "INR" ? 1 : 0))
    const [main, ...others] = totals
    const inr = (p: NonNullable<typeof portfolios>[number]) => p.performance.totals.find(t => t.currency === "INR")?.market_value ?? 0
    const split = (portfolios ?? []).filter(p => inr(p) > 0).map(p => ({
        id: p.portfolio_id, name: p.name, value: inr(p), share: main?.currency === "INR" && main.market_value ? inr(p) / main.market_value * 100 : 0,
    })).sort((a, b) => b.value - a.value)
    return (
        <section aria-labelledby="net-worth" className="rounded-xl border border-border/60 bg-card p-5 flex flex-col gap-5">
            <div className="flex items-baseline justify-between gap-2">
                <h2 id="net-worth" className="text-sm font-medium text-muted-foreground">
                    Your money{portfolios && portfolios.length > 1 ? ` · ${portfolios.length} portfolios` : ""}
                </h2>
                <Link to="/portfolios" className="text-xs font-medium text-primary hover:underline">All portfolios</Link>
            </div>
            {isLoading ? <PanelSkeleton rows={2} />
                : isError ? <PanelMessage alert>Couldn't load your portfolios.</PanelMessage>
                : !main ? (
                    <p className="text-sm text-muted-foreground">
                        Nothing valued yet. <Link to="/portfolios" className="font-medium text-primary hover:underline">Add a portfolio</Link> with share counts to see what it's worth.
                    </p>
                ) : (
                    <div className="space-y-4">
                        <p className="text-4xl font-semibold tracking-tight tabular-nums text-foreground">{money(main.market_value, main.currency)}</p>
                        <dl className="flex flex-wrap gap-x-8 gap-y-3 text-sm">
                            <div>
                                <dt className="text-xs text-muted-foreground">Today</dt>
                                <dd className={cn("flex items-center gap-1 font-medium tabular-nums", tone(main.day_change))}>
                                    {main.day_change > 0 ? <ArrowUpRight className="size-4" aria-hidden="true" />
                                        : main.day_change < 0 ? <ArrowDownRight className="size-4" aria-hidden="true" /> : null}
                                    {money(main.day_change, main.currency, true)} ({pct(dayPct(main.market_value, main.day_change))})
                                </dd>
                            </div>
                            <div>
                                <dt className="text-xs text-muted-foreground">Gain or loss so far</dt>
                                <dd className={cn("font-medium tabular-nums", tone(main.unrealized_pnl))}>
                                    {money(main.unrealized_pnl, main.currency, true)} ({pct(main.unrealized_pnl_pct)})
                                </dd>
                            </div>
                            <div>
                                <dt className="text-xs text-muted-foreground">Invested</dt>
                                <dd className="font-medium tabular-nums text-foreground">{money(main.cost_value, main.currency)}</dd>
                            </div>
                        </dl>
                        {split.length > 1 && (
                            <ul aria-label="Split across portfolios" className="space-y-2 pt-4 border-t border-border/60">
                                {split.map(s => (
                                    <li key={s.id} className="text-sm">
                                        <div className="flex justify-between gap-3">
                                            <Link to={`/portfolios/${s.id}`} className="truncate text-foreground hover:text-primary">{s.name}</Link>
                                            <span className="shrink-0 tabular-nums text-muted-foreground">
                                                {money(s.value, "INR")} <span className="inline-block w-12 text-right">{s.share.toFixed(0)}%</span>
                                            </span>
                                        </div>
                                        <div className="mt-1 h-1 rounded-full bg-muted" aria-hidden="true">
                                            <div className="h-1 rounded-full bg-primary/70" style={{ width: `${s.share}%` }} />
                                        </div>
                                    </li>
                                ))}
                            </ul>
                        )}
                        {others.map(t => (
                            <p key={t.currency} className="text-sm text-muted-foreground tabular-nums">
                                Plus {money(t.market_value, t.currency)} in US stocks,{" "}
                                <span className={tone(t.day_change)}>{money(t.day_change, t.currency, true)}</span> today
                            </p>
                        ))}
                    </div>
                )}
        </section>
    )
}
