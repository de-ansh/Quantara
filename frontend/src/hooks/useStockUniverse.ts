import { useWatchlist } from '@/hooks/useWatchlist';
import { usePortfolios } from '@/hooks/usePortfolios';

// India's largest listed companies, for quick picks before you hold or watch anything
export const LARGE_CAPS = ['RELIANCE.NS', 'HDFCBANK.NS', 'BHARTIARTL.NS', 'TCS.NS', 'ICICIBANK.NS', 'SBIN.NS', 'INFY.NS',
    'LT.NS', 'ITC.NS', 'HINDUNILVR.NS', 'BAJFINANCE.NS', 'MARUTI.NS'];

/** Quick-pick tickers: your watchlist, then what you hold (biggest positions first), then India's largest companies. */
export const useQuickTickers = (): string[] => {
    const { data: watchlist = [] } = useWatchlist();
    const { data: portfolios = [] } = usePortfolios();
    const size = (p: { shares?: number; cost_basis?: number }) => (p.shares ?? 0) * (p.cost_basis ?? 0);
    const held = portfolios.flatMap(p => p.positions ?? []).filter(p => (p.shares ?? 0) > 0)
        .sort((a, b) => size(b) - size(a)).map(p => p.ticker);
    return [...new Set([...watchlist.map(w => w.ticker), ...held, ...LARGE_CAPS])];
};
