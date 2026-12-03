import { Sparkles } from "lucide-react"
import Panel from "@/components/Panel"
import { Notice } from "@/components/ui/feedback"
import { Button } from "@/components/ui/button"
import { useWrittenPlan } from "@/hooks/useProtection"
import { cn } from "@/lib/utils"

const URGENCY = { high: "text-q-risk-high", medium: "text-foreground", low: "text-muted-foreground" } as const

/** The cover plan written out by the AI from the engine's own figures; generated on request, cached per household. */
export default function WrittenPlan() {
    const run = useWrittenPlan()
    const plan = run.data
    return (
        <Panel id="cover-written" title="Your plan, written out" description="The AI writes it from the figures above; it doesn't add any of its own."
            action={!plan && <Button variant="outline" size="sm" loading={run.isPending} onClick={() => run.mutate()}>
                {!run.isPending && <Sparkles className="text-primary" aria-hidden="true" />}{run.isPending ? "Writing…" : "Write my plan"}</Button>}>
            {run.isError ? <div className="px-4 pb-4"><Notice tone="error">Couldn't write it right now; try again in a minute.</Notice></div>
                : !plan ? <p className="px-4 pb-4 text-sm text-muted-foreground">Where you stand, what to do in order, and what to watch out for.</p> : (
                    <div className="space-y-4 px-4 pb-4 text-sm" aria-live="polite">
                        <p className="text-foreground">{plan.summary}</p>
                        <ol className="space-y-3">
                            {plan.priorities.map((x, i) => (
                                <li key={x.title} className="flex gap-3">
                                    <span className="w-5 shrink-0 tabular-nums text-muted-foreground">{i + 1}.</span>
                                    <div>
                                        <p className="font-medium text-foreground">{x.title} <span className={cn("text-xs font-normal", URGENCY[x.urgency])}>· {x.urgency} urgency</span></p>
                                        <p className="text-foreground">{x.action}</p>
                                        <p className="text-xs text-muted-foreground">{x.rationale}</p>
                                    </div>
                                </li>
                            ))}
                        </ol>
                        {plan.watchouts.length > 0 && (
                            <div><p className="text-xs font-medium text-foreground">Watch out for</p>
                                <ul className="list-disc space-y-0.5 pl-5 text-xs text-muted-foreground">{plan.watchouts.map(w => <li key={w}>{w}</li>)}</ul></div>
                        )}
                    </div>
                )}
        </Panel>
    )
}
