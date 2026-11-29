import { Link } from "react-router-dom"
import AdviceNotice from "@/components/AdviceNotice"
import Panel, { PanelMessage, PanelSkeleton } from "@/components/Panel"
import { useSipPlan } from "@/hooks/usePortfolios"
import { WHERE, fundName } from "@/lib/format"
import { money } from "@/lib/money"

/** Under the Retirement calculator: where its monthly SIP goes, by your target mix and into the funds you hold. */
export default function RetirementSip({ monthly, years }: { monthly: number; years: number }) {
    const { data, isLoading, isError } = useSipPlan(monthly, years)
    const classes = Array.isArray(data?.classes) ? data.classes : []
    return (
        <Panel id="retirement-sip" title="Where to put the SIP"
            description={data?.basis ? `${money(monthly, "INR")} a month, aimed at ${data.basis}.` : undefined}>
            {isLoading ? <PanelSkeleton rows={3} />
                : isError || !classes.length ? <PanelMessage alert>Couldn't work out where the SIP should go.</PanelMessage>
                : (
                    <div className="p-4 space-y-4">
                        <ul className="space-y-3">
                            {classes.map(c => (
                                <li key={c.asset_class} className="text-sm">
                                    <p className="flex justify-between gap-2">
                                        <span className="capitalize text-foreground font-medium">{c.asset_class} <span className="text-muted-foreground font-normal">· target {c.target_pct}%</span></span>
                                        <span className="font-mono tabular-nums">{money(c.amount, "INR")}</span>
                                    </p>
                                    <p className="mt-0.5 text-xs text-muted-foreground">
                                        {c.amount < 1 ? `Nothing this month: you already hold enough ${c.asset_class}.`
                                            : c.funds.length ? c.funds.map((f, i) => (
                                                <span key={f.scheme_code}>{i > 0 && " · "}{fundName(f.name)}: <span className="font-mono tabular-nums">{money(f.amount, "INR")}</span></span>
                                            ))
                                            : `None of your funds is in ${c.asset_class} yet: ${WHERE[c.asset_class as keyof typeof WHERE] ?? "a fund in this class"}.`}
                                    </p>
                                </li>
                            ))}
                        </ul>
                        <p className="text-xs text-muted-foreground border-t border-border pt-3">
                            Classes below your target get this month's money first, so the split changes as your holdings grow.
                            Change the target in any portfolio's <Link to="/portfolios" className="underline hover:text-foreground">balance check</Link>.
                        </p>
                        <AdviceNotice />
                    </div>
                )}
        </Panel>
    )
}
