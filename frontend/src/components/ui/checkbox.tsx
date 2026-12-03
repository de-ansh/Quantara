import * as React from "react"
import { Check } from "lucide-react"
import { cn } from "@/lib/utils"

interface CheckboxProps extends Omit<React.InputHTMLAttributes<HTMLInputElement>, "type" | "onChange"> {
    checked: boolean
    onCheckedChange: (checked: boolean) => void
    /** Clicking the label toggles it too. */
    label?: React.ReactNode
    /** Second line under the label. */
    description?: React.ReactNode
}

/** A styled checkbox. It is a real (visually restyled) checkbox input, so forms, labels and screen readers work as usual. */
export const Checkbox = React.forwardRef<HTMLInputElement, CheckboxProps>(({ checked, onCheckedChange, label, description, className, disabled, ...props }, ref) => {
    const box = (
        <span className="relative inline-flex size-4 shrink-0">
            <input ref={ref} type="checkbox" checked={checked} disabled={disabled} onChange={e => onCheckedChange(e.target.checked)}
                className="peer absolute inset-0 m-0 cursor-pointer appearance-none rounded border border-input bg-background shadow-sm transition-colors checked:border-primary checked:bg-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background disabled:cursor-not-allowed disabled:opacity-50"
                {...props} />
            <Check className="pointer-events-none absolute inset-0 m-auto size-3 text-primary-foreground opacity-0 peer-checked:opacity-100" strokeWidth={3} aria-hidden="true" />
        </span>
    )
    if (!label) return <span className={className}>{box}</span>
    return (
        <label className={cn("flex items-start gap-2.5 text-sm text-foreground", disabled ? "cursor-not-allowed opacity-60" : "cursor-pointer", className)}>
            <span className="mt-0.5 flex">{box}</span>
            <span className="min-w-0 flex-1 space-y-0.5">
                <span className="block">{label}</span>
                {description && <span className="block text-xs text-muted-foreground">{description}</span>}
            </span>
        </label>
    )
})
Checkbox.displayName = "Checkbox"
