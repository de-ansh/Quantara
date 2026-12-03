import * as RTooltip from "@radix-ui/react-tooltip"
import type { ReactNode } from "react"

/** A short label on hover or keyboard focus, for icon buttons and terse figures. Not for anything the user must read:
 *  it isn't shown on touch screens. */
export function Tip({ label, children, side = "top" }: { label: ReactNode; children: ReactNode; side?: "top" | "bottom" | "left" | "right" }) {
    return (
        <RTooltip.Provider delayDuration={300}>
            <RTooltip.Root>
                <RTooltip.Trigger asChild>{children}</RTooltip.Trigger>
                <RTooltip.Portal>
                    <RTooltip.Content side={side} sideOffset={6} className="z-50 max-w-xs rounded-md bg-foreground px-2 py-1 text-xs text-background shadow-md data-[state=delayed-open]:animate-in data-[state=delayed-open]:fade-in-0">
                        {label}
                        <RTooltip.Arrow className="fill-foreground" />
                    </RTooltip.Content>
                </RTooltip.Portal>
            </RTooltip.Root>
        </RTooltip.Provider>
    )
}
