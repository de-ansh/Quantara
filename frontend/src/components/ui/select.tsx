import * as React from "react"
import * as RSelect from "@radix-ui/react-select"
import { Check, ChevronDown } from "lucide-react"
import { cn } from "@/lib/utils"

export interface SelectOption<V extends string = string> {
    value: V
    label: React.ReactNode
    /** Second line in the list, e.g. what the option means. */
    description?: React.ReactNode
    disabled?: boolean
}

interface SelectProps<V extends string> {
    value: V | undefined
    onValueChange: (value: V) => void
    options: readonly SelectOption<V>[]
    placeholder?: string
    id?: string
    disabled?: boolean
    className?: string
    size?: "sm" | "default"
    "aria-label"?: string
    "aria-describedby"?: string
    "aria-invalid"?: boolean
}

/** A styled dropdown with full keyboard support (arrows, type-to-find, Esc). Use inside <Field> or give it aria-label. */
export function Select<V extends string>({ value, onValueChange, options, placeholder = "Choose…", id, disabled, className, size = "default", ...aria }: SelectProps<V>) {
    return (
        <RSelect.Root value={value} onValueChange={v => onValueChange(v as V)} disabled={disabled}>
            <RSelect.Trigger id={id} {...aria}
                className={cn(
                    "flex w-full items-center justify-between gap-2 rounded-md border border-input bg-background px-3 text-left text-sm text-foreground shadow-sm transition-colors",
                    "focus-visible:outline-none focus-visible:border-primary focus-visible:ring-2 focus-visible:ring-ring/30 disabled:cursor-not-allowed disabled:opacity-50",
                    "data-[placeholder]:text-muted-foreground aria-[invalid=true]:border-q-risk-high",
                    size === "sm" ? "h-8" : "h-9", className)}>
                <span className="truncate"><RSelect.Value placeholder={placeholder} /></span>
                <RSelect.Icon><ChevronDown className="size-4 shrink-0 text-muted-foreground" aria-hidden="true" /></RSelect.Icon>
            </RSelect.Trigger>
            <RSelect.Portal>
                <RSelect.Content position="popper" sideOffset={4}
                    className="z-50 max-h-[min(var(--radix-select-content-available-height),20rem)] min-w-[var(--radix-select-trigger-width)] overflow-hidden rounded-md border border-border bg-popover text-popover-foreground shadow-lg data-[state=open]:animate-in data-[state=open]:fade-in-0">
                    <RSelect.Viewport className="p-1">
                        {options.map(o => (
                            <RSelect.Item key={o.value} value={o.value} disabled={o.disabled}
                                className="relative flex cursor-default select-none flex-col rounded-sm py-1.5 pl-8 pr-3 text-sm outline-none data-[highlighted]:bg-muted data-[disabled]:opacity-50">
                                <RSelect.ItemIndicator className="absolute left-2 top-2"><Check className="size-4 text-primary" aria-hidden="true" /></RSelect.ItemIndicator>
                                <RSelect.ItemText>{o.label}</RSelect.ItemText>
                                {o.description && <span className="text-xs text-muted-foreground">{o.description}</span>}
                            </RSelect.Item>
                        ))}
                    </RSelect.Viewport>
                </RSelect.Content>
            </RSelect.Portal>
        </RSelect.Root>
    )
}
