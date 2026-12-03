import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import apiClient from '@/lib/api';

export const CITY_TIERS = ['Tier 1 (Metro)', 'Tier 2 (Emerging Metro)', 'Tier 3 (Urban Center)'] as const;
export const HEALTH_CONDITIONS = {
    diabetes: 'Diabetes', hypertension: 'High blood pressure', heart: 'Heart disease', thyroid: 'Thyroid disorder',
    asthma: 'Asthma', cancer: 'Cancer history',
} as const;

export interface Dependent { relation: 'child' | 'parent' | 'sibling'; age: number }

/** The household the cover plan works from; money in rupees (income and loans a year, expenses and EMIs a month). */
export interface ProtectionProfile {
    age: number;
    income: number;
    dependents: number;
    marital_status: 'Single' | 'Married';
    occupation: string;
    city_tier: (typeof CITY_TIERS)[number];
    home_loan: number;
    other_loans: number;
    monthly_expenses: number;
    existing_life_cover: number;
    existing_health_cover: number;
    liquid_savings: number;
    spouse_income: number;
    spouse_age: number;
    dependent_details: Dependent[];
    parents_health_cover: number;
    loan_emi: number;
    existing_ci_cover: number;
    existing_pa_cover: number;
    home_loan_years_left: number;
    employer_benefits: string[];
    lifestyle_risks: string[];
    health_conditions: (keyof typeof HEALTH_CONDITIONS)[];
    height_cm: number;
    weight_kg: number;
}

export interface Cover { recommended: number; existing: number; gap: number }
export interface Insight { severity: 'critical' | 'warning' | 'info'; code: string; title: string; detail: string }

export interface Strategy {
    life: {
        human_life_value: number; annual_income_replaced: number; liabilities: number; education_corpus: number;
        savings: number; total_need: number; existing: number; gap: number; estimated_annual_premium_for_gap: number;
    };
    health: {
        recommended_cover: number; base_policy: number; super_top_up: number; existing: number; gap: number;
        gap_plan: { id: string | null; cover: number; annual_premium: number }; notes: string[];
    };
    critical_illness: Cover;
    personal_accident: Cover;
    parents_health: { count: number; eldest_age: number; recommended_cover: number; existing: number; gap: number; estimated_annual_premium: number } | null;
    affordability: {
        annual_income: number; premium_budget: number; estimated_annual_premium: number; premium_to_income_ratio: number;
        annual_surplus: number; emergency_fund_target: number;
        tax: { year: string; marginal_rate_pct: number; health_saving: number; life_saving_up_to: number };
    };
    score: number;
    rating: 'Optimal' | 'Adequate' | 'Vulnerable' | 'High Risk';
    insights: Insight[];
    picks: { term_id: string | null; term_cover: number; term_premium: number; health_id: string | null; health_cover: number; health_premium: number };
}

export interface Protection {
    profile: ProtectionProfile | null;
    saved_on: string | null;
    suggested: { age: number | null; monthly_expenses: number | null; liquid_savings: number | null };
    strategy: Strategy | null;
}

/** A new profile starts from what Quantara already knows: age and expenses from the retirement goal, savings from portfolios. */
export function startingProfile(p: Protection): ProtectionProfile {
    return p.profile ?? {
        age: p.suggested.age ?? 30, income: 0, dependents: 0, marital_status: 'Single', occupation: '', city_tier: 'Tier 1 (Metro)',
        home_loan: 0, other_loans: 0, monthly_expenses: p.suggested.monthly_expenses ?? 0, existing_life_cover: 0,
        existing_health_cover: 0, liquid_savings: p.suggested.liquid_savings ?? 0, spouse_income: 0, spouse_age: 0,
        dependent_details: [], parents_health_cover: 0, loan_emi: 0, existing_ci_cover: 0, existing_pa_cover: 0,
        home_loan_years_left: 0, employer_benefits: [], lifestyle_risks: [], health_conditions: [], height_cm: 0, weight_kg: 0,
    }
}

const KEY = ['protection'];

export const useProtection = () => useQuery({
    queryKey: KEY,
    queryFn: async () => (await apiClient.get<Protection>('/protection')).data,
});

export const useSaveProtection = () => {
    const queryClient = useQueryClient();
    return useMutation({
        mutationFn: async (profile: ProtectionProfile) => (await apiClient.put<Protection>('/protection', profile)).data,
        onSuccess: data => queryClient.setQueryData(KEY, data),
    });
};

/** ₹ in lakh and crore, as insurance is quoted: ₹2.68 Cr, ₹45.0L, ₹42,800. */
export function lakhs(value: number): string {
    const n = Math.abs(value);
    if (n >= 1e7) return `₹${(n / 1e7).toFixed(2)} Cr`;
    if (n >= 1e5) return `₹${(n / 1e5).toFixed(1)}L`;
    return `₹${Math.round(n).toLocaleString('en-IN')}`;
}
