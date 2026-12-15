# Prompt: Wagtail CMS multi-site, đa ngôn ngữ, triển khai Docker sau Traefik + Cloudflare

Hãy đóng vai **Senior Python/Django/Wagtail Architect kiêm DevOps Engineer**. Khởi tạo một dự án Wagtail CMS hoàn chỉnh, sẵn sàng triển khai trên VPS bằng Docker, phía sau một **Traefik có sẵn** và **Cloudflare (gói Free: CDN + R2)**, theo các yêu cầu dưới đây.

## 0. Phiên bản và ràng buộc chung

- Ghim phiên bản cụ thể trong `requirements.txt` và giải thích ngắn lý do chọn:
  - Python 3.13, **Django 6.1.4**, **Wagtail 8.1.1**, **`wagtail-localize` 1.15** (hỗ trợ Wagtail 8.1 và Django 6.1).
  - **PostgreSQL 18.6**, **Redis 8.2** (bản LTS của Redis 8).
  - `django-environ`, `django-axes[ipware]`, `whitenoise`, `gunicorn`, `psycopg[binary]`, `django-storages[s3]`: chọn bản mới nhất đã công bố hỗ trợ Django 6.1. Gói nào chưa công bố hỗ trợ thì ghi rõ.
  - Wagtail 8.1 không phải bản LTS: ghi chú cách cập nhật các bản vá 8.1.x và kế hoạch nâng cấp lên bản Wagtail tiếp theo.
- Không dùng API đã bị loại bỏ. Đặc biệt **không dùng `request.site`**: lấy site hiện tại bằng `Site.find_for_request(request)` trong Python và `{% wagtail_site %}` trong template.
- Tên miền viết thường: `domaina.com`, `domainb.com`. Bản `www.` chuyển hướng 301 về tên miền gốc.
- Liệt kê mọi giả định bạn đưa ra ở đầu câu trả lời.

## 1. Kiến trúc multi-site

- Một trang Admin chung quản lý 2 site:
  - `domaina.com`: blog review truyện (novel), mỗi truyện có nhiều kỳ review nối tiếp nhau.
  - `domainb.com`: báo điện tử chia cột, nhiều chuyên mục.
- **Admin chỉ mở trên một host**, khai báo bằng biến môi trường `ADMIN_HOST` (ví dụ `domaina.com`). Đường dẫn admin lấy từ `ADMIN_URL` (ví dụ `quan-tri-he-thong/`). Trên host khác, đường dẫn này trả 404. `/admin/` mặc định trả 404 trên mọi host.
- Management command **`setup_sites`**, chạy lại nhiều lần vẫn an toàn (idempotent):
  1. Tạo `Locale` cho `vi` và `en`.
  2. Tạo trang chủ tiếng Việt và cây trang mẫu cho mỗi site:
     - Site A: `BlogHomePage` → `NovelIndexPage` → 1 `NovelPage` mẫu có 2 `ReviewPage`.
     - Site B: `NewsHomePage` → vài `CategoryPage` mẫu.
  3. Tạo hoặc cập nhật bản ghi `Site` (hostname, port 443, root page) cho cả 2 tên miền.
  4. Tạo bản dịch tiếng Anh của cây trang qua `wagtail-localize`.
  5. Tạo vài snippet `Genre` mẫu (có bản vi/en).
- **Template riêng cho từng site:**
  - Thư mục `templates/site_a/` và `templates/site_b/`.
  - Chọn bộ template theo trường `template_set` trong `ThemeSettings` (mục 3), không hard-code hostname.
  - Cài đặt bằng một mixin override `get_template()` cho mọi page model, có fallback về `templates/default/`.

## 2. Đa ngôn ngữ (Tiếng Việt mặc định, Tiếng Anh)

- **Cấu hình:**
  - `LANGUAGE_CODE = "vi"`, `LANGUAGES = [("vi", ...), ("en", ...)]`.
  - `WAGTAIL_I18N_ENABLED = True`, `WAGTAIL_CONTENT_LANGUAGES` khớp với `LANGUAGES`.
  - `LocaleMiddleware` đặt đúng vị trí.
- **`INSTALLED_APPS`:** thêm `"wagtail_localize"` và `"wagtail_localize.locales"`. App thứ hai thay thế `"wagtail.locales"`, không phải một package riêng.
- **URL:**
  - `i18n_patterns(..., prefix_default_language=False)`, cho ra `https://domaina.com/` (vi) và `https://domaina.com/en/` (en).
  - Admin, `sitemap.xml`, `robots.txt` và `/healthz/` nằm **ngoài** `i18n_patterns`.
- **Quy trình dịch:**
  - Người viết tạo bài tiếng Việt, bấm "Translate" để tạo bản tiếng Anh có cùng cấu trúc (StreamField, ảnh, danh mục), rồi dịch từng đoạn trong giao diện của `wagtail-localize`.
  - Dịch máy (DeepL hoặc Google) là **tùy chọn**: cấu hình `WAGTAILLOCALIZE_MACHINE_TRANSLATOR` từ biến môi trường, tự tắt khi không có API key.
- **Trường đồng bộ và trường dịch:** nêu rõ trường nào dịch, trường nào đồng bộ (`SynchronizedField`): ảnh, ngày xuất bản, tác giả, tags, và các trường số liệu truyện ở mục 4.2.
- **SEO đa ngôn ngữ:** trong `<head>`, sinh:
  - `<link rel="alternate" hreflang="vi|en" href="...">` với URL tuyệt đối, chỉ cho các bản dịch **đã xuất bản**;
  - `hreflang="x-default"` trỏ về bản tiếng Việt;
  - `<link rel="canonical">`.
- **Language Switcher trên Navbar của cả 2 site:**
  - Với trang Wagtail: chuyển sang bản dịch đã xuất bản của chính trang đó (`get_translation_or_none(locale)`). Nếu không có bản dịch, về trang chủ của ngôn ngữ đó **trên cùng site**.
  - Với view không phải trang (ví dụ tìm kiếm): giữ nguyên đường dẫn, chỉ đổi tiền tố ngôn ngữ.

## 3. Theme Settings theo từng site

- Model `ThemeSettings(BaseSiteSetting)`, đăng ký bằng `@register_setting`, gồm các trường:
  - `template_set`: lựa chọn `site_a` hoặc `site_b`.
  - `primary_color`, `secondary_color`, `background_color`: mã Hex, **bắt buộc kiểm tra bằng `RegexValidator(r"^#[0-9A-Fa-f]{6}$")`** để không ai chèn được CSS tùy ý.
  - `logo`, `background_image`: ForeignKey tới `wagtailimages.Image`.
- Đưa các giá trị này thành CSS Variables trong `base.html` của từng site, ví dụ `:root { --primary-color: ...; }`. Ảnh nền dùng rendition phù hợp kích thước.

## 4. Page models

### 4.1. Phần dùng chung

- **Mixin SEO:** dùng `seo_title` và `search_description` có sẵn của Wagtail, thêm `og_image`; sinh thẻ Open Graph và JSON-LD.
- **StreamBlock dùng chung `ArticleStreamBlock`:**
  - RichText, Heading, Blockquote.
  - Ảnh có chú thích kèm tùy chọn hiển thị (full-width / căn giữa).
  - **Gallery:** danh sách ảnh có chú thích, hiển thị dạng lưới. Bấm vào ảnh mở lightbox (thư viện JS nhẹ, không cần jQuery). Ảnh lazy-load, dùng rendition WebP.
  - **YouTube:** `EmbedBlock` **chỉ chấp nhận URL YouTube** (kiểm tra khi lưu). Hiển thị dạng facade: ảnh thumbnail kèm nút play, chỉ tải iframe `youtube-nocookie.com` khi người đọc bấm, để trang nhẹ.
  - **SpoilerBlock:** nội dung tiết lộ cốt truyện, ẩn mặc định, bấm để hiện (dùng `<details>`/`<summary>`).
- **Snippet `Author`:** người viết bài.
- **Tìm kiếm:** dùng Wagtail search với backend database (PostgreSQL), lọc theo site và ngôn ngữ đang xem.
- **Sitemap và robots:** `sitemap.xml` và `robots.txt` riêng cho từng site.
- **Ràng buộc cây trang:** dùng `parent_page_types` / `subpage_types` để admin chỉ cho tạo đúng loại trang ở đúng site (ví dụ `ReviewPage` chỉ nằm dưới `NovelPage`, `PostPage` chỉ nằm dưới `CategoryPage`).

### 4.2. Site A: blog review truyện

Cây trang: `BlogHomePage` → `NovelIndexPage` → `NovelPage` → `ReviewPage`.

- **`NovelIndexPage`:** danh sách truyện dạng lưới ảnh bìa. Lọc được theo thể loại và trạng thái. Sắp xếp theo kỳ review mới nhất.
- **`NovelPage` (một truyện):**
  - Trường:
    - tên truyện;
    - tên gốc (không dịch);
    - tác giả truyện;
    - ảnh bìa;
    - thể loại;
    - trạng thái: `Đang ra` / `Hoàn thành` / `Tạm ngưng`;
    - tổng số chương (tùy chọn);
    - link nguồn đọc hoặc nhà xuất bản;
    - điểm tổng (1–10);
    - tóm tắt không spoiler.
  - Thể loại là snippet `Genre` có `TranslatableMixin`, để tên thể loại có cả bản vi và en. Không dùng tags cho thể loại, vì tags không dịch được.
  - Hiển thị:
    - mục lục các kỳ review, tự lấy từ trang con đã xuất bản, sắp theo số kỳ;
    - thanh tiến độ "đã review tới chương X / Y";
    - kỳ mới nhất được làm nổi bật.
- **`ReviewPage` (một kỳ review):**
  - Trường:
    - số kỳ: không được trùng trong cùng một truyện, kiểm tra trong `clean()`;
    - phạm vi chương: từ chương – đến chương;
    - điểm kỳ này (tùy chọn);
    - cờ "có spoiler": hiện cảnh báo ở đầu bài;
    - ngày xuất bản, tác giả;
    - nội dung `ArticleStreamBlock`.
  - Điều hướng: kỳ trước / kỳ sau / về mục lục truyện, kèm breadcrumb.
  - Tiêu đề hiển thị gợi ý: "<Tên truyện> — Kỳ N (chương X–Y)".
- **Theo dõi truyện:** dùng `RoutablePageMixin` trên `NovelPage` để tạo RSS/Atom feed riêng cho mỗi truyện, cùng một feed cho toàn site. Mỗi feed chỉ chứa nội dung của ngôn ngữ đang xem. Trên `NovelPage` có nút "Theo dõi qua RSS".
- **Bài liên quan:** ưu tiên các kỳ khác của cùng truyện, sau đó đến truyện cùng thể loại. Chỉ lấy bài cùng site, cùng ngôn ngữ, đã xuất bản.
- **SEO:** JSON-LD `Book` trên `NovelPage`; JSON-LD `Review` (`itemReviewed` là `Book`, có `reviewRating`) trên `ReviewPage`.
- **Đồng bộ khi dịch (`SynchronizedField`):** tên gốc, tác giả truyện, ảnh bìa, trạng thái, số chương, số kỳ, phạm vi chương, điểm, cờ spoiler.

### 4.3. Site B: báo điện tử

Cây trang: `NewsHomePage` → `CategoryPage` → `PostPage`.

- **`PostPage`:** nội dung `ArticleStreamBlock`, tags (`ClusterTaggableManager`), ngày xuất bản, tác giả, ảnh đại diện, cờ "tin nổi bật".
- **`CategoryPage`:** có phân trang; bài nổi bật hiện ở đầu chuyên mục.
- **`NewsHomePage`:** khối tin nổi bật, khối tin mới nhất, và một khối cho mỗi chuyên mục.
- **Bài liên quan:** cùng site, cùng ngôn ngữ, đã xuất bản, chung tag hoặc chuyên mục, loại trừ bài hiện tại, tối đa 4 bài.

## 5. Giao diện mẫu (Django Templates + Tailwind CSS)

- **Hai bộ template:**
  - `site_a`: blog review truyện, tối giản, tập trung vào đọc bài dài. Gồm:
    - trang danh sách truyện dạng lưới ảnh bìa;
    - trang truyện có mục lục các kỳ và thanh tiến độ;
    - trang review có điều hướng kỳ trước/sau, gallery lightbox, video YouTube dạng facade, khối spoiler ẩn được.
  - `site_b`: báo điện tử chia cột, nhiều chuyên mục.
- **Tailwind:**
  - Production phải build bằng Tailwind standalone CLI trong một stage của Dockerfile, chỉ quét thư mục `templates/`. Image cuối không chứa Node.
  - CDN chỉ được dùng khi phát triển.
- **Chuỗi cố định trên giao diện:** dùng `{% translate %}` / `{% blocktranslate %}` (ví dụ "Đọc tiếp", "Tin mới nhất", "Tìm kiếm", "Kỳ", "Cảnh báo spoiler", "Theo dõi"), kèm `LOCALE_PATHS`.

## 6. Bảo mật và triển khai (Docker + Traefik + Cloudflare)

### 6.1. `settings/base.py`, `dev.py`, `production.py` (django-environ, đọc `.env`)

- **Cơ bản:**
  - `DEBUG = False`, `SECRET_KEY` lấy từ biến môi trường.
  - `ALLOWED_HOSTS` chỉ ghi tên host, **không có `https://`**: `domaina.com`, `www.domaina.com`, `domainb.com`, `www.domainb.com`.
  - `CSRF_TRUSTED_ORIGINS` có scheme: `https://domaina.com`, `https://domainb.com` và hai bản `www`.
- **Nhận diện reverse proxy:**
  - Đặt `SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")`.
  - Để `USE_X_FORWARDED_HOST = False`: Traefik giữ nguyên header `Host`, nên không cần tin `X-Forwarded-Host`.
- **Header bảo mật:**
  - `SECURE_SSL_REDIRECT = True`, kèm `SECURE_REDIRECT_EXEMPT = [r"^healthz/$"]` để healthcheck nội bộ qua HTTP không bị chuyển hướng 301.
  - `SESSION_COOKIE_SECURE = True`, `CSRF_COOKIE_SECURE = True`.
  - `SECURE_HSTS_SECONDS` lấy từ biến môi trường: bắt đầu với `3600`, nâng lên `31536000` sau khi đã kiểm tra HTTPS chạy đúng. Chỉ bật `SECURE_HSTS_INCLUDE_SUBDOMAINS` khi mọi subdomain (kể cả tên miền media) đều có HTTPS.
  - `X_FRAME_OPTIONS = "DENY"`. Kiểm tra lại live preview trong admin; nếu preview bị chặn, chuyển sang `"SAMEORIGIN"` và giải thích.
  - `SECURE_CONTENT_TYPE_NOSNIFF = True`, `SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"`.
  - Chỉ đặt header bảo mật ở **một nơi** (Django). Không bật trùng ở Traefik hay Cloudflare.
- **File tĩnh:** WhiteNoise cho `STATIC_ROOT`, dùng `CompressedManifestStaticFilesStorage` qua `STORAGES`. Middleware của WhiteNoise đặt ngay sau `SecurityMiddleware`. Cloudflare tự cache các file này.
- **Media trên Cloudflare R2** (WhiteNoise **không** phục vụ media):
  - Dùng `django-storages` (`storages.backends.s3.S3Storage`) với các tùy chọn:
    - endpoint `https://<ACCOUNT_ID>.r2.cloudflarestorage.com`, `region_name="auto"`;
    - `custom_domain`: tên miền media gắn vào bucket (ví dụ `media.domaina.com`). **Không dùng `r2.dev`**;
    - `querystring_auth=False`, `file_overwrite=False`;
    - `CacheControl: public, max-age=31536000, immutable`.
  - API token R2 chỉ có quyền đọc/ghi đúng bucket này, lấy từ biến môi trường.
  - Khai báo một cache tên `renditions` trên Redis để giảm số lần tra cứu rendition.
  - Tài liệu riêng tư (nếu có): dùng bucket private riêng với `WAGTAILDOCS_SERVE_METHOD = "serve_view"`. Giải thích vì sao chế độ mặc định `redirect` bỏ qua quyền riêng tư.
  - Môi trường dev dùng filesystem local; bật R2 bằng biến môi trường.
- **Giới hạn upload:** khai báo đồng bộ ở cả hai lớp:
  - Traefik: middleware `buffering` với `maxRequestBodyBytes`.
  - Django/Wagtail: `DATA_UPLOAD_MAX_MEMORY_SIZE`, `WAGTAILIMAGES_MAX_UPLOAD_SIZE`.
  - Nhắc giới hạn kích thước request của gói Cloudflare Free.
- **Nén:** middleware `compress` của Traefik cho HTML; file tĩnh dùng bản nén sẵn của WhiteNoise.
- **Admin và django-axes:**
  - Đường dẫn admin lấy từ `ADMIN_URL`, chỉ mở trên `ADMIN_HOST` (mục 1).
  - Cấu hình `AxesMiddleware` và `AxesStandaloneBackend` (đặt đầu tiên trong `AUTHENTICATION_BACKENDS`), giới hạn số lần đăng nhập sai, thời gian khóa, khóa theo cặp user + IP.
  - **Lấy đúng IP client (Cloudflare → Traefik → Django):** `AXES_IPWARE_META_PRECEDENCE_ORDER = ("HTTP_CF_CONNECTING_IP", "REMOTE_ADDR")`. Cách này chỉ an toàn khi origin đã bị khóa, chỉ nhận traffic từ Cloudflare (mục 6.4). Giải thích rõ điều kiện này.
- **Cache 2 lớp:**
  - **Redis** (`django.core.cache.backends.redis.RedisCache`):
    - dùng `{% wagtailcache %}` / `{% wagtailpagecache %}`, không dùng `{% cache %}` thuần vì có thể lộ nội dung preview;
    - khóa cache gồm site + ngôn ngữ + trang.
  - **Cloudflare:** middleware gắn header `Cache-Control`:
    - trang công khai: `public, max-age=0, s-maxage=300`;
    - request đã đăng nhập, preview, admin và tìm kiếm: `private, no-store`, để userbar của Wagtail không bao giờ bị cache.
  - **Xóa cache khi publish/unpublish:**
    - dùng `wagtail.contrib.frontend_cache` với `CloudflareBackend`, `BEARER_TOKEN` có quyền Zone Cache Purge;
    - khai báo 2 backend, giới hạn bằng `HOSTNAMES`, cho 2 zone;
    - `WAGTAILFRONTENDCACHE_LANGUAGES = ["vi", "en"]`;
    - khi trang con thay đổi, xóa luôn cache các trang cha liên quan: trang chủ, chuyên mục, `NovelPage`, `NovelIndexPage`.
- **Khác:** cấu hình email (đặt lại mật khẩu) bằng setting `MAILERS` mới của Django 6.1, đọc từ biến môi trường, `WAGTAILADMIN_BASE_URL = https://<ADMIN_HOST>`, logging ra stdout.

### 6.2. Dockerfile

- **Multi-stage:**
  1. Builder: build wheels Python và build CSS bằng Tailwind CLI.
  2. Runtime: `python:3.13-slim`, cài `gettext` và thư viện runtime cần cho `psycopg` và `Pillow`.
- Chạy bằng **non-root user**.
- Chạy `compilemessages` và `collectstatic` **lúc build**, với `SECRET_KEY` giả chỉ dùng trong lúc build.
- Có `HEALTHCHECK` gọi `/healthz/`.
- Gunicorn:
  - số worker lấy từ biến môi trường (mặc định `2 × CPU + 1`);
  - đặt `--forwarded-allow-ips` bằng dải mạng Docker của Traefik;
  - có timeout; access log ra stdout.

### 6.3. `docker-compose.yml` (kết nối vào mạng Traefik có sẵn)

- **Không có `ports`** ở bất kỳ service nào.
- **Mạng:**
  - `traefik_proxy` (`external: true`; tên đọc từ biến môi trường).
  - `internal` (`internal: true`).
- **Service `web`:**
  - nối vào cả hai mạng;
  - có label **`traefik.docker.network=traefik_proxy`**. Container nằm trên 2 mạng, nên thiếu label này Traefik có thể chọn nhầm IP và trả lỗi 504.
  - các label khác:
    - `traefik.enable=true`;
    - một router cho `Host(`domaina.com`) || Host(`www.domaina.com`)` và một router cho `domainb.com`;
    - entrypoint `websecure`;
    - `tls.certresolver` lấy từ biến môi trường (phải trùng tên resolver đã khai báo trong Traefik);
    - `loadbalancer.server.port=8000`;
    - middleware chuyển hướng `www` về tên miền gốc;
    - middleware `buffering` và `compress`.
- **Service `db`:**
  - `postgres:18.6`, chỉ nằm trong mạng `internal`;
  - volume bền vững mount vào **`/var/lib/postgresql`**, không phải `/var/lib/postgresql/data` như các bản 17 trở về trước. Từ bản 18, image chính thức đặt `PGDATA=/var/lib/postgresql/18/docker`;
  - healthcheck bằng `pg_isready`;
  - `web` dùng `depends_on` với `condition: service_healthy`.
- **Service `redis`:**
  - `redis:8.2-alpine`, chỉ nằm trong mạng `internal`;
  - đặt `maxmemory` và chính sách `allkeys-lru`.
- Migration chạy như lệnh một lần (`docker compose run --rm web python manage.py migrate`), không tự chạy mỗi lần container khởi động.
- **Sao lưu và khôi phục:**
  - `pg_dump` cho database;
  - sao chép bucket R2 ra một nơi khác bằng rclone (lưu ý R2 cần `no_check_bucket = true`).

### 6.4. Cloudflare (gói Free)

- **DNS và SSL:**
  - Bật proxy cho cả 2 tên miền. SSL/TLS ở chế độ **Full (strict)**.
  - Traefik cấp chứng chỉ Let's Encrypt bằng **DNS challenge** với API token Cloudflare, token chỉ có quyền Zone DNS Edit.
- **Khóa origin**, chọn một trong hai cách và nêu ưu nhược của từng cách:
  1. **Cloudflare Tunnel:** chạy container `cloudflared` trong mạng Traefik; không mở cổng nào trên VPS.
  2. **Giới hạn IP:** chỉ cho dải IP Cloudflare vào cổng 80/443, bằng luật trong chain `DOCKER-USER` (ufw không chặn được cổng do Docker công bố). Kèm script cập nhật dải IP định kỳ.
- **Traefik:** nếu không dùng Tunnel, khai báo dải IP Cloudflare trong `forwardedHeaders.trustedIPs` của entrypoint, để log ghi đúng IP.
- **Cache Rules:**
  - Gói Free cho tối đa 10 rule.
  - Cho phép cache HTML của 2 tên miền theo header `Cache-Control` từ origin; bypass nếu không có header.
  - Luôn bypass đường dẫn admin, `/search` và `/healthz`.
- **Video:** chỉ nhúng từ YouTube. Không tự host video qua CDN, theo điều khoản gói Free.

## 7. Định dạng đầu ra

Câu trả lời sẽ rất dài, nên chia theo phase. Nếu hết độ dài, dừng ở cuối một phase và ghi rõ "Tiếp tục ở Phase N".

1. **Phase 1:** Giả định, cây thư mục, `requirements.txt`, `.env.example`, `settings/` (base/dev/production), `urls.py`.
2. **Phase 2:**
   - Page models site A (`BlogHomePage`, `NovelIndexPage`, `NovelPage`, `ReviewPage`) và site B (`NewsHomePage`, `CategoryPage`, `PostPage`).
   - Blocks, snippet `Author` và `Genre`, `ThemeSettings`, mixin chọn template, RSS feed, command `setup_sites`.
3. **Phase 3:** Templates `site_a` / `site_b` / `default`, partials (navbar có language switcher, hreflang, CSS variables, gallery lightbox, YouTube facade, spoiler), cấu hình Tailwind.
4. **Phase 4:** `Dockerfile`, `docker-compose.yml`, cấu hình gunicorn, cấu hình R2 và Cloudflare, script sao lưu.
5. **Phase 5:** Hướng dẫn chạy từng bước (dev và production) và test.

**Lệnh bắt buộc có trong hướng dẫn (Phase 5):**
- `makemessages -l vi -l en --ignore=venv/*`, `compilemessages`;
- `migrate`, `setup_sites`, `createsuperuser`;
- cách kiểm tra chứng chỉ SSL, định tuyến trên Traefik và header cache của Cloudflare (`cf-cache-status`).

**Test tối thiểu (pytest):**
- mỗi host trả về đúng bộ template;
- `/en/` dùng đúng locale, `/` là tiếng Việt;
- có thẻ `hreflang` và `x-default`;
- language switcher quay về trang chủ khi bài chưa có bản dịch;
- validator mã màu từ chối giá trị không hợp lệ;
- `ReviewPage` không cho trùng số kỳ trong cùng một truyện; mục lục và điều hướng kỳ trước/sau đúng thứ tự;
- feed RSS của một truyện chỉ chứa các kỳ đã xuất bản, đúng ngôn ngữ;
- `EmbedBlock` từ chối URL không phải YouTube;
- request đã đăng nhập nhận `Cache-Control: private`;
- `/admin/` trả 404, admin chỉ mở trên `ADMIN_HOST`;
- django-axes khóa sau N lần đăng nhập sai.
