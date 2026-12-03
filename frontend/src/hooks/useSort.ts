import { useMemo, useState } from "react"
import type { SortDir } from "@/components/ui/table"

/** Click a header to sort by it; click again to flip the order. Returns rows sorted by `get(row, key)`, nulls last. */
export function useSort<R, K extends string>(rows: readonly R[], get: (row: R, key: K) => number | string | null | undefined, initial?: { key: K; dir: Exclude<SortDir, null> }) {
    const [sort, setSort] = useState<{ key: K; dir: Exclude<SortDir, null> } | null>(initial ?? null)
    const sorted = useMemo(() => {
        if (!sort) return rows
        const m = sort.dir === "asc" ? 1 : -1
        return [...rows].sort((x, y) => {
            const a = get(x, sort.key), b = get(y, sort.key)
            if (a == null) return b == null ? 0 : 1
            if (b == null) return -1
            return (typeof a === "number" && typeof b === "number" ? a - b : String(a).localeCompare(String(b))) * m
        })
    }, [rows, sort, get])
    const header = (key: K) => ({
        sort: sort?.key === key ? sort.dir : null,
        onSort: () => setSort(s => (s?.key === key ? { key, dir: s.dir === "desc" ? "asc" : "desc" } : { key, dir: "desc" })),
    })
    return { rows: sorted, header }
}
