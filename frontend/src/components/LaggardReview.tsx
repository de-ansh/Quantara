import { Link } from "react-router-dom"
import Panel, { PanelMessage, PanelSkeleton } from "@/components/Panel"
import { useLaggards, type Laggard } from "@/hooks/usePortfolios"
import { fundName } from "@/lib/format"
import { money, pct, tone } from "@/lib/money"
import { cn } from "@/lib/utils"

const period = (g: Laggard) => g.years === 1 ? "1 year" : `${g.years} years`

/** On the Portfolios page: what you hold that trails its peers, furthest behind first, with the gain or loss a sale
 *  would book. */
export default function LaggardReview() {
    const { data, isLoading, isError } = useLaggards()
    const laggards = data?.laggards ?? [], unchecked = data?.unchecked ?? []
    return (
        <Panel id="laggards" title="Lagging their peers"
            description="Stocks against their sector over the last year, funds against their category over 3 years (else 1), across every portfolio.">
            {isLoading ? <PanelSkeleton rows={4} />
                : isError || !data ? <PanelMessage alert>Couldn't check your holdings against their peers.</PanelMessage>
                : (
                    <div className="p-4 space-y-4">
                        <p className="text-sm">
                            {laggards.length ? `${laggards.length} of ${laggards.length + data.keeping_up} holdings checked trail their peers.`
                                : data.keeping_up ? `All ${data.keeping_up} holdings checked keep up with their peers.` : "Nothing could be checked yet."}
                        </p>
                        {laggards.length > 0 && (
                            <div className="overflow-x-auto">
                                <table className="w-full text-sm">
                                    <thead>
                                        <tr className="text-xs text-muted-foreground">
                                            <th scope="col" className="py-1 pr-4 text-left font-medium">Holding</th>
                                            <th scope="col" className="py-1 pr-4 text-right font-medium">Behind</th>
                                            <th scope="col" className="hidden sm:table-cell py-1 pr-4 text-right font-medium">Value</th>
                                            <th scope="col" className="py-1 text-right font-medium">Gain or loss</th>
                                        </tr>
                                    </thead>
                                    <tbody className="divide-y divide-border">
                                        {laggards.map(g => (
                                            <tr key={g.code}>
                                                <td className="py-1.5 pr-4">
                                                    {g.kind === "stock" ? <Link to={`/research/${g.code}`} className="hover:underline">{g.name}</Link> : fundName(g.name)}
                                                    <span className="block text-xs text-muted-foreground">
                                                        {period(g)}: {g.return_pct.toFixed(1)}% a year vs {g.peer_median.toFixed(1)}% for {g.peers}
                                                        {g.held_in.length > 0 && ` · in ${g.held_in.join(", ")}`}
                                                    </span>
                                                </td>
                                                <td className={cn("py-1.5 pr-4 text-right font-mono tabular-nums whitespace-nowrap", g.behind >= 10 && "text-q-risk-high")}>{g.behind.toFixed(1)} pts</td>
                                                <td className="hidden sm:table-cell py-1.5 pr-4 text-right font-mono tabular-nums whitespace-nowrap">{money(g.value, "INR")}</td>
                                                <td className={cn("py-1.5 text-right font-mono tabular-nums whitespace-nowrap", tone(g.gain))}>
                                                    {money(g.gain, "INR", true)} <span className="block sm:inline text-xs">{pct(g.gain_pct)}</span>
                                                </td>
                                            </tr>
                                        ))}
                                    </tbody>
                                </table>
                            </div>
                        )}
                        <div className="text-xs text-muted-foreground space-y-1">
                            {laggards.length > 0 && <p>Trailing for a while isn't a reason to sell on its own: open the stock and check its results and news first. Selling one at a loss can offset gains elsewhere, see <Link to="/tax" className="underline">Tax harvesting</Link>.</p>}
                            {unchecked.length > 0 && <p>Not judged (too few peers or too short a history): {unchecked.map(n => fundName(n)).join(", ")}.</p>}
                        </div>
                    </div>
                )}
        </Panel>
    )
}
