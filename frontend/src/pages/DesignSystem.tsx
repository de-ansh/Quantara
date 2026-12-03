import { useState, type ReactNode } from "react"
import { Bell, Download, Inbox, Plus, Trash2 } from "lucide-react"
import PageHeader from "@/components/PageHeader"
import Panel from "@/components/Panel"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Checkbox } from "@/components/ui/checkbox"
import { Amount, Change, Stat } from "@/components/ui/data"
import { EmptyState, Notice, Skeleton, SkeletonRows } from "@/components/ui/feedback"
import { Field, Input, InputGroup, Textarea } from "@/components/ui/field"
import { Select } from "@/components/ui/select"
import { Switch } from "@/components/ui/switch"
import { Table, TBody, Td, Th, THead, Tr } from "@/components/ui/table"
import { Segmented, TabPanel, Tabs } from "@/components/ui/tabs"
import { Tip } from "@/components/ui/tooltip"
import { useSort } from "@/hooks/useSort"
import { verdictTone } from "@/lib/tone"

const ROWS = [
    { ticker: "EXAMPLE1", name: "Example Industries", price: 1335.7, change: -0.99, verdict: "Hold", value: 26714 },
    { ticker: "EXAMPLE2", name: "Example Bank", price: 862, change: 0.45, verdict: "Buy", value: 21550 },
    { ticker: "EXAMPLE3", name: "Example Consumer", price: 299, change: -1.48, verdict: "Avoid", value: 17940 },
]
type Col = "name" | "price" | "change" | "value"

function Row({ title, children }: { title: string; children: ReactNode }) {
    return (
        <div className="grid gap-3 border-t border-border py-5 first:border-0 md:grid-cols-[180px_1fr]">
            <h3 className="text-sm font-medium text-muted-foreground">{title}</h3>
            <div className="flex flex-wrap items-start gap-3">{children}</div>
        </div>
    )
}

/** Every UI component in its states, for review and browser tests. Development builds only. */
export default function DesignSystem() {
    const [tab, setTab] = useState<"one" | "two">("one")
    const [period, setPeriod] = useState<"1M" | "6M" | "1Y" | "5Y">("1Y")
    const [city, setCity] = useState<string>()
    const [agree, setAgree] = useState(true)
    const [alerts, setAlerts] = useState(false)
    const [notice, setNotice] = useState(true)
    const { rows, header } = useSort<(typeof ROWS)[number], Col>(ROWS, (r, k) => r[k], { key: "value", dir: "desc" })

    return (
        <div className="mx-auto max-w-5xl space-y-6 p-4 md:p-6">
            <PageHeader title="Design system" description="Every component in its states. Pages are built only from these." />

            <Panel id="ds-buttons" title="Buttons">
                <div className="px-4 pb-2">
                    <Row title="Variants">
                        <Button>Save plan</Button><Button variant="outline">Compare</Button><Button variant="secondary">Secondary</Button>
                        <Button variant="ghost">Ghost</Button><Button variant="destructive"><Trash2 />Delete</Button><Button variant="link">Link</Button>
                    </Row>
                    <Row title="Sizes">
                        <Button size="xs">Extra small</Button><Button size="sm">Small</Button><Button>Default</Button><Button size="lg">Large</Button>
                        <Tip label="Download CSV"><Button size="icon" variant="outline" aria-label="Download CSV"><Download /></Button></Tip>
                        <Button size="icon-sm" variant="ghost" aria-label="Notifications"><Bell /></Button>
                    </Row>
                    <Row title="States"><Button loading>Saving</Button><Button disabled>Disabled</Button><Button variant="outline"><Plus />With icon</Button></Row>
                </div>
            </Panel>

            <Panel id="ds-forms" title="Form controls">
                <div className="grid gap-4 p-4 sm:grid-cols-2">
                    <Field label="Portfolio name"><Input placeholder="Long term" /></Field>
                    <Field label="Monthly SIP" hint="₹ a month" description="What you invest each month."><InputGroup prefix="₹" type="number" inputMode="numeric" placeholder="20000" /></Field>
                    <Field label="Annual return" hint="%"><InputGroup suffix="%" type="number" defaultValue={12} /></Field>
                    <Field label="City" error={city ? undefined : "Choose your city"}>
                        <Select value={city} onValueChange={setCity} placeholder="Choose a city" options={[
                            { value: "t1", label: "Tier 1 (Metro)", description: "Mumbai, Delhi, Bengaluru…" },
                            { value: "t2", label: "Tier 2 (Emerging Metro)" }, { value: "t3", label: "Tier 3 (Urban Center)" }]} />
                    </Field>
                    <Field label="Notes" className="sm:col-span-2"><Textarea placeholder="Anything to remember" /></Field>
                    <Checkbox checked={agree} onCheckedChange={setAgree} label="Include funds" description="Counts mutual funds in the mix" />
                    <Switch checked={alerts} onCheckedChange={setAlerts} label="Price alerts" description="Notify me when a stock crosses a level" />
                </div>
            </Panel>

            <Panel id="ds-nav" title="Tabs and toggles">
                <div className="space-y-6 p-4">
                    <Tabs label="Example sections" value={tab} onValueChange={setTab} items={[{ value: "one", label: "Overview" }, { value: "two", label: "Holdings", count: 5 }]}>
                        <TabPanel value="one"><p className="text-sm text-muted-foreground">First tab's content.</p></TabPanel>
                        <TabPanel value="two"><p className="text-sm text-muted-foreground">Second tab's content.</p></TabPanel>
                    </Tabs>
                    <Segmented label="Chart period" value={period} onValueChange={setPeriod} items={(["1M", "6M", "1Y", "5Y"] as const).map(v => ({ value: v, label: v }))} />
                </div>
            </Panel>

            <Panel id="ds-data" title="Data">
                <div className="space-y-5 p-4">
                    <div className="grid gap-6 sm:grid-cols-3">
                        <Stat size="lg" label="Your money" value={<Amount value={103481} />} sub={<Change value={-0.66} arrow />} />
                        <Stat label="Gain or loss so far" value={<Amount value={-36169} signed />} sub={<Change value={-25.9} />} />
                        <Stat label="Invested" value={<Amount value={139650} />} />
                    </div>
                    <div className="flex flex-wrap gap-2">
                        {(["Buy", "Hold", "Avoid"] as const).map(v => <Badge key={v} variant={verdictTone(v)}>{v}</Badge>)}
                        <Badge variant="info" dot>Live</Badge><Badge>NSE</Badge>
                    </div>
                </div>
                <Table label="Example holdings">
                    <THead><tr>
                        <Th sticky {...header("name")}>Stock</Th><Th numeric {...header("price")}>Price</Th>
                        <Th numeric {...header("change")}>Today</Th><Th>Verdict</Th><Th numeric {...header("value")}>Value</Th>
                    </tr></THead>
                    <TBody>
                        {rows.map(r => (
                            <Tr key={r.ticker}>
                                <Td sticky><span className="font-medium text-foreground">{r.ticker}</span> <span className="text-muted-foreground">{r.name}</span></Td>
                                <Td numeric><Amount value={r.price} /></Td><Td numeric><Change value={r.change} /></Td>
                                <Td><Badge variant={verdictTone(r.verdict)}>{r.verdict}</Badge></Td><Td numeric><Amount value={r.value} /></Td>
                            </Tr>
                        ))}
                    </TBody>
                </Table>
            </Panel>

            <Panel id="ds-feedback" title="Feedback">
                <div className="space-y-3 p-4">
                    {notice && <Notice tone="info" onDismiss={() => setNotice(false)}>Verdicts assume a moderate risk profile. <a href="/account">Set your own</a>.</Notice>}
                    <Notice tone="warning" title="NSE data unavailable">Index levels will be back when NSE answers again.</Notice>
                    <Notice tone="error" title="Couldn't save">Check the numbers and try again.</Notice>
                    <Notice tone="success">Plan saved.</Notice>
                    <EmptyState icon={Inbox} title="No portfolios yet" action={<Button size="sm"><Plus />Add a portfolio</Button>}>Import holdings from Kite, Coin or Groww to see your plan.</EmptyState>
                    <div className="flex items-center gap-3"><Skeleton className="size-10 rounded-full" /><Skeleton className="h-4 w-48" /></div>
                    <SkeletonRows rows={2} className="p-0" />
                </div>
            </Panel>
        </div>
    )
}
