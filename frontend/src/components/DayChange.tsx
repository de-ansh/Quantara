import { Change } from "@/components/ui/data"
import { cn } from "@/lib/utils"

/** Day change, e.g. "+1.24%"; renders nothing when unknown. */
export default function DayChange({ pct, className, arrow }: { pct: number | null | undefined; className?: string; arrow?: boolean }) {
    if (pct === null || pct === undefined) return null
    return <Change value={pct} arrow={arrow} className={cn("font-semibold", className)} />
}
