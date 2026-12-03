"""Insurance protection planning: how much life, health, critical-illness and accident cover a household needs,
what it already holds, what the gaps cost to close, and what to fix first.

Ported from ShieldIQ's actuarial engine (backend/src/services/actuarial.service.ts and tax.ts); the figures match it
exactly (app/tests/test_protection.py checks eight households against its output). All amounts are INR a year unless
named monthly. Premiums are indicative rates, not insurer quotes.
"""

import math
from typing import Any, Literal

from pydantic import BaseModel, Field

ASSUMPTIONS: dict[str, float] = {
    "retirement_age": 60,
    "salary_growth": 6,  # % a year
    "discount_rate": 8,  # % a year, nominal return on the insurance payout
    "income_contribution_share": 0.7,  # share of income that supports the family (rest is personal spend)
    "education_corpus_per_child": 2500000,
    "medical_inflation_premium": 3,  # medical inflation runs ~3 points above CPI in India
    "premium_budget_share": 0.1,  # protection premiums should stay under ~10% of gross income
    "emergency_fund_months": 6,
    "max_emi_share": 0.4,  # Indian lenders' usual cap on EMIs as a share of gross income (FOIR)
    "critical_illness_income_multiple": 3,  # ≈ 3 years of income: treatment plus recovery time off work
    "personal_accident_income_multiple": 5,  # ≈ 5 years of income
}
CITY_TIERS = ("Tier 1 (Metro)", "Tier 2 (Emerging Metro)", "Tier 3 (Urban Center)")
CityTier = Literal["Tier 1 (Metro)", "Tier 2 (Emerging Metro)", "Tier 3 (Urban Center)"]
HealthCondition = Literal["diabetes", "hypertension", "heart", "thyroid", "asthma", "cancer"]
EDUCATION_AGE_LIMIT = 22  # education funding stops past college age
CONDITION_LABELS = {"diabetes": "diabetes", "hypertension": "high blood pressure", "heart": "heart disease",
                    "thyroid": "thyroid disorder", "asthma": "asthma", "cancer": "cancer history"}
# Indicative underwriting loadings on term and critical-illness rates; heart disease and cancer are often declined
CONDITION_LOADING = {"diabetes": 1.5, "hypertension": 1.25, "heart": 2, "thyroid": 1, "asthma": 1.1, "cancer": 2}
SEVERE_CONDITIONS = ("heart", "cancer")
MAX_MEDICAL_LOADING = 3  # beyond ~3x the standard rate insurers decline rather than load further
STRUCTURE = {"term_riders": 1.15, "health_comprehensive": 1.3, "super_top_up_share": 0.25}  # plan price multipliers
TAX_RULES: dict[str, Any] = {  # Income-tax Act 2025, tax year 2026-27: deductions only under the old regime. Review each Budget.
    "year": "2026-27", "life_cap": 150000, "health_self": 25000, "health_self_senior": 50000, "health_parents": 25000,
    "health_parents_senior": 50000, "old_standard_deduction": 50000, "old_rebate_limit": 500000, "cess": 0.04,
}
OLD_SLABS = [(0, 0.0), (250000, 0.05), (500000, 0.2), (1000000, 0.3)]
SURCHARGE = [(0, 0.0), (5000000, 0.1), (10000000, 0.15), (20000000, 0.25), (50000000, 0.37)]


class Dependent(BaseModel):
    relation: Literal["child", "parent", "sibling"]
    age: int = Field(ge=0, le=120)


class ProtectionProfile(BaseModel):
    """What the household looks like. Money in rupees: income and loans a year or outstanding, expenses and EMIs a month."""
    age: int = Field(30, ge=18, le=80)
    income: float = Field(0, ge=0, le=1e10, description="annual gross income")
    dependents: int = Field(0, ge=0, le=20, description="only for profiles without dependent_details")
    marital_status: Literal["Single", "Married"] = "Single"
    occupation: str = Field("", max_length=100)
    city_tier: CityTier = "Tier 1 (Metro)"
    home_loan: float = Field(0, ge=0, le=1e10)
    other_loans: float = Field(0, ge=0, le=1e10)
    monthly_expenses: float = Field(0, ge=0, le=1e9)
    existing_life_cover: float = Field(0, ge=0, le=1e11)
    existing_health_cover: float = Field(0, ge=0, le=1e10)
    liquid_savings: float = Field(0, ge=0, le=1e11, description="FDs, funds, stocks; not the home or locked retirement money")
    spouse_income: float = Field(0, ge=0, le=1e10)
    spouse_age: int = Field(0, ge=0, le=120)
    dependent_details: list[Dependent] = Field(default_factory=list, max_length=20)
    parents_health_cover: float = Field(0, ge=0, le=1e10)
    loan_emi: float = Field(0, ge=0, le=1e9, description="all loan repayments, a month")
    existing_ci_cover: float = Field(0, ge=0, le=1e10)
    existing_pa_cover: float = Field(0, ge=0, le=1e11)
    home_loan_years_left: int = Field(0, ge=0, le=40)
    employer_benefits: list[str] = Field(default_factory=list, max_length=10)
    lifestyle_risks: list[str] = Field(default_factory=list, max_length=10)
    health_conditions: list[HealthCondition] = Field(default_factory=list, max_length=6)
    height_cm: float = Field(0, ge=0, le=260)
    weight_kg: float = Field(0, ge=0, le=400)


def jround(n: float, step: float = 1) -> float:
    """JavaScript's Math.round to `step`: halves go up (Python's round goes to even)."""
    return math.floor(n / step + 0.5) * step


def round_up_to(n: float, step: float) -> float:
    return math.ceil(n / step) * step


def inr(value: float) -> str:
    """₹ in lakh/crore as ShieldIQ shows it: ₹2.68 Cr, ₹45.0L, ₹42,800."""
    n = abs(value)
    if n >= 1e7:
        return f"₹{n / 1e7:.2f} Cr"
    if n >= 1e5:
        return f"₹{n / 1e5:.1f}L"
    digits = str(int(jround(n)))
    head, tail = digits[:-3], digits[-3:]
    groups: list[str] = []
    while len(head) > 2:
        head, groups = head[:-2], [head[-2:], *groups]
    return "₹" + ",".join(([head] if head else []) + groups + [tail])


def _num(x: float) -> int | float:
    return int(x) if float(x).is_integer() else x


def is_tobacco(risks: list[str]) -> bool:
    return any("tobacco" in r.lower() or "smok" in r.lower() for r in risks)


def bmi_of(p: ProtectionProfile) -> float | None:
    return jround(p.weight_kg / (p.height_cm / 100) ** 2 * 10) / 10 if p.height_cm > 0 and p.weight_kg > 0 else None


def medical_loading(p: ProtectionProfile) -> float:
    """Multiplier on standard term and critical-illness rates for the user's conditions and BMI (1 = standard)."""
    bmi = bmi_of(p)
    load = 1.0 if bmi is None else 1.5 if bmi >= 35 else 1.25 if bmi >= 30 else 1.1 if bmi < 18.5 else 1.0
    for c in p.health_conditions:
        load *= CONDITION_LOADING[c]
    return min(MAX_MEDICAL_LOADING, load)


def term_rate_per_lakh(age: int, tobacco: bool) -> float:
    base = 110 if age < 30 else 160 if age < 40 else 330 if age < 50 else 700
    return base * 1.8 if tobacco else base


def health_rate_per_lakh(age: int, tier: str) -> float:
    base = 1100 if age < 35 else 1500 if age < 45 else 2300 if age < 55 else 3500 if age < 65 else 5000
    return base * (1.15 if tier == "Tier 1 (Metro)" else 1.0 if tier == "Tier 2 (Emerging Metro)" else 0.9)


def suggested_cover(kind: Literal["critical_illness", "personal_accident"], income: float) -> float:
    """Lump sums sized from income, to ₹5L, within market norms (CI rarely above ₹50L; accident cover to ₹2 Cr)."""
    multiple = ASSUMPTIONS["critical_illness_income_multiple" if kind == "critical_illness" else "personal_accident_income_multiple"]
    low, high = (1000000, 5000000) if kind == "critical_illness" else (2500000, 20000000)
    return min(high, max(low, jround(income * multiple / 500000) * 500000))


def income_to_replace(income: float, spouse_income: float, annual_expenses: float) -> float:
    """What the family loses a year if the earner dies: their contribution, less a working partner's take-home."""
    share = ASSUMPTIONS["income_contribution_share"]
    contribution = income * share
    if spouse_income <= 0:
        return contribution
    return min(contribution, max(0.0, max(annual_expenses, contribution) - spouse_income * share))


def calculate_hlv(income: float, years: int, growth_pct: float, existing_cover: float = 0,
                  annual_contribution: float | None = None) -> dict[str, float]:
    """Human life value: the present value of the contribution the family would lose, growing with salary and
    discounted at 8%."""
    total = 0.0
    c = income * ASSUMPTIONS["income_contribution_share"] if annual_contribution is None else annual_contribution
    for t in range(1, years + 1):
        c *= 1 + growth_pct / 100
        total += c / (1 + ASSUMPTIONS["discount_rate"] / 100) ** t
    capital = jround(total)
    recommended = max(100000, capital)
    return {"recommended_cover": recommended, "capital_requirement": capital, "coverage_gap": max(0, recommended - existing_cover),
            "income_replacement_window": years, "inflation_adjusted_target": jround(income * (1 + growth_pct / 100) ** years)}


def human_life_value(annual_contribution: float, years: int, growth_pct: float) -> float:
    return calculate_hlv(annual_contribution, years, growth_pct, annual_contribution=annual_contribution)["recommended_cover"]


def household_of(p: ProtectionProfile) -> dict[str, Any]:
    """Who relies on the earner. Profiles without the dependents list keep the old guess (spouse + children)."""
    married = p.marital_status == "Married"
    if not p.dependent_details:
        children = max(0, p.dependents - 1) if married else p.dependents
        return {"children": [None] * children, "parents": [], "siblings": [],
                "spouse_dependent": married and p.dependents > 0, "count": p.dependents}
    ages = {r: [d.age for d in p.dependent_details if d.relation == r] for r in ("child", "parent", "sibling")}
    spouse_dependent = married and p.spouse_income == 0
    return {"children": ages["child"], "parents": ages["parent"], "siblings": ages["sibling"],
            "spouse_dependent": spouse_dependent, "count": len(p.dependent_details) + (1 if spouse_dependent else 0)}


def plan_health_cover(adults: int, children: int, tier: str, existing: float, risks: list[str], eldest_age: int,
                      employer: float = 0) -> dict[str, Any]:
    """Family health cover need by city, family size and risk, as a base policy plus a cheap super top-up."""
    per_tier = {"Tier 1 (Metro)": 1000000, "Tier 2 (Emerging Metro)": 750000, "Tier 3 (Urban Center)": 500000}[tier]
    need = per_tier * (1 + 0.25 * (max(1, adults + children) - 1))
    chronic = any("chronic" in r.lower() for r in risks)
    maternity = any("maternity" in r.lower() for r in risks)
    if is_tobacco(risks):
        need *= 1.2
    if chronic:
        need *= 1.25
    if eldest_age >= 45:
        need *= 1.25
    recommended = jround(need, 500000)
    base = min(recommended, per_tier)
    top_up = recommended - base
    personal_needed = max(0.0, recommended - existing)
    rate = health_rate_per_lakh(eldest_age, tier)
    premium = jround(base / 100000 * rate + top_up / 100000 * rate * 0.25, 100)

    total_cover = existing + employer
    employer_share = jround(employer / total_cover * 100) if total_cover > 0 else 0
    notes = []
    if employer_share >= 50:
        notes.append("Over half your health cover comes from your employer and ends if you change jobs.")
    if is_tobacco(risks):
        notes.append("Tobacco use raises both the cover needed and premiums; declare it to avoid claim rejection.")
    if chronic:
        notes.append("Pre-existing conditions usually carry a 2–4 year waiting period; look for plans with a shorter PED wait or a day-one rider.")
    if maternity:
        notes.append("Maternity benefits typically have a 2–4 year waiting period, so buy well before planning a pregnancy.")
    gap_plan: dict[str, Any] = {"id": None, "cover": 0, "annual_premium": 0}
    if personal_needed > 0:
        if existing >= 300000:  # a policy already held acts as the deductible: only a super top-up is needed
            cover = max(500000, round_up_to(personal_needed, 500000))
            gap_plan = {"id": "HL-TOPUP-ONLY", "cover": cover, "annual_premium": cover / 100000 * rate * STRUCTURE["super_top_up_share"]}
        elif top_up > 0:
            gap_plan = {"id": "HL-BASE-TOPUP", "cover": recommended, "annual_premium": premium}
        else:
            metro = tier == "Tier 1 (Metro)"
            gap_plan = {"id": "HL-COMPREHENSIVE" if metro else "HL-FLOATER", "cover": recommended,
                        "annual_premium": recommended / 100000 * rate * (STRUCTURE["health_comprehensive"] if metro else 1)}
        gap_plan["annual_premium"] = jround(gap_plan["annual_premium"], 100)
    if gap_plan["id"] == "HL-TOPUP-ONLY":
        notes.append(f"Keep your {inr(existing)} policy and add a {inr(gap_plan['cover'])} super top-up above it: the cheapest way to close the gap.")
    elif gap_plan["id"] == "HL-BASE-TOPUP":
        notes.append(f"A super top-up with a {inr(base)} deductible is the cheapest way to add the remaining cover.")
    return {"recommended_cover": recommended, "base_policy": base, "super_top_up": top_up, "personal_cover_needed": personal_needed,
            "estimated_annual_premium": premium, "employer_dependency_share": employer_share,
            "adequacy_score": jround(min(1, existing / recommended) * 100), "gap_plan": gap_plan, "notes": notes}


def _bracket(table: list[tuple[int, float]], income: float) -> float:
    return [rate for start, rate in table if income > start][-1] if income > 0 else table[0][1]


def premium_tax(income: float, age: int, term: float, health: float, parents: float, eldest_parent: int | None) -> dict[str, Any]:
    """What the recommended premiums save under the old regime (the default new regime allows no deduction).
    shortcut: the rate assumes a full ₹1.5L 80C cap and ignores other deductions (HRA, home-loan interest)."""
    self_limit = TAX_RULES["health_self_senior"] if age >= 60 else TAX_RULES["health_self"]
    parent_limit = 0 if eldest_parent is None else TAX_RULES["health_parents_senior"] if eldest_parent >= 60 else TAX_RULES["health_parents"]
    health_deduction = min(health, self_limit) + min(parents, parent_limit)
    life_deduction = min(term, TAX_RULES["life_cap"])
    taxable = max(0.0, income - TAX_RULES["old_standard_deduction"] - TAX_RULES["life_cap"] - health_deduction)
    rate = 0.0 if taxable <= TAX_RULES["old_rebate_limit"] else \
        _bracket(OLD_SLABS, taxable) * (1 + _bracket(SURCHARGE, taxable)) * (1 + TAX_RULES["cess"])
    return {"year": TAX_RULES["year"], "marginal_rate_pct": jround(rate * 1000) / 10, "health_deduction": health_deduction,
            "health_saving": jround(health_deduction * rate), "life_deduction": life_deduction,
            "life_saving_up_to": jround(life_deduction * rate), "health_above_limit": health + parents - health_deduction}


def _rating(score: float) -> str:
    return "Optimal" if score >= 85 else "Adequate" if score >= 65 else "Vulnerable" if score >= 40 else "High Risk"


def build_strategy(p: ProtectionProfile) -> dict[str, Any]:
    """The household's full protection picture: needs, gaps, prices, a 0-100 score and findings, most urgent first."""
    tobacco = is_tobacco(p.lifestyle_risks)
    working_years = max(1, int(ASSUMPTIONS["retirement_age"]) - p.age)
    home = household_of(p)
    in_education = sum(1 for a in home["children"] + home["siblings"] if a is None or a < EDUCATION_AGE_LIMIT)
    floater_children = sum(1 for a in home["children"] if a is None or a < 25)  # parents need their own senior policy

    # Life
    replaced = income_to_replace(p.income, p.spouse_income, p.monthly_expenses * 12)
    liabilities = p.home_loan + p.other_loans
    hlv = human_life_value(replaced, working_years, ASSUMPTIONS["salary_growth"]) \
        if (home["count"] > 0 or liabilities > 0) and replaced > 0 else 0  # nobody relies on it and no debts to clear
    education = in_education * ASSUMPTIONS["education_corpus_per_child"]
    gross_need = hlv + liabilities + education
    savings_applied = min(p.liquid_savings, gross_need)
    life_need = gross_need - savings_applied
    life_gap = max(0.0, life_need - p.existing_life_cover)

    # Health: the user's own conditions count as a chronic condition on the family policy
    adults = 2 if p.marital_status == "Married" else 1
    risks = [*p.lifestyle_risks, "Chronic Condition"] if p.health_conditions else p.lifestyle_risks
    health = plan_health_cover(adults, floater_children, p.city_tier, p.existing_health_cover, risks, p.age)
    health_gap = health["personal_cover_needed"]

    parents_health = None
    if home["parents"]:
        eldest = max(home["parents"])
        plan = plan_health_cover(len(home["parents"]), 0, p.city_tier, p.parents_health_cover, [], eldest)
        gap = plan["personal_cover_needed"]
        parents_health = {"count": len(home["parents"]), "eldest_age": eldest, "recommended_cover": plan["recommended_cover"],
                          "existing": p.parents_health_cover, "gap": gap,
                          "estimated_annual_premium": jround(gap / 100000 * health_rate_per_lakh(eldest, p.city_tier), 100)}
    parents_premium = parents_health["estimated_annual_premium"] if parents_health else 0

    # Plans that close the gaps, health first: the term choice depends on what is left of the budget
    annual_expenses = p.monthly_expenses * 12
    budget = jround(p.income * ASSUMPTIONS["premium_budget_share"], 100)
    gp = health["gap_plan"]
    term_id, term_cover, term_premium = None, 0.0, 0.0
    if life_gap > 0:
        term_cover = round_up_to(life_gap, 500000)
        basic = term_cover / 100000 * term_rate_per_lakh(p.age, tobacco) * medical_loading(p)
        riders = home["count"] > 0 and basic * STRUCTURE["term_riders"] + gp["annual_premium"] + parents_premium <= budget
        term_id = "TL-RIDERS" if riders else "TL-BASIC"
        term_premium = jround(basic * STRUCTURE["term_riders"] if riders else basic, 100)
    picks = {"term_id": term_id, "term_cover": term_cover, "term_premium": term_premium,
             "health_id": gp["id"], "health_cover": gp["cover"], "health_premium": gp["annual_premium"]}
    total_premium = term_premium + gp["annual_premium"] + parents_premium

    def pct(a: float, b: float) -> float:
        return jround(a / b * 1000) / 10 if b > 0 else 0

    annual_emi = p.loan_emi * 12
    surplus = p.income - annual_expenses - annual_emi - total_premium

    def supplementary(kind: Literal["critical_illness", "personal_accident"], existing: float) -> dict[str, float]:
        recommended = suggested_cover(kind, p.income)
        return {"recommended": recommended, "existing": existing, "gap": max(0.0, recommended - existing)}

    ci = supplementary("critical_illness", p.existing_ci_cover)
    pa = supplementary("personal_accident", p.existing_pa_cover)

    def ratio(c: dict[str, float]) -> float:
        return min(1, c["existing"] / c["recommended"]) if c["recommended"] > 0 else 1

    # Score: 55% life, 35% health (family and parents together), 5% each critical illness and accident
    life_ratio = min(1, p.existing_life_cover / life_need) if life_need > 0 else 1
    health_ratio = min(1, (p.existing_health_cover + (parents_health["existing"] if parents_health else 0))
                       / (health["recommended_cover"] + (parents_health["recommended_cover"] if parents_health else 0)))
    score = jround((life_ratio * 0.55 + health_ratio * 0.35 + ratio(ci) * 0.05 + ratio(pa) * 0.05) * 100)

    insights: list[dict[str, Any]] = []

    def add(severity: str, code: str, title: str, detail: str) -> None:
        insights.append({"severity": severity, "code": code, "title": title, "detail": detail})

    if life_gap > 0:
        add("critical" if life_ratio < 0.5 else "warning", "life_gap", f"Life cover gap of {inr(life_gap)}",
            f"Your family would need about {inr(life_need)} (income replacement {inr(hlv)}"
            f"{' after your partner' + chr(39) + 's income' if p.spouse_income > 0 else ''}, loans {inr(liabilities)}, "
            f"education {inr(education)}{f', less {inr(savings_applied)} of savings' if savings_applied > 0 else ''}) "
            f"but you hold {inr(p.existing_life_cover)}. The recommended term plan for the gap costs about {inr(term_premium)} a year.")
    if health_gap > 0:
        add("critical" if p.existing_health_cover / health["recommended_cover"] < 0.5 else "warning", "health_gap",
            f"Health cover gap of {inr(health_gap)}",
            f"A {adults + floater_children}-member family in {p.city_tier} needs about {inr(health['recommended_cover'])} "
            f"of personal health cover; you hold {inr(p.existing_health_cover)}.")
    if "Group Term Life" in p.employer_benefits:
        add("info", "employer_life", "Employer life cover is not portable",
            "Group term life ends when you leave the job, so it is not counted towards your life cover.")
    if "Group Health" in p.employer_benefits:
        add("info", "employer_health", "Employer health cover is not portable",
            "Group health insurance ends with the job and is not counted towards your own health cover. Keep a personal "
            "policy so you stay covered between jobs and after retirement.")
    if tobacco:
        add("warning", "tobacco", "Tobacco use increases premiums",
            "Term premiums are roughly 80% higher for tobacco users. Quitting for 12+ months can qualify you for non-smoker rates.")
    loading, bmi = medical_loading(p), bmi_of(p)
    if p.health_conditions or loading > 1:
        names = [CONDITION_LABELS[c] for c in p.health_conditions]
        listed = f"{', '.join(names[:-1])} and {names[-1]}" if len(names) > 1 else (names[0] if names else "")
        severe = any(c in SEVERE_CONDITIONS for c in p.health_conditions)
        loading_pct = jround((loading - 1) * 100)
        weight = f"a BMI of {_num(bmi)}" if bmi is not None and (bmi >= 30 or bmi < 18.5) else ""
        declare = " and ".join(x for x in (listed, weight) if x)
        add("warning", "medical", "Declare your health conditions",
            f"Tell insurers about your {declare}: non-disclosure is a leading reason claims are rejected, even years later. "
            f"Expect medical tests{f' and term and critical-illness premiums about {loading_pct}% above standard rates (included in these estimates)' if loading_pct > 0 else ''}."
            + (" A new health policy covers these conditions only after a waiting period of up to 3 years; some plans shorten it for an extra premium." if p.health_conditions else "")
            + (" Heart disease or cancer history can lead insurers to postpone or decline cover: apply to more than one, and keep any employer group cover." if severe else ""))
    if any("hobb" in r.lower() for r in p.lifestyle_risks):
        add("info", "hobbies", "Declare high-risk hobbies",
            "Undeclared hazardous activities are a common reason for claim rejection; check exclusions before buying.")
    emergency = p.monthly_expenses * ASSUMPTIONS["emergency_fund_months"]
    if emergency > 0 and p.liquid_savings < emergency:
        add("warning", "emergency_fund", "Emergency fund below 6 months",
            f"Savings of {inr(p.liquid_savings)} cover {p.liquid_savings / p.monthly_expenses:.1f} months of expenses. Aim for "
            f"{inr(emergency)} before long-term investing; it pays for waiting periods and deductibles insurance won't.")
    if pct(annual_expenses, p.income) > 60:
        add("warning", "expense_ratio", "High expense ratio",
            f"Living expenses take {_num(pct(annual_expenses, p.income))}% of gross income, leaving little room for premiums and savings.")
    if liabilities > p.income * 3:
        add("warning", "debt_load", "High debt load",
            f"Outstanding loans are {liabilities / max(1, p.income):.1f}x annual income. Make sure life cover clears them in full.")
    missing = [x for x in (f"critical illness cover ({inr(ci['gap'])} short)" if ci["gap"] > 0 else "",
                           f"accident & disability cover ({inr(pa['gap'])} short)" if pa["gap"] > 0 else "") if x]
    if missing and p.income > 0:
        add("info", "income_protection", "Income protection beyond death",
            f"Term life pays only on death and health insurance only covers bills. Consider {' and '.join(missing)}: "
            "lump sums that replace income if illness or an accident stops you working.")
    max_emi = ASSUMPTIONS["max_emi_share"] * 100
    if pct(annual_emi, p.income) > max_emi:
        add("warning", "emi_share", f"Loan repayments take {_num(pct(annual_emi, p.income))}% of income",
            f"EMIs of {inr(p.loan_emi)} a month are above the {_num(max_emi)}% most lenders allow. Avoid new loans, and keep "
            f"term cover at least equal to the outstanding {inr(liabilities)}.")
    if surplus < 0 and p.income > 0:
        add("critical", "over_income", "Expenses, EMIs and premiums exceed income",
            f"After {inr(annual_expenses)} of expenses and {inr(annual_emi)} of EMIs a year, the recommended {inr(total_premium)} "
            f"of premiums leaves you {inr(-surplus)} short. Cover term life first and review expenses before adding more.")
    if total_premium > budget > 0:
        add("warning", "over_budget", "Closing every gap exceeds a 10% premium budget",
            f"Estimated {inr(total_premium)} a year versus a {inr(budget)} budget. Prioritise term life first, then health.")
    if parents_health and parents_health["gap"] > 0:
        ph = parents_health
        who = f"Your parent (age {ph['eldest_age']})" if ph["count"] == 1 else f"Your {ph['count']} parents (eldest {ph['eldest_age']})"
        add("critical" if ph["existing"] == 0 else "warning", "parents_gap", f"Parents need {inr(ph['gap'])} more health cover",
            f"{who} should have their own senior health policy of about {inr(ph['recommended_cover'])}; they hold "
            f"{inr(ph['existing'])}. Expect about {inr(ph['estimated_annual_premium'])} a year, and check pre-existing "
            "disease waiting periods carefully.")
    if home["count"] > 0 and p.marital_status == "Single":
        add("info", "sole_provider", "Sole provider for dependents",
            "With no partner income, nominate a guardian and consider a monthly-income payout option on the term plan.")
    if all(i["severity"] == "info" for i in insights):
        insights.insert(0, {"severity": "info", "code": "on_track", "title": "Protection is on track",
                            "detail": "Your cover meets the estimated need. Review it yearly and after major life events."})
    insights.sort(key=lambda i: {"critical": 0, "warning": 1, "info": 2}[i["severity"]])  # stable, like JS sort

    return {
        "life": {"human_life_value": hlv, "annual_income_replaced": jround(replaced), "liabilities": liabilities,
                 "education_corpus": education, "savings": savings_applied, "total_need": life_need,
                 "existing": p.existing_life_cover, "gap": life_gap, "estimated_annual_premium_for_gap": term_premium},
        "health": {**health, "existing": p.existing_health_cover, "gap": health_gap},
        "critical_illness": ci,
        "personal_accident": pa,
        "parents_health": parents_health,
        "household": {"children": len(home["children"]), "parents": len(home["parents"]), "siblings": len(home["siblings"]),
                      "spouse_dependent": home["spouse_dependent"], "dependents": home["count"]},
        "affordability": {
            "annual_income": p.income, "annual_expenses": annual_expenses, "expense_ratio": pct(annual_expenses, p.income),
            "liability_to_income": jround(liabilities / p.income * 10) / 10 if p.income > 0 else 0,
            "annual_emi": annual_emi, "emi_to_income_ratio": pct(annual_emi, p.income), "annual_surplus": surplus,
            "premium_budget": budget, "estimated_annual_premium": total_premium,
            "premium_to_income_ratio": pct(total_premium, p.income), "emergency_fund_target": emergency,
            "tax": premium_tax(p.income, p.age, term_premium, gp["annual_premium"], parents_premium,
                               parents_health["eldest_age"] if parents_health else None),
        },
        "score": score,
        "rating": _rating(score),
        "insights": insights,
        "picks": picks,
        "assumptions": ASSUMPTIONS,
    }
