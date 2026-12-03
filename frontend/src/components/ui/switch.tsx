import * as RSwitch from "@radix-ui/react-switch"
import { useId, type ReactNode } from "react"
import { cn } from "@/lib/utils"

/** An on/off setting that takes effect immediately (for choices saved with a button, use a Checkbox). */
export function Switch({ checked, onCheckedChange, label, description, disabled, className }: {
    checked: boolean; onCheckedChange: (on: boolean) => void; label: ReactNode; description?: ReactNode; disabled?: boolean; className?: string
}) {
    const id = useId()
    return (
        <div className={cn("flex items-start justify-between gap-4", className)}>
            <label htmlFor={id} className={cn("space-y-0.5 text-sm", disabled ? "opacity-60" : "cursor-pointer")}>
                <span className="block font-medium text-foreground">{label}</span>
                {description && <span className="block text-xs text-muted-foreground">{description}</span>}
            </label>
            <RSwitch.Root id={id} checked={checked} onCheckedChange={onCheckedChange} disabled={disabled}
                className="relative inline-flex h-5 w-9 shrink-0 cursor-pointer items-center rounded-full border-2 border-transparent bg-input transition-colors data-[state=checked]:bg-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background disabled:cursor-not-allowed disabled:opacity-50">
                <RSwitch.Thumb className="block size-4 rounded-full bg-background shadow transition-transform data-[state=checked]:translate-x-4" />
            </RSwitch.Root>
        </div>
    )
}
