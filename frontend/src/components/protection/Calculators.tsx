import { useState, type ReactNode } from "react"
import Panel from "@/components/Panel"
import { Sparkles } from "lucide-react"
import { CITY_TIERS, lakhs, useCalculator, useExplain, type ProtectionProfile } from "@/hooks/useProtection"
import { cn } from "@/lib/utils"

const INPUT = "h-9 w-full px-3 bg-background border border-border rounded-md text-sm font-normal tabular-nums outline-none focus:border-primary"
type Values = Record<string, number | string | boolean>

function Field({ label, name, v, set, hint, options }: { label: string; name: string; v: Values; set: (n: string, x: number | string) => void; hint?: string; options?: readonly (string | [string, string])[] }) {
    return (
        <label className="flex flex-col gap-1 text-sm font-medium text-foreground">
            <span>{label}{hint && <span className="ml-1.5 font-normal text-muted-foreground">{hint}</span>}</span>
            {options
                ? <select value={String(v[name])} onChange={e => set(name, e.target.value)} className={INPUT}>
                    {options.map(o => (Array.isArray(o) ? <option key={o[0]} value={o[0]}>{o[1]}</option> : <option key={o}>{o}</option>))}</select>
                : <input type="number" inputMode="decimal" min={0} step="any" value={String(v[name] ?? "")} onChange={e => set(name, Number(e.target.value))} className={INPUT} />}
        </label>
    )
}

function Result({ rows, note, tone }: { rows: [string, string][]; note?: ReactNode; tone?: "bad" | "good" }) {
    return (
        <div className="space-y-2 rounded-lg bg-muted/40 p-3" aria-live="polite">
            <dl className="grid grid-cols-2 gap-x-4 gap-y-1 text-sm sm:grid-cols-3">
                {rows.map(([k, x]) => <div key={k}><dt className="text-xs text-muted-foreground">{k}</dt><dd className="font-medium tabular-nums text-foreground">{x}</dd></div>)}
            </dl>
            {note && <p className={cn("text-sm", tone === "bad" ? "text-q-risk-high" : tone === "good" ? "text-q-risk-low" : "text-foreground")}>{note}</p>}
        </div>
    )
}

function Calculator<T>({ id, title, description, kind, start, fields, body, result }: {
    id: string; title: string; description: string; kind: "life" | "health" | "risk"; start: Values
    fields: (v: Values, set: (n: string, x: number | string) => void) => ReactNode; body?: (v: Values) => Record<string, unknown>; result: (r: T) => ReactNode
}) {
    const [v, setV] = useState(start)
    const run = useCalculator<T>(kind)
    const explain = useExplain()
    const set = (n: string, x: number | string) => setV(prev => ({ ...prev, [n]: x }))
    const sent = body ? body(v) : v
    return (
        <Panel id={id} title={title} description={description}>
            <form className="space-y-3 px-4 pb-4" onSubmit={e => { e.preventDefault(); explain.reset(); run.mutate(sent) }}>
                <div className="grid gap-3 sm:grid-cols-3">{fields(v, set)}</div>
                <button type="submit" disabled={run.isPending} className="h-9 rounded-md border border-border px-3 text-sm hover:bg-muted disabled:opacity-50">Work it out</button>
                {run.isError && <p role="alert" className="text-sm text-q-risk-high">Check the numbers: some are missing or out of range.</p>}
                {run.data && result(run.data)}
                {run.data && !explain.data && (
                    <button type="button" disabled={explain.isPending} onClick={() => explain.mutate({ calculator: kind, inputs: sent, result: run.data as Record<string, unknown> })}
                        className="flex items-center gap-1.5 text-sm text-primary hover:underline disabled:opacity-50">
                        <Sparkles className="size-4" aria-hidden="true" />{explain.isPending ? "Explaining…" : "Explain this result"}</button>
                )}
                {explain.isError && <p role="alert" className="text-sm text-q-risk-high">Couldn't explain it right now.</p>}
                {explain.data && (
                    <div className="space-y-2 text-sm" aria-live="polite">
                        <p className="text-foreground">{explain.data.summary}</p>
                        <ul className="list-disc space-y-0.5 pl-5 text-muted-foreground">{explain.data.drivers.map(d => <li key={d.factor}><span className="text-foreground">{d.factor}</span>: {d.effect}</li>)}</ul>
                        {explain.data.what_ifs.length > 0 && <ul className="list-disc space-y-0.5 pl-5 text-xs text-muted-foreground">{explain.data.what_ifs.map(w => <li key={w}>{w}</li>)}</ul>}
                    </div>
                )}
            </form>
        </Panel>
    )
}

interface Hlv { recommended_cover: number; capital_requirement: number; coverage_gap: number; inflation_adjusted_target: number }
interface Health { recommended_cover: number; base_policy: number; super_top_up: number; estimated_annual_premium: number; adequacy_score: number; personal_cover_needed: number; notes: string[] }
interface Risk { total_financial_impact: number; treatment_cost_total: number; earning_capacity_loss: number; shortfall_amount: number; adequacy_index: number; risk_severity: string; years_funded: number; recommendation: string }

/** The three stand-alone calculators, started from the saved household when there is one. */
export default function Calculators({ profile }: { profile: ProtectionProfile | null }) {
    const p = profile
    const age = p?.age ?? 35
    const risks = (v: Values) => ["Tobacco", "Chronic Condition", "Maternity"].filter(r => v[r] === "yes")
    return (
        <div className="space-y-6">
            <Calculator<Hlv> id="calc-life" title="Life cover" kind="life"
                description="Human life value: what your income is worth to your family until you stop working, after a working partner's take-home."
                start={{ income: p?.income || 1200000, years: Math.max(1, 60 - age), inflation: 6, existing_cover: p?.existing_life_cover ?? 0, spouse_income: p?.spouse_income ?? 0, monthly_expenses: p?.monthly_expenses ?? 0 }}
                fields={(v, set) => <>
                    <Field label="Your income" hint="a year" name="income" v={v} set={set} />
                    <Field label="Years to replace" name="years" v={v} set={set} />
                    <Field label="Income growth" hint="% a year" name="inflation" v={v} set={set} />
                    <Field label="Term cover you hold" name="existing_cover" v={v} set={set} />
                    <Field label="Partner's income" hint="a year" name="spouse_income" v={v} set={set} />
                    <Field label="Household expenses" hint="a month" name="monthly_expenses" v={v} set={set} />
                </>}
                result={r => <Result rows={[["Cover needed", lakhs(r.recommended_cover)], ["Gap", lakhs(r.coverage_gap)], ["Your income then", lakhs(r.inflation_adjusted_target)]]}
                    tone={r.coverage_gap > 0 ? "bad" : "good"} note={r.coverage_gap > 0 ? `About ${lakhs(r.coverage_gap)} more term cover would replace it.` : "What you hold covers it."} />} />

            <Calculator<Health> id="calc-health" title="Health cover" kind="health"
                description="Family health cover for your city and family, as a base policy plus a cheaper super top-up. Employer cover ends with the job, so it isn't counted towards what you need."
                start={{ adults: p?.marital_status === "Married" ? 2 : 1, children: p?.dependent_details.filter(d => d.relation === "child").length ?? 0, city_tier: p?.city_tier ?? "Tier 1 (Metro)",
                    employer_cover: 0, existing_cover: p?.existing_health_cover ?? 0, eldest_age: age, Tobacco: "no", "Chronic Condition": "no", Maternity: "no" }}
                body={v => ({ adults: v.adults, children: v.children, city_tier: v.city_tier, employer_cover: v.employer_cover, existing_cover: v.existing_cover, eldest_age: v.eldest_age, risks: risks(v) })}
                fields={(v, set) => <>
                    <Field label="Adults" name="adults" v={v} set={set} />
                    <Field label="Children" name="children" v={v} set={set} />
                    <Field label="City" name="city_tier" v={v} set={set} options={CITY_TIERS} />
                    <Field label="Eldest member's age" name="eldest_age" v={v} set={set} />
                    <Field label="Your own health cover" name="existing_cover" v={v} set={set} />
                    <Field label="Employer health cover" name="employer_cover" v={v} set={set} />
                    {(["Tobacco", "Chronic Condition", "Maternity"] as const).map(r =>
                        <Field key={r} label={r === "Chronic Condition" ? "Long-term condition?" : r === "Maternity" ? "Planning a baby?" : "Tobacco?"} name={r} v={v} set={set} options={[["no", "No"], ["yes", "Yes"]]} />)}
                </>}
                result={r => <Result rows={[["Cover needed", lakhs(r.recommended_cover)], ["Base policy", lakhs(r.base_policy)], ["Super top-up", lakhs(r.super_top_up)],
                    ["Still to buy", lakhs(r.personal_cover_needed)], ["About a year", lakhs(r.estimated_annual_premium)], ["You have", `${r.adequacy_score}%`]]}
                    note={r.notes.join(" ")} />} />

            <Calculator<Risk> id="calc-risk" title="What if" kind="risk"
                description="What a death, serious illness or disability would cost the household, how much of it your cover absorbs, and how long the payout lasts."
                start={{ scenario: "illness", cost: 1000000, years: 2, inflation: 6, existing_cover: p?.existing_health_cover ?? 0, age, income: p?.income ?? 0, monthly_expenses: p?.monthly_expenses ?? 0 }}
                fields={(v, set) => <>
                    <Field label="If" name="scenario" v={v} set={set} options={[["death", "I die"], ["illness", "I fall seriously ill"], ["disability", "I'm disabled"]]} />
                    <Field label={v.scenario === "death" ? "Final costs" : "Treatment cost"} hint="today" name="cost" v={v} set={set} />
                    <Field label="Recovery" hint="years" name="years" v={v} set={set} />
                    <Field label="Cover that would pay" name="existing_cover" v={v} set={set} />
                    <Field label="Your age" name="age" v={v} set={set} />
                    <Field label="Your income" hint="a year" name="income" v={v} set={set} />
                    <Field label="Household expenses" hint="a month" name="monthly_expenses" v={v} set={set} />
                    <Field label="Inflation" hint="%" name="inflation" v={v} set={set} />
                </>}
                result={r => <Result rows={[["Total cost", lakhs(r.total_financial_impact)], ["Treatment", lakhs(r.treatment_cost_total)], ["Income lost", lakhs(r.earning_capacity_loss)],
                    ["Shortfall", lakhs(r.shortfall_amount)], ["Cover absorbs", `${r.adequacy_index}%`], ["Payout lasts", `${r.years_funded} years`]]}
                    tone={r.shortfall_amount > 0 ? "bad" : "good"} note={r.recommendation} />} />
        </div>
    )
}
