# Security review: OWASP Top 10 (2021), MVP1 release to the VPS

| | |
|---|---|
| Date | 2026-12-20 |
| Code | `main` at 7a0d1c7 (after PR #14), plus the fixes in this branch |
| Scope | Public sites A and B, the Wagtail admin, Docker / Traefik / Cloudflare setup, dependencies |
| Method | Code and config read-through, `manage.py check --deploy` with production settings, `pip-audit` (OSV) on the installed packages, pytest |
| Not done | No penetration test or scan against a running server. `docker build` not run. Cloudflare and VPS firewall settings were not seen, only the docs for them |
| Next review | Before MVP2: work through [the MVP2 backlog](#mvp2-backlog), then repeat [how to re-run this review](#how-to-re-run-this-review) |

## Verdict

**Ready for MVP1 if the [pre-release checklist](#pre-release-checklist-ops-must-do-on-the-vps) is done on the VPS.**
The code has no open high-risk findings after the fixes below. The remaining risk sits in deployment
settings: the origin must accept traffic only from Cloudflare, the admin should sit behind Cloudflare
Access, and the secrets must be real.

## Fixed in this review

| # | OWASP | Area | Finding | Fix | Test |
|---|---|---|---|---|---|
| F1 | A01 Broken Access Control, A05 | Public | A page with a Wagtail privacy setting (password, login or group) was sent with `Cache-Control: public, s-maxage=300`. The Cloudflare cache rule makes HTML cacheable, so once someone opened the page with the password, Cloudflare could serve the protected content to everyone for 5 minutes. | A `before_serve_page` hook (`core/wagtail_hooks.py`, runs before Wagtail's own check) marks restricted pages, and `CacheControlMiddleware` makes them `private, no-store`. This covers the password form and child pages too. | `tests/test_security.py` |
| F2 | A10 SSRF | Admin | Google Docs import: the document JSON is posted by the editor's browser, and the server fetched **any** image URL in it (`requests.get`). An editor account (or a stolen one) could make the server call internal addresses or the VPS cloud metadata endpoint. | Only `https://*.googleusercontent.com` (port 443) is fetched; any other URL is skipped and logged. Word and Markdown never fetch images. | `tests/test_security.py` |
| F3 | A04 / DoS | Public | The search query had no length limit, so a very long `?q=` made the database search do needless work. Search is not cached at the edge. | The query is cut to 200 characters (`MAX_QUERY_LENGTH` in `core/views.py`). | `tests/test_security.py` |
| F4 | A05 / A01 | Public | `robots.txt` listed the admin path, so anyone could read the hidden `ADMIN_URL`. | Removed from `robots.txt` (Wagtail's admin already sends `noindex`). | `tests/test_security.py` |

## Pre-release checklist (ops, must do on the VPS)

These cannot be fixed in code. Tick each one before going live.

- [ ] **Origin locked to Cloudflare.** Either use Cloudflare Tunnel (`docker compose --profile tunnel up -d`), or run `scripts/cloudflare-ips.sh` so ports 80/443 accept Cloudflare IPs only (DOCKER-USER chain). Check it from a machine outside Cloudflare: `curl -k https://<VPS-IP>/ -H "Host: domaina.com"` must time out or be refused. *Why:* login rate limiting (django-axes) trusts `CF-Connecting-IP`, and anyone who reaches the origin directly can fake it and get around the lockout.
- [ ] **Cloudflare SSL/TLS mode is "Full (strict)"**, and "Always Use HTTPS" is on.
- [ ] **Admin behind Cloudflare Access** (Zero Trust, free up to 50 users): add an Access application for `https://<ADMIN_HOST>/<ADMIN_URL>*` that allows only the editors' emails. This puts a second login with email codes in front of the Wagtail login. Wagtail has no built-in two-factor login (see MVP2-1).
- [ ] **Change `ADMIN_URL`** from the example `quan-tri-he-thong/` to a value that nobody else uses. Since F4 it no longer appears in `robots.txt`; it is still not a real secret, but it cuts down on bot traffic.
- [ ] **Secrets:**
  - `SECRET_KEY` is 50+ random characters (`python -c "import secrets; print(secrets.token_urlsafe(50))"`).
  - `POSTGRES_PASSWORD` is long and random, and the same value is in `DATABASE_URL`.
  - `.env` is `chmod 600`, owned by the deploy user, and not in git.
  - The Cloudflare API token has only the *Zone → Cache Purge* permission for the two zones.
  - The R2 keys work only on the media bucket.
- [ ] **`TRAEFIK_NETWORK_CIDR`** matches the real Traefik network (`docker network inspect traefik_proxy`), so gunicorn trusts `X-Forwarded-Proto` only from Traefik.
- [ ] **Cloudflare cache rule 3 ("bypass when the `sessionid` cookie is set") is turned on.** The docs list it as optional. With F1 it is a second safety net for logged-in and password pages.
- [ ] **Superuser accounts:** only one or two, with strong passwords. Editors get the *Editors* or *Moderators* group, not superuser.
- [ ] **HSTS:** keep `SECURE_HSTS_SECONDS=3600` for the first week, then raise it to `31536000`. Turn on `INCLUDE_SUBDOMAINS` only if every subdomain serves HTTPS. The `check --deploy` warnings W005 and W021 are about this and are expected for now.
- [ ] **Backups:** run `scripts/backup.sh` once, restore it on a test database with `scripts/restore.sh`, and check that the `backups/` folder is not world-readable.
- [ ] **Build and smoke test:** run `docker compose build`, `migrate`, then `up -d`. Then check the following.
  - `curl -I https://domaina.com/` shows `strict-transport-security`, `x-frame-options: DENY`, `x-content-type-options: nosniff` and `referrer-policy`.
  - `/admin/` returns 404.
  - The admin URL returns 404 on domain B.

## OWASP Top 10 (2021) status

✅ OK for MVP1 · ⚠️ OK for MVP1 with a note or ops step · ❌ open risk

| OWASP | Public sites (A, B) | Admin | Notes |
|---|---|---|---|
| **A01 Broken Access Control** | ✅ (after F1) | ✅ | Admin only on `ADMIN_HOST` (`AdminHostMiddleware`); Django admin not mounted; `/admin/` 404. Wagtail page and collection permissions apply to every admin view. "Lưu làm mẫu" checks the editor's edit permission and `core.add_writingtemplate`. Documents are always streamed by Django (`WAGTAILDOCS_SERVE_METHOD = "serve_view"`), so collection privacy is enforced. Search is limited to live, public pages of the current site. |
| **A02 Cryptographic Failures** | ✅ | ✅ | HTTPS end to end (Cloudflare Full strict → Traefik TLS); `SECURE_SSL_REDIRECT`, secure + HttpOnly session cookie, secure CSRF cookie, HSTS (raise later). Passwords use Django's PBKDF2 hashing. ⚠️ Database dumps in `backups/` are not encrypted (MVP2-7). |
| **A03 Injection** | ✅ | ✅ | ORM only; the one raw query is `SELECT 1` in the healthcheck. Templates autoescape. The few `mark_safe` / `format_html` uses: JSON-LD is escaped with Django's `json_script` table; the admin HTML comes from our own templates. Theme colours are checked by `hex_color_validator` before they go into CSS. Rich text from editors and imports goes through Wagtail's feature allow-list; script, iframe and style tags are dropped. YouTube block: YouTube URLs only, shown as a facade. |
| **A04 Insecure Design** | ✅ (after F3) | ⚠️ | Search is not cached and has no rate limit; the length is now bounded. Admin upload limits: 20 MB (`MAX_UPLOAD_MB` = Traefik body limit); Word/Markdown import limited to 10 MB. ⚠️ A `.docx` is a zip and its unpacked size is not limited; only editors can upload one (MVP2-6). |
| **A05 Security Misconfiguration** | ⚠️ | ⚠️ | `DEBUG=False` is forced in production, `ALLOWED_HOSTS` is strict, the healthcheck answers before host validation, security headers are set only in Django, and `X_FRAME_OPTIONS = "DENY"`. `check --deploy`: only the HSTS warnings above. ⚠️ No Content-Security-Policy header yet (MVP2-2). ⚠️ The origin lockdown and Cloudflare settings are ops steps (checklist). |
| **A06 Vulnerable and Outdated Components** | ✅ | ✅ | `pip-audit` (OSV) on 2026-12-20: no known vulnerabilities in the app's packages (only the local `pip` tool, which is not in the app). Versions are pinned in `requirements.txt`. Wagtail 8.1 is not LTS, so patch releases must be followed. ⚠️ The base images are pinned by tag, not digest (MVP2-8). |
| **A07 Identification and Authentication Failures** | n/a (no public accounts) | ⚠️ | django-axes locks a (username, IP) pair after 5 failed logins for 1 hour. Passwords: at least 12 characters plus the common and numeric checks. ⚠️ No two-factor login: covered for MVP1 by Cloudflare Access (checklist), to be built in MVP2-1. ⚠️ Sessions last Django's default 2 weeks (MVP2-4). |
| **A08 Software and Data Integrity Failures** | ✅ | ⚠️ | Migrations never run automatically. ⚠️ The Dockerfile downloads the Tailwind CLI without checking a checksum (MVP2-8). |
| **A09 Security Logging and Monitoring Failures** | ⚠️ | ⚠️ | Gunicorn access log with the real visitor IP, axes lockouts at WARNING, and Wagtail's audit log of page and snippet actions (*Reports → Site history*). ⚠️ No alerting or error tracking, and logs stay in Docker's local log (MVP2-3). |
| **A10 Server-Side Request Forgery** | ✅ | ✅ (after F2) | The public site makes no outgoing requests. Admin: oEmbed only to Wagtail's built-in provider list; Google Docs images only from `*.googleusercontent.com`; Word and Markdown never fetch URLs; Cloudflare purge goes to the fixed API. |

## MVP2 backlog

Ordered by priority. Each item says what to do and how to know it is done.

| # | Priority | OWASP | Item | Done when |
|---|---|---|---|---|
| MVP2-1 | High | A07 | **Two-factor login for the admin.** For example `django-otp` with TOTP via `wagtail-2fa` (check it supports Wagtail 8.x), or keep Cloudflare Access as the second factor and write that down as the decision. | Every staff account must enter a code; tested in pytest. |
| MVP2-2 | High | A05, A03 | **Content-Security-Policy.** Start in report-only mode with Django's built-in CSP support (`ContentSecurityPolicyMiddleware` and `SECURE_CSP_REPORT_ONLY`, added in Django 6.0). Allow `self`, `fonts.googleapis.com` / `fonts.gstatic.com`, `i.ytimg.com` / `www.youtube-nocookie.com`, the R2 media domain, and the Google Picker hosts in the admin. Move inline scripts (theme init, JSON-LD is fine) to nonces. After a week without reports, switch to enforce. | The header is sent on every page and there are no violations in the browser console on both sites and the admin. |
| MVP2-3 | High | A09 | **Error tracking and alerts:** Sentry (or GlitchTip, self-hosted) for 500s; an alert on axes lockouts and on `/healthz/` failing; ship container logs off the VPS (Cloudflare Logpush is not on the Free plan, so use e.g. Loki/Promtail or Better Stack). | A test 500 and a test lockout each send an alert. |
| MVP2-4 | Medium | A07 | **Shorter admin sessions:** `SESSION_COOKIE_AGE` of about 12 hours (the cookie is already `SameSite=Lax` by default). Consider ending sessions when the browser closes, for editors on shared machines. | Settings plus a test. |
| MVP2-5 | Medium | A04 | **Rate limit public search** (Cloudflare WAF rate-limiting rule on `/search/` — the Free plan has 1 rule — or `django-ratelimit`). | More than N searches per minute from one IP get a 429. |
| MVP2-6 | Medium | A04 | **Upload hardening:** set `WAGTAILDOCS_EXTENSIONS` (pdf, docx, xlsx, zip …); check a `.docx` zip's total unpacked size before parsing (for example, refuse more than 50 MB). | Tests for a refused extension and a zip bomb. |
| MVP2-7 | Medium | A02 | **Encrypted, off-site database backups** (for example `age` or `gpg` before `rclone`), with a monthly restore test. | A restore from the encrypted copy works. |
| MVP2-8 | Medium | A08, A06 | **Supply chain:** pin the base images by digest; check the Tailwind CLI's SHA-256 in the Dockerfile; run `pip-audit` and a container scan (`trivy image`) in CI on every PR (there is no CI yet). | A CI job fails on a known vulnerability. |
| MVP2-9 | Low | A01 | **Separate admin hostname** (for example `admin.domaina.com`) so admin cookies are never sent to the public site, plus a Cloudflare WAF rule that blocks the admin path on every other hostname. | `ADMIN_HOST` is a subdomain, and the session cookie domain is that host only. |
| MVP2-10 | Low | A05 | **More headers:** `Permissions-Policy` (camera, microphone, geolocation off) and `Cross-Origin-Resource-Policy`. | Headers are present; tested. |
| MVP2-11 | Low | A09 | **Admin audit review:** a monthly look at *Reports → Site history* and the user list; remove accounts that are no longer used. | A written routine in the README. |

## How to re-run this review

```bash
# 1. Django deploy checks with production settings (expect only W005/W021 until HSTS is raised)
DJANGO_SETTINGS_MODULE=config.settings.production SECRET_KEY=$(python -c "import secrets;print(secrets.token_urlsafe(50))") \
  DATABASE_URL=sqlite:///tmp.sqlite3 python manage.py check --deploy

# 2. Known vulnerabilities in dependencies
pip install pip-audit && pip-audit -r requirements.txt

# 3. Tests, including tests/test_security.py
pytest

# 4. Live headers and admin exposure (after deploy)
curl -sI https://domaina.com/ | grep -iE "strict-transport|x-frame|x-content-type|referrer|cache-control|cf-cache-status"
curl -s -o /dev/null -w "%{http_code}\n" https://domainb.com/<ADMIN_URL>   # expect 404
curl -s -o /dev/null -w "%{http_code}\n" https://domaina.com/admin/        # expect 404
```

Also search the code for new risky spots: `mark_safe`, `|safe`, `format_html`, `.raw(`, `.extra(`,
`requests.get`, `urlopen`, and new views without permission checks. Then update the tables above and
the date at the top.
