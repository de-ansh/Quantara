import * as SliderPrimitive from "@radix-ui/react-slider"
import { cn } from "@/lib/utils"

/** A single-value slider. Arrow keys step it; give it a label so screen readers name it. */
export function Slider({ value, onValueChange, min, max, step = 1, label, valueText, className }: {
    value: number; onValueChange: (v: number) => void; min: number; max: number; step?: number
    label: string; valueText?: string; className?: string
}) {
    return (
        <SliderPrimitive.Root value={[value]} onValueChange={([v]) => onValueChange(v)} min={min} max={max} step={step}
            className={cn("relative flex h-5 w-full touch-none select-none items-center", className)}>
            <SliderPrimitive.Track className="relative h-1.5 grow overflow-hidden rounded-full bg-muted">
                <SliderPrimitive.Range className="absolute h-full bg-primary" />
            </SliderPrimitive.Track>
            <SliderPrimitive.Thumb aria-label={label} aria-valuetext={valueText}
                className="block size-4 rounded-full border-2 border-primary bg-background shadow-sm transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring/40" />
        </SliderPrimitive.Root>
    )
}
