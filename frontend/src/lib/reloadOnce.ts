/** After a deploy, a tab opened earlier asks for page files that no longer exist (each build renames them). The fix is
 *  to load the new version, so reload, but at most once a minute, so a real outage can't cause a reload loop. */
const KEY = 'quantara-reloaded-at';

export const isStaleBuildError = (error: unknown): boolean =>
    /Failed to fetch dynamically imported module|Importing a module script failed|error loading dynamically imported module|ChunkLoadError/i
        .test(String((error as Error)?.message ?? error));

export function reloadOnce(): boolean {
    try {
        const last = Number(sessionStorage.getItem(KEY) || 0);
        if (Date.now() - last < 60_000) return false;
        sessionStorage.setItem(KEY, String(Date.now()));
    } catch {
        return false; // no storage, no loop guard: let the error screen offer the reload instead
    }
    window.location.reload();
    return true;
}
