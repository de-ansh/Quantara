import { Link } from "react-router-dom"
import Panel, { PanelMessage, PanelSkeleton } from "@/components/Panel"
import { useDividends } from "@/hooks/usePortfolios"
import { shortDay } from "@/lib/format"
import { money } from "@/lib/money"

const yieldText = (v: number | null) => v == null ? "—" : `${v.toFixed(2)}%`

/** On the Portfolios page: what your stocks paid over the last 12 months at the shares you hold now, what's declared
 *  and coming, and which stocks pay nothing. */
export default function DividendIncome() {
    const { data, isLoading, isError } = useDividends()
    const totals = data?.totals ?? [], payers = data?.payers ?? [], upcoming = data?.upcoming ?? [], nonPayers = data?.non_payers ?? []
    return (
        <Panel id="dividends" title="Dividend income"
            description="What your stocks paid over the last 12 months, at the shares you hold now, across every portfolio.">
            {isLoading ? <PanelSkeleton rows={4} />
                : isError || !data ? <PanelMessage alert>Couldn't load dividends.</PanelMessage>
                : !totals.length ? <PanelMessage>No stocks with share counts yet.</PanelMessage>
                : (
                    <div className="p-4 space-y-4">
                        <div className="flex flex-wrap gap-8">
                            {totals.map(t => (
                                <div key={t.currency}>
                                    <p className="text-sm text-muted-foreground">{t.currency === "INR" ? "Indian stocks" : "US stocks"}, a year</p>
                                    <p className="text-2xl font-semibold font-mono tabular-nums">{money(t.income, t.currency)}</p>
                                    <p className="text-xs text-muted-foreground">{yieldText(t.yield_pct)} of today's value · {yieldText(t.yield_on_cost)} of what you paid</p>
                                </div>
                            ))}
                        </div>
                        {upcoming.length > 0 && (
                            <div className="space-y-1 pt-4 border-t border-border">
                                <h3 className="text-sm font-semibold text-foreground">Coming up</h3>
                                <ul className="space-y-1">
                                    {upcoming.map(u => (
                                        <li key={`${u.ticker}-${u.ex_date}`} className="text-sm flex justify-between gap-2">
                                            <span>{u.name} <span className="text-muted-foreground">· goes ex {shortDay(u.ex_date)} · {money(u.per_share, "INR")} a share</span></span>
                                            <span className="font-mono tabular-nums shrink-0">{money(u.amount, "INR")}</span>
                                        </li>
                                    ))}
                                </ul>
                                <p className="text-xs text-muted-foreground">Hold the shares at the start of the ex date to get paid.</p>
                            </div>
                        )}
                        {payers.length > 0 && (
                            <div className="overflow-x-auto pt-4 border-t border-border">
                                <table className="w-full text-sm">
                                    <thead>
                                        <tr className="text-xs text-muted-foreground">
                                            <th scope="col" className="py-1 pr-4 text-left font-medium">Stock</th>
                                            <th scope="col" className="hidden sm:table-cell py-1 pr-4 text-right font-medium">Per share</th>
                                            <th scope="col" className="py-1 pr-4 text-right font-medium">Yield</th>
                                            <th scope="col" className="py-1 text-right font-medium">A year</th>
                                        </tr>
                                    </thead>
                                    <tbody className="divide-y divide-border">
                                        {payers.map(p => (
                                            <tr key={p.ticker}>
                                                <td className="py-1.5 pr-4">
                                                    <Link to={`/research/${p.ticker}`} className="hover:underline">{p.name}</Link>
                                                    <span className="block text-xs text-muted-foreground">{p.payments === 1 ? "1 payment" : `${p.payments} payments`}, last ex {shortDay(p.last_ex_date)}</span>
                                                </td>
                                                <td className="hidden sm:table-cell py-1.5 pr-4 text-right font-mono tabular-nums whitespace-nowrap">{money(p.per_share, p.currency)}</td>
                                                <td className="py-1.5 pr-4 text-right font-mono tabular-nums">{yieldText(p.yield_pct)}</td>
                                                <td className="py-1.5 text-right font-mono tabular-nums whitespace-nowrap">{money(p.income, p.currency)}</td>
                                            </tr>
                                        ))}
                                    </tbody>
                                </table>
                            </div>
                        )}
                        <div className="text-xs text-muted-foreground space-y-1">
                            {nonPayers.length > 0 && <p>Paid nothing in the last 12 months: {nonPayers.join(", ")}.</p>}
                            {data.funds > 0 && <p>Your {data.funds === 1 ? "fund isn't" : `${data.funds} funds aren't`} counted: growth plans reinvest their dividends instead of paying them out.</p>}
                            <p>Past payouts at today's share count, so a stock bought recently shows income you may not have received.</p>
                        </div>
                    </div>
                )}
        </Panel>
    )
}
