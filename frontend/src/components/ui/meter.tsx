import { cn } from "@/lib/utils"

export interface Segment { label: string; pct: number; className: string; note?: string }

/** One bar split into parts that add to 100%, with a legend: an asset mix, a sector split. */
export function StackedBar({ segments, label, className }: { segments: Segment[]; label: string; className?: string }) {
    const shown = segments.filter(s => s.pct > 0)
    return (
        <div className={cn("space-y-2", className)}>
            <div role="img" aria-label={`${label}: ${segments.map(s => `${s.label} ${Math.round(s.pct)}%`).join(", ")}`}
                className="flex h-2 w-full gap-0.5 overflow-hidden rounded-full bg-muted">
                {shown.map(s => <span key={s.label} className={cn("h-full first:rounded-l-full last:rounded-r-full", s.className)} style={{ width: `${s.pct}%` }} />)}
            </div>
            <ul className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted-foreground" aria-hidden="true">
                {segments.map(s => (
                    <li key={s.label} className="flex items-center gap-1.5">
                        <span className={cn("size-2 rounded-full", s.className)} />
                        <span className="text-foreground">{s.label}</span> <span className="tabular-nums">{Math.round(s.pct)}%</span>
                        {s.note && <span>{s.note}</span>}
                    </li>
                ))}
            </ul>
        </div>
    )
}
