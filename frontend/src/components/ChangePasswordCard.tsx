import { useState } from "react"
import Panel from "@/components/Panel"
import { Button } from "@/components/ui/button"
import { Notice } from "@/components/ui/feedback"
import { Field, Input } from "@/components/ui/field"
import api, { apiErrorDetail } from "@/lib/api"
import { useAuth } from "@/context/AuthContext"

export default function ChangePasswordCard() {
    const { user, login } = useAuth()
    const [current, setCurrent] = useState("")
    const [next, setNext] = useState("")
    const [confirm, setConfirm] = useState("")
    const [saving, setSaving] = useState(false)
    const [message, setMessage] = useState<{ text: string; ok: boolean } | null>(null)

    const handleSubmit = async (e: React.FormEvent) => {
        e.preventDefault()
        if (next !== confirm) {
            setMessage({ text: "New passwords do not match.", ok: false })
            return
        }
        setSaving(true)
        setMessage(null)
        try {
            const { data } = await api.post<{ access_token: string }>("/auth/change-password", {
                current_password: current,
                new_password: next,
            })
            // Every other session was revoked; keep this one on the fresh tokens
            if (user) login(data.access_token, user)
            setCurrent("")
            setNext("")
            setConfirm("")
            setMessage({ text: "Password changed. Other sessions were signed out.", ok: true })
        } catch (err) {
            setMessage({ text: apiErrorDetail(err) ?? "Could not change password.", ok: false })
        } finally {
            setSaving(false)
        }
    }


    return (
        <Panel id="change-password" title="Change password" description={"Signs out all your other sessions."}>
            <div className="p-4">
                <form onSubmit={handleSubmit} className="grid grid-cols-1 md:grid-cols-3 gap-3 items-end">
                    <Field label="Current password">
                        <Input type="password" autoComplete="current-password" required value={current} onChange={e => setCurrent(e.target.value)} />
                    </Field>
                    <Field label="New password" hint="8+ characters">
                        <Input type="password" autoComplete="new-password" required minLength={8} value={next} onChange={e => setNext(e.target.value)} />
                    </Field>
                    <Field label="Confirm new password">
                        <Input type="password" autoComplete="new-password" required minLength={8} value={confirm} onChange={e => setConfirm(e.target.value)} />
                    </Field>
                    <div className="md:col-span-3 flex flex-wrap items-center justify-between gap-3">
                        <div className="min-w-0 flex-1">{message && <Notice tone={message.ok ? "success" : "error"}>{message.text}</Notice>}</div>
                        <Button type="submit" loading={saving}>Update password</Button>
                    </div>
                </form>
            </div>
        </Panel>
    )
}
