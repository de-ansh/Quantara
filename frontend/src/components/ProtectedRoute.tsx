import { Navigate, useLocation } from "react-router-dom"
import { useAuth } from "@/context/AuthContext"

interface ProtectedRouteProps {
    children: React.ReactNode
}

const SigningIn = () => (
    <div className="flex-1 flex items-center justify-center min-h-[50vh] text-muted-foreground text-sm">
        Signing you in…
    </div>
)

export default function ProtectedRoute({ children }: ProtectedRouteProps) {
    const { token, user, isLoading } = useAuth()
    const location = useLocation()

    if (isLoading) return <SigningIn />

    if (!token || !user) {
        return <Navigate to="/login" state={{ from: location }} replace />
    }

    return <>{children}</>
}

/** Sign-in and sign-up pages: someone already signed in goes on to where they were headed, else the dashboard. */
export function GuestRoute({ children }: ProtectedRouteProps) {
    const { token, user, isLoading } = useAuth()
    const location = useLocation()

    if (isLoading) return <SigningIn />
    if (token && user) {
        const from = (location.state as { from?: { pathname?: string } } | null)?.from?.pathname
        return <Navigate to={from && from !== location.pathname ? from : "/"} replace />
    }
    return <>{children}</>
}
