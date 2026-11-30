import DayChange from "@/components/DayChange"
import { useMarketStatus } from "@/hooks/useMarketStatus"
import { changePct, indexLevel } from "@/lib/format"

function Row({ label, value, change, note }: { label: string; value: number | null | undefined; change?: number | null; note?: string }) {
    return (
        <li className="flex items-baseline justify-between gap-3 py-2">
            <span className="min-w-0">
                <span className="block text-sm text-foreground">{label}</span>
                {note && <span className="block text-[11px] text-muted-foreground">{note}</span>}
            </span>
            <span className="flex items-baseline gap-2 shrink-0">
                <span className="text-sm font-semibold tabular-nums text-foreground">{indexLevel(value)}</span>
                <span className="w-14 text-right"><DayChange pct={change ?? null} className="text-xs" /></span>
            </span>
        </li>
    )
}

const vixNote = (v: number | null | undefined) =>
    v === null || v === undefined ? undefined : v < 15 ? "Calm: small swings expected" : v < 22 ? "Normal swings expected" : "Nervous: big swings expected"

/** The benchmarks and volatility gauges, from the same snapshot as the header ticker. */
export default function MarketToday() {
    const { data, isError } = useMarketStatus()
    const india = data?.india_market
    const us = data?.us_market
    if (isError) return <p role="alert" className="text-sm text-muted-foreground">Market prices are unavailable right now.</p>
    return (
        <section aria-labelledby="market-today" className="rounded-xl border border-border/60 bg-card px-5 pt-4 pb-2">
            <div className="flex items-baseline justify-between">
                <h2 id="market-today" className="text-sm font-medium text-muted-foreground">Market today</h2>
                {india && <p className="text-xs text-muted-foreground">NSE is {india.status === "OPEN" ? "open" : "closed"}</p>}
            </div>
            <ul className="mt-1 divide-y divide-border/60">
                <Row label={india?.index_name ?? "NIFTY 50"} value={india?.index_value} change={changePct(india?.index_change)} />
                <Row label={india?.secondary_index_name ?? "SENSEX"} value={india?.secondary_index_value} change={changePct(india?.secondary_index_change)} />
                <Row label="India VIX (volatility)" value={india?.vix} note={vixNote(india?.vix)} />
                <Row label={us?.index_name ?? "S&P 500"} value={us?.index_value} change={changePct(us?.index_change)} />
                <Row label="US VIX (volatility)" value={data?.vix?.value} change={data?.vix?.change_percent} note={vixNote(data?.vix?.value)} />
            </ul>
        </section>
    )
}
