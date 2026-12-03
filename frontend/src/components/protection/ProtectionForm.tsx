import { useState, type ReactNode } from "react"
import { Plus, X } from "lucide-react"
import { CITY_TIERS, HEALTH_CONDITIONS, type Dependent, type ProtectionProfile } from "@/hooks/useProtection"

const INPUT = "h-9 w-full px-3 bg-background border border-border rounded-md text-sm font-normal tabular-nums outline-none focus:border-primary"
const RISKS = { Tobacco: "I use tobacco", "Adventure hobbies": "Risky hobbies (diving, climbing, racing…)" } as const
const BENEFITS = { "Group Term Life": "Life cover from my employer", "Group Health": "Health cover from my employer" } as const

function Fields({ legend, hint, children }: { legend: string; hint?: string; children: ReactNode }) {
    return (
        <fieldset className="space-y-3">
            <legend className="text-sm font-semibold text-foreground">{legend}</legend>
            {hint && <p className="-mt-2 text-xs text-muted-foreground">{hint}</p>}
            <div className="grid gap-3 sm:grid-cols-2">{children}</div>
        </fieldset>
    )
}

function Num({ label, value, onChange, hint, min = 0, max }: { label: string; value: number; onChange: (n: number) => void; hint?: string; min?: number; max?: number }) {
    return (
        <label className="flex flex-col gap-1 text-sm font-medium text-foreground">
            <span>{label}{hint && <span className="ml-1.5 font-normal text-muted-foreground">{hint}</span>}</span>
            <input type="number" inputMode="numeric" min={min} max={max} step="any" value={value || ""} placeholder="0"
                onChange={e => onChange(Math.max(min, Number(e.target.value) || 0))} className={INPUT} />
        </label>
    )
}

function Check({ label, checked, onChange }: { label: string; checked: boolean; onChange: (on: boolean) => void }) {
    return (
        <label className="flex items-center gap-2 text-sm text-foreground">
            <input type="checkbox" checked={checked} onChange={e => onChange(e.target.checked)} className="size-4 accent-primary" />{label}
        </label>
    )
}

const toggle = (list: string[], item: string, on: boolean) => (on ? [...list, item] : list.filter(x => x !== item))

export default function ProtectionForm({ start, onSave, onCancel, saving, error }: {
    start: ProtectionProfile; onSave: (p: ProtectionProfile) => void; onCancel?: () => void; saving: boolean; error?: string
}) {
    const [p, setP] = useState(start)
    const set = <K extends keyof ProtectionProfile>(k: K) => (v: ProtectionProfile[K]) => setP(prev => ({ ...prev, [k]: v }))
    const setDependent = (i: number, d: Partial<Dependent>) =>
        set("dependent_details")(p.dependent_details.map((x, j) => (j === i ? { ...x, ...d } : x)))

    return (
        <form className="space-y-6 p-4" onSubmit={e => { e.preventDefault(); onSave({ ...p, dependents: p.dependent_details.length }) }}>
            <Fields legend="You">
                <Num label="Age" value={p.age} onChange={set("age")} min={18} max={80} />
                <label className="flex flex-col gap-1 text-sm font-medium text-foreground">City
                    <select value={p.city_tier} onChange={e => set("city_tier")(e.target.value as ProtectionProfile["city_tier"])} className={INPUT}>
                        {CITY_TIERS.map(t => <option key={t}>{t}</option>)}
                    </select>
                </label>
                <label className="flex flex-col gap-1 text-sm font-medium text-foreground">Married?
                    <select value={p.marital_status} onChange={e => set("marital_status")(e.target.value as ProtectionProfile["marital_status"])} className={INPUT}>
                        <option value="Single">No</option><option value="Married">Yes</option>
                    </select>
                </label>
                {p.marital_status === "Married" && <Num label="Partner's income" hint="₹ a year, 0 if none" value={p.spouse_income} onChange={set("spouse_income")} />}
            </Fields>

            <fieldset className="space-y-3">
                <legend className="text-sm font-semibold text-foreground">Who depends on your income</legend>
                <p className="-mt-2 text-xs text-muted-foreground">Children, parents or siblings you support. A partner without income is counted automatically.</p>
                {p.dependent_details.map((d, i) => (
                    <div key={i} className="flex items-end gap-2">
                        <label className="flex flex-1 flex-col gap-1 text-sm font-medium text-foreground">Relation
                            <select value={d.relation} onChange={e => setDependent(i, { relation: e.target.value as Dependent["relation"] })} className={INPUT}>
                                <option value="child">Child</option><option value="parent">Parent</option><option value="sibling">Sibling</option>
                            </select>
                        </label>
                        <div className="w-28"><Num label="Age" value={d.age} onChange={age => setDependent(i, { age })} max={120} /></div>
                        <button type="button" aria-label={`Remove ${d.relation} aged ${d.age}`} onClick={() => set("dependent_details")(p.dependent_details.filter((_, j) => j !== i))}
                            className="mb-0.5 grid size-8 place-items-center rounded-md border border-border text-muted-foreground hover:bg-muted"><X className="size-4" /></button>
                    </div>
                ))}
                <button type="button" onClick={() => set("dependent_details")([...p.dependent_details, { relation: "child", age: 0 }])}
                    className="flex items-center gap-1.5 rounded-md border border-border px-3 py-1.5 text-sm hover:bg-muted"><Plus className="size-4" />Add someone</button>
            </fieldset>

            <Fields legend="Money" hint="Before tax, in rupees.">
                <Num label="Your income" hint="a year" value={p.income} onChange={set("income")} />
                <Num label="Household expenses" hint="a month" value={p.monthly_expenses} onChange={set("monthly_expenses")} />
                <Num label="Savings and investments" hint="FDs, funds, stocks" value={p.liquid_savings} onChange={set("liquid_savings")} />
                <Num label="Home loan left" value={p.home_loan} onChange={set("home_loan")} />
                <Num label="Other loans left" value={p.other_loans} onChange={set("other_loans")} />
                <Num label="Loan EMIs" hint="all loans, a month" value={p.loan_emi} onChange={set("loan_emi")} />
            </Fields>

            <Fields legend="Cover you already have" hint="Your own policies only: cover from an employer ends with the job, so it isn't counted.">
                <Num label="Term life cover" value={p.existing_life_cover} onChange={set("existing_life_cover")} />
                <Num label="Family health cover" value={p.existing_health_cover} onChange={set("existing_health_cover")} />
                <Num label="Critical illness cover" value={p.existing_ci_cover} onChange={set("existing_ci_cover")} />
                <Num label="Accident & disability cover" value={p.existing_pa_cover} onChange={set("existing_pa_cover")} />
                {p.dependent_details.some(d => d.relation === "parent") &&
                    <Num label="Your parents' health cover" value={p.parents_health_cover} onChange={set("parents_health_cover")} />}
                <div className="space-y-2 sm:col-span-2">
                    {Object.entries(BENEFITS).map(([k, label]) =>
                        <Check key={k} label={label} checked={p.employer_benefits.includes(k)} onChange={on => set("employer_benefits")(toggle(p.employer_benefits, k, on))} />)}
                </div>
            </Fields>

            <Fields legend="Health" hint="Insurers price and accept cover on these; declaring them now avoids rejected claims later.">
                <div className="grid gap-2 sm:col-span-2 sm:grid-cols-2">
                    {Object.entries(HEALTH_CONDITIONS).map(([k, label]) =>
                        <Check key={k} label={label} checked={p.health_conditions.includes(k as keyof typeof HEALTH_CONDITIONS)}
                            onChange={on => set("health_conditions")(toggle(p.health_conditions, k, on) as ProtectionProfile["health_conditions"])} />)}
                    {Object.entries(RISKS).map(([k, label]) =>
                        <Check key={k} label={label} checked={p.lifestyle_risks.includes(k)} onChange={on => set("lifestyle_risks")(toggle(p.lifestyle_risks, k, on))} />)}
                </div>
                <Num label="Height" hint="cm, optional" value={p.height_cm} onChange={set("height_cm")} max={260} />
                <Num label="Weight" hint="kg, optional" value={p.weight_kg} onChange={set("weight_kg")} max={400} />
            </Fields>

            {error && <p role="alert" className="text-sm text-q-risk-high">{error}</p>}
            <div className="flex gap-2">
                <button type="submit" disabled={saving} className="h-9 rounded-md bg-primary px-4 text-sm font-medium text-primary-foreground hover:opacity-90 disabled:opacity-50">
                    {saving ? "Working it out…" : "Work out my cover"}
                </button>
                {onCancel && <button type="button" onClick={onCancel} className="h-9 rounded-md border border-border px-3 text-sm hover:bg-muted">Cancel</button>}
            </div>
        </form>
    )
}
