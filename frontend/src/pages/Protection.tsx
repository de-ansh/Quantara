import { useState } from "react"
import { useSearchParams } from "react-router-dom"
import { AlertTriangle, CheckCircle2, Info, ShieldAlert } from "lucide-react"
import PageHeader from "@/components/PageHeader"
import Panel, { PanelMessage, PanelSkeleton } from "@/components/Panel"
import Calculators from "@/components/protection/Calculators"
import FamilyPlan from "@/components/protection/FamilyPlan"
import History from "@/components/protection/History"
import InsurerRanking from "@/components/protection/InsurerRanking"
import PlanOptions from "@/components/protection/PlanOptions"
import PolicyCheck from "@/components/protection/PolicyCheck"
import ProtectionForm from "@/components/protection/ProtectionForm"
import WrittenPlan from "@/components/protection/WrittenPlan"
import { lakhs, startingProfile, useFamilyPlan, usePlanOptions, useProtection, useSaveProtection, type Insight, type Strategy } from "@/hooks/useProtection"
import { cn } from "@/lib/utils"

const SEVERITY = {
    critical: { icon: ShieldAlert, className: "text-q-risk-high", label: "Urgent" },
    warning: { icon: AlertTriangle, className: "text-foreground", label: "Worth fixing" },
    info: { icon: Info, className: "text-muted-foreground", label: "Good to know" },
} as const

function Score({ s }: { s: Strategy }) {
    const a = s.affordability
    const gaps = [s.life.gap, s.health.gap, s.parents_health?.gap ?? 0, s.critical_illness.gap, s.personal_accident.gap].filter(g => g > 0).length
    return (
        <div className="flex flex-wrap items-center gap-x-8 gap-y-3 px-4 pb-4 pt-2">
            <p className="flex items-baseline gap-2">
                <span className={cn("text-4xl font-semibold tabular-nums", s.score >= 65 ? "text-q-risk-low" : s.score < 40 ? "text-q-risk-high" : "text-foreground")}>{s.score}</span>
                <span className="text-sm text-muted-foreground">/ 100 · {s.rating}</span>
            </p>
            <p className="max-w-xl text-sm text-muted-foreground">
                {gaps === 0 ? "Your cover meets what your household needs."
                    : <>{gaps} gap{gaps === 1 ? "" : "s"} to close. The recommended life and health plans cost about <span className="font-medium text-foreground">{lakhs(a.estimated_annual_premium)} a year</span>
                        {a.premium_budget > 0 && <>, against a budget of {lakhs(a.premium_budget)} (10% of income)</>}.</>}
                {(a.tax.health_saving > 0 || a.tax.life_saving_up_to > 0) && <> Under the old tax regime they'd save about {lakhs(a.tax.health_saving + a.tax.life_saving_up_to)} in tax ({a.tax.year}); the new regime gives no deduction.</>}
            </p>
        </div>
    )
}

function CoverTable({ s }: { s: Strategy }) {
    const rows = [
        { name: "Term life", need: s.life.total_need, held: s.life.existing, gap: s.life.gap, cost: s.picks.term_premium,
          note: `Income replacement ${lakhs(s.life.human_life_value)}, loans ${lakhs(s.life.liabilities)}, education ${lakhs(s.life.education_corpus)}${s.life.savings ? `, less ${lakhs(s.life.savings)} of savings` : ""}` },
        { name: "Family health", need: s.health.recommended_cover, held: s.health.existing, gap: s.health.gap, cost: s.picks.health_premium, note: s.health.notes.join(" ") },
        ...(s.parents_health ? [{ name: "Parents' health", need: s.parents_health.recommended_cover, held: s.parents_health.existing, gap: s.parents_health.gap,
            cost: s.parents_health.estimated_annual_premium, note: `Their own senior policy, priced at age ${s.parents_health.eldest_age}` }] : []),
        { name: "Critical illness", need: s.critical_illness.recommended, held: s.critical_illness.existing, gap: s.critical_illness.gap, cost: null, note: "A lump sum if a serious illness stops you working: about 3 years of income" },
        { name: "Accident & disability", need: s.personal_accident.recommended, held: s.personal_accident.existing, gap: s.personal_accident.gap, cost: null, note: "A lump sum if an accident stops you working: about 5 years of income" },
    ]
    const gap = (g: number) => g > 0 ? lakhs(g) : <span className="inline-flex items-center gap-1"><CheckCircle2 className="size-3.5" aria-hidden="true" />Covered</span>
    return (
        <div className="px-4 pb-4">
            <ul className="divide-y divide-border sm:hidden">
                {rows.map(r => (
                    <li key={r.name} className="py-3 text-sm">
                        <p className="flex justify-between gap-3 font-medium text-foreground">{r.name}
                            <span className={cn("tabular-nums", r.gap > 0 ? "text-q-risk-high" : "text-q-risk-low")}>{gap(r.gap)}</span></p>
                        <dl className="mt-1 grid grid-cols-3 gap-2 text-xs text-muted-foreground">
                            <div><dt>Needed</dt><dd className="tabular-nums text-foreground">{lakhs(r.need)}</dd></div>
                            <div><dt>You have</dt><dd className="tabular-nums text-foreground">{r.held ? lakhs(r.held) : "—"}</dd></div>
                            <div><dt>Cost a year</dt><dd className="tabular-nums text-foreground">{r.gap > 0 && r.cost ? lakhs(r.cost) : "—"}</dd></div>
                        </dl>
                        {r.note && <p className="mt-1 text-xs text-muted-foreground">{r.note}</p>}
                    </li>
                ))}
            </ul>
            <table className="hidden w-full text-sm sm:table">
                <thead>
                    <tr className="text-xs text-muted-foreground">
                        <th scope="col" className="py-1 pr-4 text-left font-medium">Cover</th>
                        <th scope="col" className="py-1 pr-4 text-right font-medium">Needed</th>
                        <th scope="col" className="py-1 pr-4 text-right font-medium">You have</th>
                        <th scope="col" className="py-1 pr-4 text-right font-medium">Gap</th>
                        <th scope="col" className="py-1 text-right font-medium">Cost a year</th>
                    </tr>
                </thead>
                <tbody className="divide-y divide-border">
                    {rows.map(r => (
                        <tr key={r.name} className="align-top">
                            <td className="py-2 pr-4">
                                <span className="font-medium text-foreground">{r.name}</span>
                                {r.note && <span className="block max-w-md text-xs text-muted-foreground">{r.note}</span>}
                            </td>
                            <td className="py-2 pr-4 text-right tabular-nums whitespace-nowrap">{lakhs(r.need)}</td>
                            <td className="py-2 pr-4 text-right tabular-nums whitespace-nowrap">{r.held ? lakhs(r.held) : "—"}</td>
                            <td className={cn("py-2 pr-4 text-right tabular-nums whitespace-nowrap font-medium", r.gap > 0 ? "text-q-risk-high" : "text-q-risk-low")}>
                                {gap(r.gap)}
                            </td>
                            <td className="py-2 text-right tabular-nums whitespace-nowrap text-muted-foreground">{r.gap > 0 && r.cost ? lakhs(r.cost) : "—"}</td>
                        </tr>
                    ))}
                </tbody>
            </table>
        </div>
    )
}

function Findings({ insights }: { insights: Insight[] }) {
    return (
        <ul className="divide-y divide-border/60 px-4 pb-2">
            {insights.map(i => {
                const sev = SEVERITY[i.severity]
                return (
                    <li key={i.code} className="flex gap-3 py-3">
                        <sev.icon className={cn("mt-0.5 size-4 shrink-0", sev.className)} aria-label={sev.label} />
                        <div className="min-w-0 text-sm">
                            <p className="font-medium text-foreground">{i.title}</p>
                            <p className="text-muted-foreground">{i.detail}</p>
                        </div>
                    </li>
                )
            })}
        </ul>
    )
}

const TABS = [
    { id: "overview", label: "Overview" }, { id: "plans", label: "Plans" }, { id: "insurers", label: "Insurers" },
    { id: "family", label: "Family" }, { id: "calculators", label: "Calculators" }, { id: "policy", label: "Policy check" },
    { id: "history", label: "History" },
] as const
type Tab = (typeof TABS)[number]["id"]
const NEEDS_DETAILS: Tab[] = ["plans", "insurers", "family", "history"]

function Loading({ id, isLoading, isError, children }: { id: string; isLoading: boolean; isError: boolean; children: React.ReactNode }) {
    if (isLoading) return <Panel id={id} title="Loading"><PanelSkeleton rows={5} /></Panel>
    if (isError) return <Panel id={id} title="Couldn't load"><PanelMessage alert>Couldn't load this. Try again in a moment.</PanelMessage></Panel>
    return <>{children}</>
}

/** Insurance cover: what the household needs, what it holds, what the gaps cost, and what to fix first. */
export default function Protection() {
    const { data, isLoading, isError } = useProtection()
    const save = useSaveProtection()
    const [editing, setEditing] = useState(false)
    const strategy = data?.strategy
    const showForm = editing || (data && !data.profile)
    const [params, setParams] = useSearchParams()
    const tabs = TABS.filter(t => data?.profile || !NEEDS_DETAILS.includes(t.id))
    const tab: Tab = tabs.find(t => t.id === params.get("tab"))?.id ?? "overview"
    const options = usePlanOptions(!!data?.profile && (tab === "plans" || tab === "insurers"))
    const family = useFamilyPlan(!!data?.profile && tab === "family")

    return (
        <div className="p-4 md:p-6 space-y-6 max-w-4xl mx-auto">
            <PageHeader title="Insurance cover" description="How much life, health, critical-illness and accident cover your household needs, what you have, and what closing the gaps costs. Your details stay in your account." />
            {data && (
                <div className="flex gap-1 overflow-x-auto border-b border-border" role="tablist" aria-label="Insurance cover sections">
                    {tabs.map(t => (
                        <button key={t.id} type="button" role="tab" aria-selected={tab === t.id}
                            ref={tab === t.id ? el => el?.scrollIntoView({ block: "nearest", inline: "nearest" }) : undefined}
                            onClick={() => setParams(t.id === "overview" ? {} : { tab: t.id }, { replace: true })}
                            className={cn("shrink-0 border-b-2 px-4 py-2 text-sm font-semibold", tab === t.id ? "border-primary text-primary" : "border-transparent text-muted-foreground hover:text-foreground")}>
                            {t.label}
                        </button>
                    ))}
                </div>
            )}
            {isLoading ? <Panel id="cover" title="Your cover"><PanelSkeleton rows={5} /></Panel>
                : isError || !data ? <Panel id="cover" title="Your cover"><PanelMessage alert>Couldn't load your cover plan.</PanelMessage></Panel>
                : tab === "plans" ? <Loading id="plans" isLoading={options.isLoading} isError={options.isError}>{options.data && <PlanOptions data={options.data} />}</Loading>
                : tab === "insurers" ? <Loading id="insurers" isLoading={options.isLoading} isError={options.isError}>{options.data && <InsurerRanking data={options.data.insurers} />}</Loading>
                : tab === "family" ? <Loading id="family" isLoading={family.isLoading} isError={family.isError}>{family.data && <FamilyPlan data={family.data} />}</Loading>
                : tab === "calculators" ? <Calculators profile={data.profile} />
                : tab === "policy" ? <PolicyCheck />
                : tab === "history" && strategy ? <History strategy={strategy} />
                : showForm ? (
                    <Panel id="cover-details" title="Your household"
                        description={data.profile ? undefined : "A few details about your family, money and existing policies. Age, expenses and savings start from what Quantara already knows."}>
                        <ProtectionForm start={startingProfile(data)} saving={save.isPending}
                            error={save.isError ? "Couldn't save: check the numbers and try again." : undefined}
                            onCancel={data.profile ? () => setEditing(false) : undefined}
                            onSave={p => save.mutate(p, { onSuccess: () => setEditing(false) })} />
                    </Panel>
                ) : strategy && (
                    <>
                        <Panel id="cover-score" title="Protection score"
                            action={<button type="button" onClick={() => setEditing(true)} className="rounded-md border border-border px-3 py-1.5 text-sm hover:bg-muted">Edit details</button>}>
                            <Score s={strategy} />
                        </Panel>
                        <Panel id="cover-gaps" title="Cover and gaps" description="Needed is for your household as it is today; employer cover isn't counted because it ends with the job.">
                            <CoverTable s={strategy} />
                        </Panel>
                        <Panel id="cover-findings" title="What to do" description="Most urgent first.">
                            <Findings insights={strategy.insights} />
                        </Panel>
                        <WrittenPlan />
                    </>
                )}
            <p role="note" className="flex items-start gap-1.5 text-[11px] leading-snug text-muted-foreground">
                <Info className="size-3 shrink-0 mt-px" aria-hidden="true" />
                <span>Guidance, not regulated insurance advice. Premiums are indicative estimates, not insurer quotes; insurers price and accept cover on their own underwriting.</span>
            </p>
        </div>
    )
}
