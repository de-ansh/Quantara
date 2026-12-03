import Panel from "@/components/Panel"
import { Badge } from "@/components/ui/badge"
import { Change } from "@/components/ui/data"
import { Notice } from "@/components/ui/feedback"
import { useMarketStatus } from "@/hooks/useMarketStatus"
import { changePct, indexLevel } from "@/lib/format"

function Row({ label, value, change, note }: { label: string; value: number | null | undefined; change?: number | null; note?: string }) {
    return (
        <li className="flex items-baseline justify-between gap-3 px-4 py-2">
            <span className="min-w-0">
                <span className="block text-sm text-foreground">{label}</span>
                {note && <span className="block text-xs text-muted-foreground">{note}</span>}
            </span>
            <span className="flex shrink-0 items-baseline gap-3">
                <span className="text-sm font-semibold tabular-nums text-foreground">{indexLevel(value)}</span>
                <span className="w-16 text-right text-xs">{change != null && <Change value={change} />}</span>
            </span>
        </li>
    )
}

const vixNote = (v: number | null | undefined) =>
    v === null || v === undefined ? undefined : v < 15 ? "Calm: small swings expected" : v < 22 ? "Normal swings expected" : "Nervous: big swings expected"

/** The benchmarks and volatility gauges. */
export default function MarketToday() {
    const { data, isError } = useMarketStatus()
    const india = data?.india_market
    const us = data?.us_market
    return (
        <Panel id="market-today" title="Market today" className="h-full"
            action={india && <Badge variant={india.status === "OPEN" ? "positive" : "neutral"} dot>NSE {india.status === "OPEN" ? "open" : "closed"}</Badge>}>
            {isError ? <div className="p-4"><Notice tone="warning">Market prices are unavailable right now.</Notice></div> : (
                <ul className="divide-y divide-border/70 pb-2">
                    <Row label={india?.index_name ?? "NIFTY 50"} value={india?.index_value} change={changePct(india?.index_change)} />
                    <Row label={india?.secondary_index_name ?? "SENSEX"} value={india?.secondary_index_value} change={changePct(india?.secondary_index_change)} />
                    <Row label="India VIX" value={india?.vix} note={vixNote(india?.vix)} />
                    <Row label={us?.index_name ?? "S&P 500"} value={us?.index_value} change={changePct(us?.index_change)} />
                    <Row label="US VIX" value={data?.vix?.value} change={data?.vix?.change_percent} note={vixNote(data?.vix?.value)} />
                </ul>
            )}
        </Panel>
    )
}
