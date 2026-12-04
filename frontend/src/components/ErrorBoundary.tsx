import { Component, type ErrorInfo, type ReactNode } from "react"
import { Button } from "@/components/ui/button"
import { isStaleBuildError, reloadOnce } from "@/lib/reloadOnce"
import { useLocation } from "react-router-dom"

interface State {
    error: Error | null
}

class Boundary extends Component<{ children: ReactNode }, State> {
    state: State = { error: null }

    static getDerivedStateFromError(error: Error): State {
        return { error }
    }

    componentDidCatch(error: Error, info: ErrorInfo) {
        if (isStaleBuildError(error) && reloadOnce()) return  // a deploy renamed this page's file: load the new build
        console.error("Page crashed:", error, info.componentStack)
    }

    render() {
        if (!this.state.error) return this.props.children
        return (
            <div role="alert" className="flex-1 flex flex-col items-center justify-center gap-3 p-10 text-center">
                <p className="text-sm font-bold text-foreground">This page hit an unexpected error.</p>
                <p className="text-xs text-muted-foreground max-w-md">{this.state.error.message}</p>
                <Button variant="outline" size="sm" onClick={() => window.location.reload()}>Reload</Button>
            </div>
        )
    }
}

/** Contains a page crash to that page (navigation keeps working) and resets on route change. */
export default function RouteErrorBoundary({ children }: { children: ReactNode }) {
    const { pathname } = useLocation()
    return <Boundary key={pathname}>{children}</Boundary>
}
