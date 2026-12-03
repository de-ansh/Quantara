import { useState } from "react"
import { QRCodeSVG } from "qrcode.react"
import { useQuery, useQueryClient } from "@tanstack/react-query"
import Panel from "@/components/Panel"
import { Button } from "@/components/ui/button"
import { Notice } from "@/components/ui/feedback"
import { Field, Input } from "@/components/ui/field"
import api, { apiErrorDetail } from "@/lib/api"

interface TwoFactorStatus {
    two_factor_enabled: boolean
    recovery_codes_left: number
}

export default function TwoFactorCard() {
    const queryClient = useQueryClient()
    const { data: status } = useQuery({
        queryKey: ["two-factor"],
        queryFn: async () => (await api.get<TwoFactorStatus>("/users/me")).data,
    })
    const [setup, setSetup] = useState<{ secret: string; otpauth_uri: string } | null>(null)
    const [recoveryCodes, setRecoveryCodes] = useState<string[] | null>(null)
    const [code, setCode] = useState("")
    const [password, setPassword] = useState("")
    const [busy, setBusy] = useState(false)
    const [error, setError] = useState<string | null>(null)

    const run = async (action: () => Promise<void>) => {
        setBusy(true)
        setError(null)
        try {
            await action()
        } catch (err) {
            setError(apiErrorDetail(err) ?? "Something went wrong. Please try again.")
        } finally {
            setBusy(false)
        }
    }
    const refreshStatus = () => queryClient.invalidateQueries({ queryKey: ["two-factor"] })

    const start = () => run(async () => {
        setSetup((await api.post<{ secret: string; otpauth_uri: string }>("/auth/2fa/setup")).data)
    })
    const enable = (e: React.FormEvent) => {
        e.preventDefault()
        run(async () => {
            const { data } = await api.post<{ recovery_codes: string[] }>("/auth/2fa/enable", { code })
            setRecoveryCodes(data.recovery_codes)
            setSetup(null)
            setCode("")
            await refreshStatus()
        })
    }
    const regenerate = () => run(async () => {
        const { data } = await api.post<{ recovery_codes: string[] }>("/auth/2fa/recovery-codes", { password, code })
        setRecoveryCodes(data.recovery_codes)
        setPassword("")
        setCode("")
        await refreshStatus()
    })
    const disable = (e: React.FormEvent) => {
        e.preventDefault()
        run(async () => {
            await api.post("/auth/2fa/disable", { password, code })
            setPassword("")
            setCode("")
            await refreshStatus()
        })
    }


    return (
        <Panel id="two-factor" title="Two-factor login" description={status?.two_factor_enabled
                    ? `On. ${status.recovery_codes_left} recovery codes left.`
                    : "Off. When on, sign-in also asks for a code from an authenticator app."}>
            <div className="p-4 space-y-4 text-sm">
                {recoveryCodes && (
                    <div className="space-y-2" role="status">
                        <p className="font-bold text-foreground">Save these recovery codes now.</p>
                        <p className="text-xs text-muted-foreground">
                            Each works once if you lose your phone. They won't be shown again, and any older codes no longer work.
                        </p>
                        <ul className="grid grid-cols-2 gap-2 font-mono text-xs bg-muted/40 p-3 rounded-sm">
                            {recoveryCodes.map((c) => <li key={c}>{c}</li>)}
                        </ul>
                        <Button size="sm" onClick={() => setRecoveryCodes(null)}>I've saved them</Button>
                    </div>
                )}

                {!recoveryCodes && !status?.two_factor_enabled && !setup && (
                    <Button onClick={start} disabled={!status} loading={busy}>Turn on</Button>
                )}

                {setup && (
                    <form onSubmit={enable} className="space-y-3">
                        <p className="text-xs text-muted-foreground">
                            Scan this with an authenticator app (Google Authenticator, 1Password, Authy…), then enter the code it shows.
                        </p>
                        <div className="inline-block bg-white p-2 rounded-sm">
                            <QRCodeSVG value={setup.otpauth_uri} size={168} title="Two-factor setup QR code" />
                        </div>
                        <p className="text-xs text-muted-foreground">
                            Can't scan? Enter this key: <code className="font-mono text-foreground break-all">{setup.secret}</code>
                        </p>
                        <Field label="Code from the app" className="max-w-xs">
                            <Input inputMode="numeric" autoComplete="one-time-code" required value={code} onChange={(e) => setCode(e.target.value)} className="tracking-widest tabular-nums" />
                        </Field>
                        <div className="flex gap-2">
                            <Button type="submit" loading={busy}>Confirm and turn on</Button>
                            <Button type="button" variant="outline" onClick={() => setSetup(null)}>Cancel</Button>
                        </div>
                    </form>
                )}

                {!recoveryCodes && status?.two_factor_enabled && (
                    <form onSubmit={disable} className="grid grid-cols-1 md:grid-cols-3 gap-3 items-end">
                        <Field label="Password">
                            <Input type="password" autoComplete="current-password" required value={password} onChange={(e) => setPassword(e.target.value)} />
                        </Field>
                        <Field label="App or recovery code">
                            <Input autoComplete="one-time-code" required value={code} onChange={(e) => setCode(e.target.value)} />
                        </Field>
                        <div className="flex gap-2">
                            <Button type="button" disabled={!password || !code} loading={busy} onClick={regenerate}>New recovery codes</Button>
                            <Button type="submit" variant="outline" disabled={busy}>Turn off</Button>
                        </div>
                        <p className="md:col-span-3 text-xs text-muted-foreground">
                            Enter your password and a code, then get a fresh set of recovery codes or turn two-factor off.
                        </p>
                    </form>
                )}

                {error && <Notice tone="error">{error}</Notice>}
            </div>
        </Panel>
    )
}
