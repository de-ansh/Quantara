import { useState } from "react"
import { FileText } from "lucide-react"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/field"
import api, { apiErrorDetail } from "@/lib/api"
import { useRefreshResearch } from "@/hooks/useResearch"
import { timeAgo } from "@/lib/utils"

interface Filing {
    url: string | null
    updated_at: string | null
    chars: number
}

/** Link an earnings filing (PDF, call recording, or a company page listing them) as research context. */
export default function FilingCard({ ticker }: { ticker: string }) {
    const queryClient = useQueryClient()
    const refreshReport = useRefreshResearch(ticker)
    const [url, setUrl] = useState("")
    const key = ["filing", ticker]

    const { data: filing } = useQuery({
        queryKey: key,
        queryFn: async () => (await api.get<Filing>(`/stocks/${ticker}/filing`)).data,
        enabled: !!ticker,
    })

    const onChanged = (data: Filing) => {
        queryClient.setQueryData(key, data)
        setUrl("")
        refreshReport.mutate()
    }
    const save = useMutation({
        mutationFn: async () => (await api.put<Filing>(`/stocks/${ticker}/filing`, { url })).data,
        onSuccess: onChanged,
    })
    const clear = useMutation({
        mutationFn: async () => {
            await api.delete(`/stocks/${ticker}/filing`)
            return { url: null, updated_at: null, chars: 0 }
        },
        onSuccess: onChanged,
    })

    return (
        <section aria-labelledby="filing-heading" className="rounded-xl border border-border/60 bg-card">
            <div className="flex items-center gap-2 border-b border-border px-4 pt-3 pb-2">
                <FileText className="text-muted-foreground size-4" aria-hidden="true" />
                <h2 id="filing-heading" className="text-sm font-semibold text-foreground">Earnings-call transcript</h2>
            </div>
            <div className="p-4 space-y-3 text-sm">
                <p className="text-muted-foreground">
                    The research reads the latest transcript. New NSE/BSE transcripts are added automatically; you can also paste a
                    PDF, an MP3 recording (transcribed in about a minute) or the company's transcript page.
                </p>
                {filing?.url && (
                    <div className="space-y-1">
                        <a href={filing.url} target="_blank" rel="noreferrer" className="block truncate text-primary hover:underline">
                            {filing.url}
                        </a>
                        <div className="flex items-center justify-between text-muted-foreground">
                            <span>{filing.updated_at && `Added ${timeAgo(filing.updated_at)}`}</span>
                            <Button variant="ghost" size="xs" className="text-q-risk-high hover:text-q-risk-high" onClick={() => clear.mutate()} loading={clear.isPending}>Remove</Button>
                        </div>
                    </div>
                )}
                <form
                    onSubmit={(e) => {
                        e.preventDefault()
                        save.mutate()
                    }}
                    className="flex gap-2"
                >
                    <label htmlFor="filing-url" className="sr-only">Filing, recording or transcript page URL</label>
                    <Input id="filing-url" type="url" required placeholder="https://…/transcript.pdf or .mp3" value={url}
                        onChange={(e) => setUrl(e.target.value)} className="min-w-0 flex-1" />
                    <Button type="submit" loading={save.isPending}>{filing?.url ? "Replace" : "Add"}</Button>
                </form>
                <p role="status" className="text-muted-foreground">
                    {save.isError && <span role="alert" className="text-q-risk-high">{apiErrorDetail(save.error) ?? "Could not add that filing"}</span>}
                    {save.isPending && "Reading the filing (transcribing if it is a recording)…"}
                    {refreshReport.isPending && "Regenerating research with the filing…"}
                </p>
            </div>
        </section>
    )
}
