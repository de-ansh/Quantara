import * as React from "react"
import { Slot } from "@radix-ui/react-slot"
import { cva, type VariantProps } from "class-variance-authority"
import { Loader2, Upload } from "lucide-react"
import { cn } from "@/lib/utils"

/** The one button. Variants: default (the page's main action), secondary/outline (everything else), ghost (toolbars),
 *  destructive (deletes), link (inline). Sizes: xs, sm, default, lg, and icon / icon-sm for icon-only (give aria-label). */
const buttonVariants = cva(
    "inline-flex items-center justify-center gap-2 whitespace-nowrap rounded-md font-medium transition-colors " +
    "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background " +
    "disabled:pointer-events-none disabled:opacity-50 [&_svg]:pointer-events-none [&_svg]:size-4 [&_svg]:shrink-0",
    {
        variants: {
            variant: {
                default: "bg-primary text-primary-foreground shadow-sm hover:bg-primary/90",
                destructive: "bg-destructive text-destructive-foreground shadow-sm hover:bg-destructive/90",
                outline: "border border-border bg-card text-foreground shadow-sm hover:bg-muted",
                secondary: "bg-secondary text-secondary-foreground hover:bg-secondary/80",
                ghost: "text-muted-foreground hover:bg-muted hover:text-foreground",
                link: "h-auto px-0 text-primary underline-offset-4 hover:underline",
            },
            size: {
                xs: "h-7 rounded px-2 text-xs [&_svg]:size-3.5",
                sm: "h-8 px-3 text-sm",
                default: "h-9 px-4 text-sm",
                lg: "h-11 px-6 text-base",
                icon: "size-9",
                "icon-sm": "size-8",
            },
        },
        defaultVariants: { variant: "default", size: "default" },
    }
)

export interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement>, VariantProps<typeof buttonVariants> {
    asChild?: boolean
    /** Shows a spinner and disables the button while an action runs. */
    loading?: boolean
}

const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
    ({ className, variant, size, asChild = false, loading = false, disabled, children, type, ...props }, ref) => {
        const Comp = asChild ? Slot : "button"
        return (
            <Comp
                ref={ref}
                className={cn(buttonVariants({ variant, size, className }))}
                disabled={asChild ? undefined : disabled || loading}
                aria-busy={loading || undefined}
                type={asChild ? undefined : type ?? "button"}
                {...props}
            >
                {asChild ? children : <>{loading && <Loader2 className="animate-spin" aria-hidden="true" />}{children}</>}
            </Comp>
        )
    }
)
Button.displayName = "Button"

/** A button that opens the file picker. The input stays real (sr-only) so it is focusable and labelled;
 *  it is cleared after each pick, so choosing the same file again still fires. */
function FileButton({ onFiles, accept, multiple, label, inputLabel, loading, disabled, variant = "outline", size = "sm", className }: {
    onFiles: (files: FileList) => void; accept?: string; multiple?: boolean; label: React.ReactNode; inputLabel: string
    loading?: boolean; disabled?: boolean; variant?: ButtonProps["variant"]; size?: ButtonProps["size"]; className?: string
}) {
    const off = disabled || loading
    return (
        <label className={cn(buttonVariants({ variant, size }), "cursor-pointer focus-within:ring-2 focus-within:ring-ring", off && "pointer-events-none opacity-60", className)}>
            {loading ? <Loader2 className="animate-spin" aria-hidden="true" /> : <Upload aria-hidden="true" />}{label}
            <input type="file" accept={accept} multiple={multiple} className="sr-only" aria-label={inputLabel} disabled={off}
                onChange={e => { const files = e.target.files; if (files?.length) onFiles(files); e.target.value = "" }} />
        </label>
    )
}

// eslint-disable-next-line react-refresh/only-export-components
export { Button, buttonVariants, FileButton }
