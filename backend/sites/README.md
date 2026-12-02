# Extra Caddy sites

Caddy imports every `*.caddy` file in this folder (mounted at `/etc/caddy/sites`), so other
services on the server can get an HTTPS site without editing Quantara's `Caddyfile`.

- Files here are **not committed** (`.gitignore`): they can hold `basic_auth` password hashes.
- After adding or editing one, reload Caddy without downtime:
  `docker exec quantara-caddy caddy reload --config /etc/caddy/Caddyfile`
- Put the app's web container on the `edge` network (`docker network create edge`, once) and
  give it a unique `container_name`; point `reverse_proxy` at that name. Only the web container
  joins `edge`: a database there could be reached by another app's code using the same name.

Example, `quillwork.caddy`:

```
quill.{$DOMAIN} {
	basic_auth {
		quill <hash from: docker exec -i quantara-caddy caddy hash-password>
	}
	reverse_proxy quillwork:8787
}
```

In the app's compose file:

```yaml
services:
  web:
    container_name: myapp-web
    networks: [default, edge]
networks:
  edge:
    external: true
```
