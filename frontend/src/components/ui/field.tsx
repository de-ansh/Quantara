import * as React from "react"
import { cn } from "@/lib/utils"

const CONTROL =
    "flex w-full rounded-md border border-input bg-background text-sm text-foreground shadow-sm transition-colors " +
    "placeholder:text-muted-foreground focus-visible:outline-none focus-visible:border-primary focus-visible:ring-2 focus-visible:ring-ring/30 " +
    "disabled:cursor-not-allowed disabled:opacity-50 aria-[invalid=true]:border-q-risk-high"

/** Text input. Numbers: type="number" with inputMode; amounts get tabular figures. */
export const Input = React.forwardRef<HTMLInputElement, React.InputHTMLAttributes<HTMLInputElement>>(({ className, type = "text", ...props }, ref) => (
    <input ref={ref} type={type} className={cn(CONTROL, "h-9 px-3", type === "number" && "tabular-nums", className)} {...props} />
))
Input.displayName = "Input"

export const Textarea = React.forwardRef<HTMLTextAreaElement, React.TextareaHTMLAttributes<HTMLTextAreaElement>>(({ className, ...props }, ref) => (
    <textarea ref={ref} className={cn(CONTROL, "min-h-20 px-3 py-2 leading-relaxed", className)} {...props} />
))
Textarea.displayName = "Textarea"

/** An input with fixed text before or after it, like "₹" or "%". */
export const InputGroup = React.forwardRef<HTMLInputElement, React.InputHTMLAttributes<HTMLInputElement> & { prefix?: React.ReactNode; suffix?: React.ReactNode }>(
    ({ prefix, suffix, className, ...props }, ref) => (
        <div className={cn("relative flex items-center", className)}>
            {prefix && <span className="pointer-events-none absolute left-3 text-sm text-muted-foreground">{prefix}</span>}
            <Input ref={ref} className={cn(prefix && "pl-7", suffix && "pr-9")} {...props} />
            {suffix && <span className="pointer-events-none absolute right-3 text-sm text-muted-foreground">{suffix}</span>}
        </div>
    ),
)
InputGroup.displayName = "InputGroup"

interface FieldProps {
    label: React.ReactNode
    /** Short note after the label: units, "optional". */
    hint?: React.ReactNode
    /** Shown under the control in red, and announced. */
    error?: React.ReactNode
    /** Longer help under the control. */
    description?: React.ReactNode
    className?: string
    /** The control; it receives id, aria-describedby and aria-invalid so the label and messages are tied to it. */
    children: React.ReactElement<{ id?: string; "aria-describedby"?: string; "aria-invalid"?: boolean }>
}

/** A labelled form control with optional hint, help and error, all wired up for screen readers. */
export function Field({ label, hint, error, description, className, children }: FieldProps) {
    const auto = React.useId()
    const id = children.props.id ?? auto
    const descId = description ? `${id}-desc` : undefined
    const errId = error ? `${id}-err` : undefined
    const describedBy = [children.props["aria-describedby"], descId, errId].filter(Boolean).join(" ") || undefined
    return (
        <div className={cn("flex flex-col gap-1.5", className)}>
            <label htmlFor={id} className="text-sm font-medium text-foreground">
                {label}{hint && <span className="ml-1.5 font-normal text-muted-foreground">{hint}</span>}
            </label>
            {React.cloneElement(children, { id, "aria-describedby": describedBy, "aria-invalid": error ? true : children.props["aria-invalid"] })}
            {description && <p id={descId} className="text-xs text-muted-foreground">{description}</p>}
            {error && <p id={errId} role="alert" className="text-xs text-q-risk-high">{error}</p>}
        </div>
    )
}

/** A search box: magnifier inside, and Esc clears it. Always give it an aria-label (or put it in a Field). */
export const SearchInput = React.forwardRef<HTMLInputElement, Omit<React.InputHTMLAttributes<HTMLInputElement>, "onChange"> & { value: string; onValueChange: (v: string) => void }>(
    ({ value, onValueChange, className, ...props }, ref) => (
        <div className={cn("relative", className)}>
            <svg aria-hidden="true" viewBox="0 0 24 24" className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round"><circle cx="11" cy="11" r="7" /><path d="m20 20-3.5-3.5" /></svg>
            <Input ref={ref} type="search" value={value} onChange={e => onValueChange(e.target.value)} onKeyDown={e => { if (e.key === "Escape" && value) { e.preventDefault(); onValueChange("") } }}
                className="pl-9 [&::-webkit-search-cancel-button]:hidden" {...props} />
        </div>
    ),
)
SearchInput.displayName = "SearchInput"
