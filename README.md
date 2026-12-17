# Wagtail multi-site, đa ngôn ngữ — Docker + Traefik + Cloudflare

Một trang Admin Wagtail quản lý 2 site:

| Site | Tên miền | Nội dung | Bộ template |
|------|----------|----------|-------------|
| A | `domaina.com` | Blog review truyện (truyện → nhiều kỳ review) | `templates/site_a/` |
| B | `domainb.com` | Báo điện tử chia cột, nhiều chuyên mục | `templates/site_b/` |

Tiếng Việt là ngôn ngữ mặc định (`/`), tiếng Anh ở `/en/` (wagtail-localize).

---

## Phase 1 — Giả định, cấu trúc, phiên bản

### Giả định

1. Traefik **v3** đã chạy sẵn trên VPS, nối vào một Docker network external (mặc định `traefik_proxy`), có entrypoint `websecure` (:443) và một certresolver ACME dùng **DNS challenge Cloudflare** (mặc định tên `cloudflare`). Ví dụ cấu hình tĩnh: `traefik/traefik.example.yml`.
2. Hai tên miền nằm ở **hai zone Cloudflare** (gói Free), DNS bật proxy (đám mây cam), SSL/TLS = **Full (strict)**.
3. Media lưu trên **một bucket R2 public** gắn custom domain `media.domaina.com` (dùng chung cho cả 2 site). Không dùng `*.r2.dev`.
4. Admin mở trên `ADMIN_HOST=domaina.com`, đường dẫn `ADMIN_URL=quan-tri-he-thong/`.
5. Gói Cloudflare Free: tối đa 10 Cache Rules, giới hạn body request 100 MB, không host video.
6. Search dùng backend database của Wagtail trên PostgreSQL (không Elasticsearch).
7. Ngôn ngữ nguồn của chuỗi giao diện (`msgid`) là tiếng Việt; file `locale/en/LC_MESSAGES/django.po` chứa bản tiếng Anh.
8. Tác vụ nền của Wagtail (`django-tasks`) chạy kiểu immediate trong tiến trình web (không cần worker riêng cho quy mô này).
9. VPS Linux có Docker Engine + Compose v2; giờ hệ thống: `Asia/Ho_Chi_Minh`.
10. `setup_sites` tạo dữ liệu mẫu; bản dịch tiếng Anh của trang mẫu ban đầu giữ nguyên nội dung tiếng Việt (biên tập viên dịch trong giao diện wagtail-localize). Riêng tên thể loại mẫu đã có sẵn bản tiếng Anh.

### Cấu trúc thư mục

```
.
├── config/
│   ├── settings/{base,dev,production,test}.py
│   ├── urls.py                 # admin/sitemap/robots/healthz ngoài i18n_patterns
│   └── wsgi.py
├── core/                       # phần dùng chung
│   ├── blocks.py               # ArticleStreamBlock, YouTubeBlock (chỉ YouTube), Gallery, Spoiler
│   ├── models.py               # ThemeSettings, SiteTemplateMixin, SeoMixin, Author, Genre
│   ├── middleware.py           # healthz, www→apex, admin-host, Cache-Control
│   ├── signals.py              # purge Cloudflare cho trang cha khi publish/unpublish
│   ├── views.py                # search, sitemap, robots, healthz
│   ├── templatetags/core_tags.py   # language switcher, hreflang, JSON-LD
│   ├── management/commands/setup_sites.py
│   └── static/{css/app.css,js/site.js}
├── novels/models.py            # Site A: BlogHomePage → NovelIndexPage → NovelPage → ReviewPage
├── news/models.py              # Site B: NewsHomePage → CategoryPage → PostPage
├── templates/
│   ├── partials/               # skeleton, head meta, hreflang, theme vars, switcher, blocks/
│   ├── default/                # fallback
│   ├── site_a/
│   └── site_b/
├── tailwind/input.css          # Tailwind v4, chỉ quét templates/
├── locale/{vi,en}/LC_MESSAGES/django.po
├── scripts/                    # backup/restore, rclone, cloudflare-ips (DOCKER-USER), fill_en_po
├── traefik/traefik.example.yml
├── docs/cloudflare.md          # R2, Cache Rules, khoá origin, SSL
├── docs/content-import.md      # nhập bài từ Google Docs / Word / Markdown
├── tests/                      # pytest
├── Dockerfile  docker-compose.yml  gunicorn.conf.py
├── requirements.txt  requirements-dev.txt  .env.example
```

### Phiên bản (`requirements.txt`)

| Gói | Phiên bản | Lý do |
|-----|-----------|-------|
| Python | 3.13 | Được Django 6.1 và Wagtail 8.1 hỗ trợ, image `python:3.13-slim` ổn định |
| Django | 6.1.4 | Bản vá mới nhất của 6.1; có `MAILERS` mới |
| Wagtail | 8.1.1 | Hỗ trợ Django 5.2 / 6.0 / 6.1 |
| wagtail-localize | 1.15 | Công bố hỗ trợ Wagtail 8 và Django 6.1 |
| PostgreSQL | 18.6 | Bản mới nhất của 18 (volume mount `/var/lib/postgresql`) |
| Redis | 8.2 | LTS của Redis 8 |
| django-axes[ipware] | 9.1.0 | Công bố hỗ trợ Django 6.1 |
| django-environ | 0.14.0 | **Chưa công bố** Django 6.1 (classifier dừng ở 6.0); chỉ đọc env nên không phụ thuộc API Django |
| whitenoise | 6.12.0 | **Chưa công bố** Django 6.1 (dừng ở 6.0); test và `collectstatic` chạy đúng |
| django-storages[s3] | 1.14.6 | **Chưa công bố** Django 6.1 (classifier dừng ở 5.1); `S3Storage` dùng API `Storage` ổn định |
| gunicorn | 27.0.1 | Không phụ thuộc phiên bản Django |
| psycopg[binary] | 3.3.10 | Driver psycopg 3, hỗ trợ PostgreSQL 18 |
| redis (client) | 8.2.1 | Dùng cho `django.core.cache.backends.redis.RedisCache` |

**Wagtail 8.1 không phải LTS.** Cập nhật bản vá: đổi `wagtail==8.1.x` trong `requirements.txt` → `docker compose build` → `docker compose run --rm web python manage.py migrate` → `docker compose up -d`. Bản 8.1 chỉ nhận vá bảo mật tới khi bản kế tiếp ra một thời gian, nên kế hoạch là nâng lên bản Wagtail tiếp theo (hoặc LTS kế tiếp) trong vòng ~1 tháng sau khi ra: đọc *Upgrade considerations* trong release notes, chạy test trên nhánh riêng, kiểm tra wagtail-localize đã công bố hỗ trợ bản mới chưa, rồi mới deploy.

### Những điểm chính trong `settings/`

* `base.py`: cấu hình chung; `dev.py`: DEBUG, LocMem cache, Tailwind CDN, email console; `production.py`: header bảo mật và proxy; `test.py`: pytest.
* Không dùng `request.site`: Python dùng `Site.find_for_request(request)`, template dùng `{% wagtail_site %}` / biến `current_site` từ context processor.
* `ALLOWED_HOSTS` chỉ có hostname; `CSRF_TRUSTED_ORIGINS` có scheme.
* `SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")`, `USE_X_FORWARDED_HOST = False` (Traefik giữ nguyên `Host`).
* `SECURE_SSL_REDIRECT=True` + `SECURE_REDIRECT_EXEMPT=[r"^healthz/$"]`. Ngoài ra `HealthCheckMiddleware` (đầu chuỗi middleware) trả lời `/healthz/` **trước khi** kiểm tra `ALLOWED_HOSTS`, nên `HEALTHCHECK` nội bộ gọi `http://127.0.0.1:8000/healthz/` mà `ALLOWED_HOSTS` vẫn chặt.
* HSTS từ env: bắt đầu `3600`, nâng lên `31536000` sau khi kiểm tra. `SECURE_HSTS_INCLUDE_SUBDOMAINS` chỉ bật khi mọi subdomain (kể cả `media.`) đều có HTTPS.
* `X_FRAME_OPTIONS = "DENY"`: đã kiểm tra, live preview vẫn chạy vì view preview của Wagtail 8.1 tự gắn `xframe_options_sameorigin_override`. Không cần chuyển sang `SAMEORIGIN`.
* Header bảo mật chỉ đặt ở Django; không lặp lại trong Traefik hay Cloudflare (Transform Rules / Security headers để tắt).
* WhiteNoise ngay sau `SecurityMiddleware`; `STORAGES["staticfiles"] = CompressedManifestStaticFilesStorage`.
* Media: `storages.backends.s3.S3Storage` → R2 (`region_name="auto"`, `custom_domain`, `querystring_auth=False`, `file_overwrite=False`, `CacheControl: public, max-age=31536000, immutable`). Bật bằng `USE_R2=True`; dev dùng filesystem.
* `WAGTAILDOCS_SERVE_METHOD = "serve_view"`: chế độ mặc định `redirect` chuyển thẳng tới URL object trên domain media public, nên **bỏ qua** quyền riêng tư theo collection của Wagtail. Với `serve_view`, mọi lượt tải đi qua Django và kiểm tra quyền. Tài liệu thật sự riêng tư thì để ở bucket R2 private riêng (xem `docs/cloudflare.md`).
* Giới hạn upload `MAX_UPLOAD_MB` dùng chung cho `DATA_UPLOAD_MAX_MEMORY_SIZE`, `WAGTAILIMAGES_MAX_UPLOAD_SIZE` và Traefik `buffering.maxRequestBodyBytes` (`TRAEFIK_MAX_BODY_BYTES`). Cloudflare Free từ chối body > 100 MB.
* django-axes: `AxesStandaloneBackend` đứng đầu `AUTHENTICATION_BACKENDS`, `AxesMiddleware` cuối chuỗi, `AXES_FAILURE_LIMIT=5`, `AXES_COOLOFF_TIME=1` giờ, `AXES_LOCKOUT_PARAMETERS=[["username","ip_address"]]`. `AXES_IPWARE_META_PRECEDENCE_ORDER = ("HTTP_CF_CONNECTING_IP", "REMOTE_ADDR")` **chỉ an toàn khi origin đã bị khoá**, chỉ nhận traffic từ Cloudflare (Tunnel hoặc firewall `DOCKER-USER`). Nếu ai đó gọi thẳng vào IP VPS, họ tự đặt được header `CF-Connecting-IP` để né khoá hoặc khoá oan người khác.
* Cache 2 lớp: Redis (`default` + `renditions`); template dùng `{% wagtailpagecache %}` (khoá gồm site + trang + revision, thêm `LANGUAGE_CODE`), không dùng `{% cache %}` thuần vì có thể lộ nội dung preview. `CacheControlMiddleware`: trang công khai `public, max-age=0, s-maxage=300`; người đã đăng nhập, preview, admin, search, POST và lỗi: `private, no-store`.
* Purge Cloudflare: `wagtail.contrib.frontend_cache` + 2 `CloudflareBackend` (mỗi zone một backend, giới hạn bằng `HOSTNAMES`), `WAGTAILFRONTENDCACHE_LANGUAGES=["vi","en"]`. `core/signals.py` purge thêm các trang cha (trang chủ, chuyên mục, `NovelPage`, `NovelIndexPage`) và các feed RSS/Atom.
* Email: `MAILERS` của Django 6.1, `WAGTAILADMIN_BASE_URL = https://<ADMIN_HOST>`; logging ra stdout.

---

## Phase 2 — Models

* **Chọn template theo site** (`core.models.SiteTemplateMixin`): `get_template()` chọn `<template_set>/<app>/<model>.html`, nếu không có thì về `default/<app>/<model>.html`, cuối cùng là `default/page.html`. `template_set` lấy từ `ThemeSettings` của site (không hard-code hostname).
* **ThemeSettings** (`BaseSiteSetting`): `template_set`, 3 màu Hex kiểm tra bằng `RegexValidator(r"^#[0-9A-Fa-f]{6}$")`, `logo`, `background_image`. Đưa vào `:root { --primary-color: … }` (`partials/theme_vars.html`); ảnh nền dùng rendition WebP 800px/1920px theo media query.
* **Trường dịch / đồng bộ** (`override_translatable_fields`):

| Model | Đồng bộ (`SynchronizedField`) | Dịch |
|-------|-------------------------------|------|
| `NovelPage` | tên gốc, tác giả truyện, ảnh bìa, trạng thái, tổng số chương, điểm tổng, link nguồn | tiêu đề, slug, tóm tắt, SEO; thể loại (inline → snippet `Genre` bản dịch) |
| `ReviewPage` | số kỳ, chương từ/đến, điểm, cờ spoiler, ngày, tác giả, ảnh | tiêu đề, nội dung StreamField |
| `PostPage` | ngày, tác giả, ảnh đại diện, tin nổi bật, tags | tiêu đề, nội dung |
| `Genre` (snippet) | slug | tên |

* **Ràng buộc cây trang**: `BlogHomePage → NovelIndexPage → NovelPage → ReviewPage`; `NewsHomePage → CategoryPage → PostPage` (`parent_page_types` / `subpage_types`).
* **ReviewPage.clean()** chặn trùng số kỳ trong cùng truyện. Lúc tạo trang mới, trang chưa nằm trong cây, nên `ReviewPageForm` truyền `parent_page` vào `clean()`.
* **RSS/Atom**: `RoutablePageMixin`. Feed của một truyện: `<novel>/feed/` và `<novel>/feed/atom/`; feed toàn site: `/feed/`, `/en/feed/`. Mỗi feed chỉ chứa các kỳ đã xuất bản của ngôn ngữ đang xem.
* **SEO**: `seo_title`, `search_description`, `og_image`; Open Graph + JSON-LD (`Book` trên `NovelPage`, `Review` với `itemReviewed: Book` và `reviewRating` trên `ReviewPage`, `NewsArticle` trên `PostPage`).
* **`setup_sites`** (chạy lại được nhiều lần): tạo Locale `vi`/`en`, cây trang mẫu, bản ghi `Site` (port 443), ThemeSettings, bản dịch tiếng Anh qua `TranslationCreator` của wagtail-localize, snippet `Genre` có bản vi/en.

## Phase 3 — Giao diện

* `partials/skeleton.html` là khung HTML chung; `site_a/base.html` (tối giản, font serif, cột đọc hẹp) và `site_b/base.html` (header đậm, menu chuyên mục, lưới nhiều cột) kế thừa khung này.
* Language switcher (`partials/language_switcher.html`, tag `language_links`): với trang Wagtail thì trỏ tới bản dịch **đã xuất bản**, không có thì về trang chủ ngôn ngữ đó của **cùng site**; với view thường (search) thì giữ đường dẫn, chỉ đổi tiền tố.
* `hreflang` + `x-default` + `canonical` (tag `hreflang_tags`), URL tuyệt đối, chỉ bản đã xuất bản.
* Gallery: lưới thumbnail WebP lazy-load, lightbox viết tay không cần jQuery (`core/static/js/site.js`, ~100 dòng).
* YouTube: `YouTubeBlock` (EmbedBlock) chỉ nhận URL YouTube. Hiển thị facade: thumbnail `i.ytimg.com` + nút play; iframe `youtube-nocookie.com` chỉ được chèn khi bấm.
* Spoiler: `<details>/<summary>`.
* Tailwind v4: production build bằng **standalone CLI** trong stage `css` của Dockerfile (`@import "tailwindcss" source(none); @source "../templates";`), image cuối không có Node. Khi dev (`TAILWIND_USE_CDN=True` trong `dev.py`) dùng `@tailwindcss/browser` CDN.
* Chuỗi cố định dùng `{% translate %}` / `{% blocktranslate %}`, `LOCALE_PATHS = [BASE_DIR / "locale"]`.

## Phase 4 — Docker, Traefik, Cloudflare

* `Dockerfile` multi-stage: `css` (Tailwind CLI) → `builder` (wheels) → `runtime` (`python:3.13-slim` + `gettext`, `libpq5`, libjpeg/zlib/libwebp). Chạy bằng user `app` (uid 1000). `compilemessages` và `collectstatic` chạy lúc build với `SECRET_KEY` giả. Có `HEALTHCHECK` gọi `/healthz/`.
* `gunicorn.conf.py`: `GUNICORN_WORKERS` (mặc định `2 × CPU + 1`), `forwarded_allow_ips = TRAEFIK_NETWORK_CIDR`, `timeout`, access log ra stdout.
* `docker-compose.yml`: không có `ports`; mạng `traefik_proxy` (external, tên lấy từ env) + `internal` (`internal: true`); label `traefik.docker.network`; router cho mỗi tên miền (kèm `www`); middleware `www-to-apex` (301), `buffering`, `compress`; `postgres:18.6` mount `/var/lib/postgresql`, healthcheck `pg_isready`; `redis:8.2-alpine` với `maxmemory` + `allkeys-lru`; `cloudflared` (profile `tunnel`, tuỳ chọn).
* Migration chạy một lần bằng `docker compose run --rm web python manage.py migrate`, không chạy tự động khi container khởi động.
* Sao lưu: `scripts/backup.sh` (`pg_dump` + `rclone sync` R2 → nơi khác; `no_check_bucket = true`), `scripts/restore.sh`.
* Cloudflare (DNS, SSL Full strict, R2, Cache Rules, 2 cách khoá origin): **`docs/cloudflare.md`**.
* Nhập bài từ Google Docs, Word (.docx), Markdown (.md): quy tắc định dạng và cách cấu hình Google Picker trong **`docs/content-import.md`**, file mẫu `docs/samples/review-episode.md`.

---

## Phase 5 — Hướng dẫn chạy

### Phát triển (local)

```bash
python3.13 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env      # rồi sửa: DJANGO_SETTINGS_MODULE=config.settings.dev, USE_R2=False,
                          # DATABASE_URL=postgres://wagtail:wagtail@localhost:5432/wagtail
# Postgres + Redis local nhanh:
docker run -d --name pg -e POSTGRES_USER=wagtail -e POSTGRES_PASSWORD=wagtail -p 5432:5432 -v pgdev:/var/lib/postgresql postgres:18.6
docker run -d --name redis -p 6379:6379 redis:8.2-alpine

export DJANGO_SETTINGS_MODULE=config.settings.dev
python manage.py makemessages -l vi -l en --ignore=venv/* --ignore=.venv/*
python scripts/fill_en_po.py           # điền bản tiếng Anh cho chuỗi giao diện (chỉ ô trống)
python manage.py compilemessages --ignore=venv/* --ignore=.venv/*
python manage.py migrate
python manage.py setup_sites --port 8000
python manage.py createsuperuser
python manage.py runserver
```

Thêm vào `/etc/hosts`: `127.0.0.1 domaina.com domainb.com`, rồi mở `http://domaina.com:8000/`, `http://domainb.com:8000/en/`, admin `http://domaina.com:8000/quan-tri-he-thong/`.

### Chạy bằng Docker trên máy local (không cần Traefik)

`docker-compose.local.yml` là lớp phủ chỉ dùng ở local: publish web và Postgres ra `127.0.0.1`, tự tạo network thay cho `traefik_proxy` external, thêm volume `media`. `.env.local.example` bật nó qua `COMPOSE_FILE`, dùng `config.settings.dev` (không redirect HTTPS), `USE_R2=False` và tên miền `*.localhost` (trình duyệt tự trỏ về 127.0.0.1, không cần sửa file hosts).

```bash
cp .env.local.example .env
docker compose build
docker compose up -d db redis
docker compose run --rm web python manage.py migrate
docker compose run --rm web python manage.py setup_sites --port 8580
docker compose run --rm web python manage.py createsuperuser
docker compose up -d web
```

Mở `http://domaina.localhost:8580/`, `http://domainb.localhost:8580/en/`, admin `http://domaina.localhost:8580/quan-tri-he-thong/`. Postgres cho DBeaver/pgAdmin: `127.0.0.1:15432`.

Đổi port nếu máy đã dùng: sửa `LOCAL_WEB_PORT` / `LOCAL_DB_PORT` trong `.env`, sửa port trong `CSRF_TRUSTED_ORIGINS` và `WAGTAILADMIN_BASE_URL`, rồi chạy lại `setup_sites --port <LOCAL_WEB_PORT>`. Kiểm tra port trống (PowerShell): `Get-NetTCPConnection -State Listen -LocalPort 8580` (không in gì là trống).

### Production (VPS)

```bash
git clone <repo> /opt/wagtail && cd /opt/wagtail
cp .env.example .env && nano .env          # SECRET_KEY, mật khẩu DB, R2, Cloudflare...
docker network inspect traefik_proxy --format '{{(index .IPAM.Config 0).Subnet}}'   # → TRAEFIK_NETWORK_CIDR

docker compose build
docker compose up -d db redis
docker compose run --rm web python manage.py migrate
docker compose run --rm web python manage.py setup_sites
docker compose run --rm web python manage.py createsuperuser
docker compose up -d web
docker compose ps                     # web phải "healthy"
```

`compilemessages` và `collectstatic` đã chạy trong lúc build image. Khi sửa file `.po` thì build lại image.

Cập nhật code: `git pull && docker compose build web && docker compose run --rm web python manage.py migrate && docker compose up -d web`.

### Kiểm tra sau triển khai

**Chứng chỉ SSL (Let's Encrypt trên Traefik, sau Cloudflare Full strict):**

```bash
# Chứng chỉ origin (bỏ qua Cloudflare, gọi thẳng VPS — chỉ chạy được trên chính VPS khi đã khoá origin)
openssl s_client -connect 127.0.0.1:443 -servername domaina.com </dev/null 2>/dev/null | openssl x509 -noout -issuer -subject -dates
# Chứng chỉ phía Cloudflare
curl -sI https://domaina.com | head -1
docker logs traefik 2>&1 | grep -i acme | tail
```

**Định tuyến Traefik:**

```bash
docker inspect wagtail-multisite-web-1 --format '{{json .Config.Labels}}' | jq
curl -s http://localhost:8080/api/http/routers | jq '.[] | select(.name|test("site-")) | {name, rule, status}'   # nếu bật API/dashboard
curl -sI https://www.domaina.com/abc | grep -i -E '^(HTTP|location)'   # 301 → https://domaina.com/abc
curl -s  https://domaina.com/healthz/                                  # ok
curl -sI https://domainb.com/quan-tri-he-thong/ | head -1              # 404 (admin chỉ ở domaina.com)
curl -sI https://domaina.com/admin/ | head -1                          # 404
```

**Header cache của Cloudflare:**

```bash
curl -sI https://domaina.com/ | grep -i -E 'cache-control|cf-cache-status|age'
# lần 1: cf-cache-status: MISS, lần 2 (trong 5 phút): HIT; cache-control: public, max-age=0, s-maxage=300
curl -sI "https://domaina.com/search/?q=a" | grep -i -E 'cache-control|cf-cache-status'   # private, no-store / BYPASS hoặc DYNAMIC
curl -sI https://domaina.com/static/css/app.<hash>.css | grep -i -E 'cache-control|cf-cache-status'  # immutable, HIT
curl -sI https://media.domaina.com/<ảnh> | grep -i cache-control          # public, max-age=31536000, immutable
```

### Test

```bash
pip install -r requirements-dev.txt
pytest                                                           # SQLite in-memory
TEST_DATABASE_URL=postgres://wagtail:wagtail@localhost:5432/wagtail pytest --create-db   # PostgreSQL
```

`tests/test_sites.py` (44 test) kiểm tra:

* mỗi host trả về đúng bộ template, và fallback về `default/`;
* `/` là tiếng Việt, `/en/` là tiếng Anh (locale của trang và chuỗi giao diện);
* có `hreflang` vi/en, `x-default`, `canonical`; bản dịch chưa xuất bản không xuất hiện trong `hreflang`;
* language switcher về trang chủ tiếng Anh khi bài chưa có bản dịch, giữ đường dẫn với view search;
* validator màu từ chối giá trị không hợp lệ (`red`, `#fff`, `#123456;}`…);
* `ReviewPage` không cho trùng số kỳ trong cùng truyện (cả qua form admin); mục lục và điều hướng kỳ trước/sau đúng thứ tự;
* feed RSS của một truyện chỉ có các kỳ đã xuất bản, đúng ngôn ngữ;
* `YouTubeBlock` từ chối URL không phải YouTube;
* request đã đăng nhập nhận `Cache-Control: private, no-store`;
* `/admin/` trả 404; admin chỉ mở trên `ADMIN_HOST`;
* django-axes khoá sau N lần sai (theo cặp user + IP, dùng `CF-Connecting-IP`);
* healthz, www → apex, robots/sitemap theo site, search lọc theo site và ngôn ngữ.

### Ghi chú vận hành

* `setup_sites` đếm lại `numchild` của treebeard sau khi commit. Khi tạo cùng lúc nhiều trang dịch cha–con trong một transaction, wagtail-localize có thể để lại `numchild=0` trên trang cha bản dịch, làm router trả 404 cho trang con. Nếu gặp lại khi nhập dữ liệu hàng loạt, chạy `python manage.py fixtree`.
* Đổi màu hoặc template trong **Settings → Giao diện** không tự purge Cloudflare. Purge thủ công (Caching → Purge Everything) hoặc đợi tối đa 5 phút (`s-maxage=300`).
