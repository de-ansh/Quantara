# Extra Caddy sites

Caddy imports every `*.caddy` file in this folder (mounted at `/etc/caddy/sites`), so other
services on the server can get an HTTPS site without editing Quantara's `Caddyfile`.

- Files here are **not committed** (`.gitignore`): they can hold `basic_auth` password hashes.
- After adding or editing one, reload Caddy without downtime:
  `docker exec quantara-caddy caddy reload --config /etc/caddy/Caddyfile`
- The container must be on Caddy's network (`backend_default`) to be reached by name.

Example, `quillwork.caddy`:

```
quill.{$DOMAIN} {
	basic_auth {
		quill <hash from: docker exec -i quantara-caddy caddy hash-password>
	}
	reverse_proxy quillwork:8787
}
```
