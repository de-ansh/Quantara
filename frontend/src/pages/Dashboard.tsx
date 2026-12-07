import { useState } from "react"
import { Link } from "react-router-dom"
import PageHeader from "@/components/PageHeader"
import MarketToday from "@/components/dashboard/MarketToday"
import NetWorth from "@/components/dashboard/NetWorth"
import ThisMonth from "@/components/dashboard/ThisMonth"
import GetStarted from "@/components/dashboard/GetStarted"
import SinceLastVisit from "@/components/dashboard/SinceLastVisit"
import WatchlistPanel from "@/components/dashboard/WatchlistPanel"
import SignalsPanel from "@/components/dashboard/SignalsPanel"
import IdeasPanel from "@/components/dashboard/IdeasPanel"
import { Notice } from "@/components/ui/feedback"
import { useUserProfile } from "@/hooks/useUserProfile"
import PortfolioUpdatesCard from "@/components/PortfolioUpdatesCard"
import TrackRecordCard from "@/components/TrackRecordCard"

const today = () => new Date().toLocaleDateString("en-IN", { weekday: "long", day: "numeric", month: "long" })
const HINT_KEY = "quantara-hide-risk-hint"

/** Answers, in order: how is my money and what do I do this month, what's new on what I hold, how is the market and
 *  what I follow, what could I look at. */
export default function Dashboard() {
    const { data: profile } = useUserProfile()
    const riskLevel = profile?.risk_level ?? "Moderate"
    const [hideHint, setHideHint] = useState(() => { try { return localStorage.getItem(HINT_KEY) === "1" } catch { return false } })
    const dismiss = () => { setHideHint(true); try { localStorage.setItem(HINT_KEY, "1") } catch { /* private window: shows again next visit */ } }

    return (
        <div className="mx-auto max-w-[1400px] space-y-6 p-4 md:p-6">
            <PageHeader title="Home" description={today()} />

            {profile && !profile.risk_level && !hideHint && (
                <Notice tone="info" onDismiss={dismiss}>
                    Verdicts and ideas assume a moderate risk profile. <Link to="/account">Set your own</Link> to tailor them.
                </Notice>
            )}

            <GetStarted />
            <SinceLastVisit />

            <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
                <div className="lg:col-span-2"><NetWorth /></div>
                <ThisMonth />
            </div>
            <PortfolioUpdatesCard />

            <div className="grid grid-cols-1 items-start gap-6 lg:grid-cols-3">
                <MarketToday />
                <div className="lg:col-span-2"><WatchlistPanel /></div>
            </div>

            <IdeasPanel riskLevel={riskLevel} />
            <div className="grid grid-cols-1 items-start gap-6 lg:grid-cols-2">
                <SignalsPanel />
                <TrackRecordCard />
            </div>
        </div>
    )
}
