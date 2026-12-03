import { useState } from "react"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { BellPlus, X } from "lucide-react"
import { Button } from "@/components/ui/button"
import { InputGroup } from "@/components/ui/field"
import { Select } from "@/components/ui/select"
import { getCurrencySymbol } from "@/lib/currency"
import { timeAgo } from "@/lib/utils"
import api, { apiErrorDetail } from "@/lib/api"

interface PriceAlert {
    id: number
    ticker: string
    direction: "above" | "below"
    target_price: number
    triggered_at: string | null
    triggered_price: number | null
}

export default function PriceAlertForm({ ticker }: { ticker: string }) {
    const queryClient = useQueryClient()
    const key = ["priceAlerts", ticker]
    const [direction, setDirection] = useState<"above" | "below">("below")
    const [target, setTarget] = useState("")
    const sym = getCurrencySymbol(ticker)

    const { data: alerts = [] } = useQuery({
        queryKey: key,
        queryFn: async () => (await api.get<PriceAlert[]>("/alerts/price/", { params: { ticker } })).data,
        enabled: !!ticker,
    })
    const create = useMutation({
        mutationFn: async () =>
            (await api.post<PriceAlert>("/alerts/price/", { ticker, direction, target_price: Number(target) })).data,
        onSuccess: () => {
            setTarget("")
            queryClient.invalidateQueries({ queryKey: key })
        },
    })
    const remove = useMutation({
        mutationFn: async (id: number) => api.delete(`/alerts/price/${id}`),
        onSuccess: () => queryClient.invalidateQueries({ queryKey: key }),
    })

    return (
        <div className="space-y-2">
            <form
                onSubmit={(e) => { e.preventDefault(); if (Number(target) > 0) create.mutate() }}
                className="flex flex-wrap items-center gap-2 text-xs"
            >
                <BellPlus className="size-4 text-primary" aria-hidden="true" />
                <span className="text-muted-foreground">Alert me when price goes</span>
                <Select aria-label="Direction" size="sm" className="w-24" value={direction} onValueChange={setDirection}
                    options={[{ value: "below", label: "below" }, { value: "above", label: "above" }]} />
                <InputGroup prefix={sym} className="w-32" type="number" inputMode="decimal" min={0} step="any" required value={target}
                    onChange={e => setTarget(e.target.value)} aria-label="Target price" placeholder="0.00" />
                <Button type="submit" size="sm" loading={create.isPending}>Set alert</Button>
                {create.isError && <span role="alert" className="text-q-risk-high">{apiErrorDetail(create.error) ?? "Couldn't set the alert"}</span>}
            </form>
            {alerts.length > 0 && (
                <ul className="flex flex-wrap gap-2 text-[11px]">
                    {alerts.map(a => (
                        <li key={a.id} className="flex items-center gap-1 rounded-md border border-border py-0.5 pl-2 pr-0.5 tabular-nums">
                            <span className={a.triggered_at ? "text-muted-foreground line-through" : "text-foreground"}>
                                {a.direction} {sym}{a.target_price.toLocaleString()}
                            </span>
                            {a.triggered_at && (
                                <span className="text-q-warning no-underline">
                                    hit {sym}{a.triggered_price?.toLocaleString()} {timeAgo(a.triggered_at)}
                                </span>
                            )}
                            <Button variant="ghost" size="icon-sm" className="size-5" onClick={() => remove.mutate(a.id)} aria-label={`Delete alert ${a.direction} ${a.target_price}`}>
                                <X aria-hidden="true" />
                            </Button>
                        </li>
                    ))}
                </ul>
            )}
        </div>
    )
}
