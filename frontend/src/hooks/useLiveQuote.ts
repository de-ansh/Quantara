import { useQuery } from '@tanstack/react-query';
import apiClient from '@/lib/api';
import { isIndianAsset } from '@/lib/currency';
import { useMarketStatus } from '@/hooks/useMarketStatus';

export interface LiveQuote {
    ticker: string;
    name: string | null;
    price: number | null;
    previous_close: number | null;
    change_pct: number | null;
    as_of: string | null; // when the price is from (UTC)
    live: boolean; // false: no fresh quote, the last stored price
}

const POLL_MS = 15_000; // the server caches each stock's quote for 15 s

/** The price right now; asks again every 15 s while the stock's market is open and this tab is visible. */
export const useLiveQuote = (ticker: string) => {
    const { data: market } = useMarketStatus();
    const open = (isIndianAsset(ticker) ? market?.india_market : market?.us_market)?.status === 'OPEN';
    const query = useQuery({
        queryKey: ['liveQuote', ticker],
        queryFn: async () => (await apiClient.get<LiveQuote>(`/stocks/${encodeURIComponent(ticker)}/quote`)).data,
        enabled: !!ticker,
        refetchInterval: open ? POLL_MS : false,
        retry: false,
    });
    return { ...query, open };
};

/** "₹1,215.40" / "$189.42" */
export const quotePrice = (price: number, ticker: string) =>
    `${isIndianAsset(ticker) ? '₹' : '$'}${price.toLocaleString(isIndianAsset(ticker) ? 'en-IN' : 'en-US',
        { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;

/** "15:42 IST" */
export const quoteTime = (iso: string) =>
    `${new Date(iso).toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit', hour12: false, timeZone: 'Asia/Kolkata' })} IST`;
