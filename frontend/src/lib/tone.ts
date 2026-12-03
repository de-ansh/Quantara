import type { BadgeProps } from "@/components/ui/badge"

/** The badge tone for a Buy / Hold / Avoid style call. */
export const verdictTone = (v: string | null | undefined): BadgeProps["variant"] =>
    v === "Buy" ? "positive" : v === "Avoid" ? "negative" : v === "Hold" ? "warning" : "neutral"
