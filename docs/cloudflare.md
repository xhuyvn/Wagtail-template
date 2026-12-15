# Cloudflare (gói Free): DNS, SSL, R2, Cache, khoá origin

## 1. DNS và SSL

1. Thêm 2 zone `domaina.com`, `domainb.com`. Bản ghi `A @` và `A www` trỏ về IP VPS, **Proxied** (đám mây cam).
   Nếu dùng Cloudflare Tunnel (mục 3, cách 1) thì thay bằng CNAME tới tunnel; Cloudflare tạo khi thêm *Public hostname*.
2. **SSL/TLS → Overview → Full (strict)**. Origin (Traefik) phải có chứng chỉ hợp lệ.
3. Traefik lấy chứng chỉ Let's Encrypt bằng **DNS challenge** (`traefik/traefik.example.yml`):
   * Tạo API token: *My Profile → API Tokens → Create Token → Edit zone DNS*. Quyền **Zone · DNS · Edit**, Zone Resources: chỉ 2 zone này.
   * Truyền cho Traefik qua env `CF_DNS_API_TOKEN`.
   * DNS challenge chạy được cả khi cổng 80 đóng và khi dùng Tunnel.
4. **Không** bật *Always Use HTTPS* / *HSTS* / *Transform Rules → security headers* ở Cloudflare: Django đã đặt các header này (đặt một nơi duy nhất). Cloudflare chỉ làm CDN.
5. `SECURE_HSTS_SECONDS`: để 3600 lúc đầu, sau khi kiểm tra HTTPS mọi nơi thì nâng lên 31536000. Chỉ bật `SECURE_HSTS_INCLUDE_SUBDOMAINS=True` khi mọi subdomain (kể cả `media.domaina.com`) đều có HTTPS.

## 2. Media trên R2

1. **R2 → Create bucket** `wagtail-media` (location: Automatic).
2. **Settings → Custom Domains → Connect domain**: `media.domaina.com` (phải thuộc zone đang dùng Cloudflare). **Không bật `r2.dev`** (r2.dev bị giới hạn tốc độ, không có cache CDN, không dùng cho production).
3. **R2 → Manage API tokens → Create API token**: quyền *Object Read & Write*, **Apply to specific buckets only → wagtail-media**. Ghi `Access Key ID`, `Secret Access Key` vào `.env` (`R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`), cùng với `R2_ACCOUNT_ID`.
4. `.env`: `USE_R2=True`, `R2_BUCKET_NAME=wagtail-media`, `R2_CUSTOM_DOMAIN=media.domaina.com`.
5. Django ghi object với `Cache-Control: public, max-age=31536000, immutable`. Tên file không bị ghi đè (`file_overwrite=False`), và rendition có hash trong tên, nên cache vĩnh viễn an toàn.
6. (Tuỳ chọn) **CORS** cho bucket nếu cần tải font hoặc ảnh qua JS: `AllowedOrigins: https://domaina.com, https://domainb.com`, `AllowedMethods: GET`.

### Tài liệu riêng tư

* `WAGTAILDOCS_SERVE_METHOD = "serve_view"`: mọi lượt tải document đi qua Django, nên quyền của collection (đăng nhập / mật khẩu / nhóm) luôn được kiểm tra.
* Ở chế độ mặc định `redirect`, Wagtail trả 302 tới URL object trên `media.domaina.com`. URL đó là public, ai có link cũng tải được, và Cloudflare có thể cache. Như vậy quyền riêng tư bị bỏ qua.
* Với tài liệu nhạy cảm: tạo bucket **private** thứ hai (không gắn custom domain), dùng custom document model có `FileField(storage=...)` trỏ tới S3Storage của bucket đó (`querystring_auth=True`), vẫn với `serve_view`.

## 3. Khoá origin (chọn MỘT cách)

`AXES_IPWARE_META_PRECEDENCE_ORDER = ("HTTP_CF_CONNECTING_IP", "REMOTE_ADDR")` chỉ an toàn khi **chỉ Cloudflare** gọi được tới origin. Nếu không, kẻ tấn công gọi thẳng IP VPS và tự đặt `CF-Connecting-IP`.

### Cách 1 — Cloudflare Tunnel

* *Zero Trust → Networks → Tunnels → Create tunnel (cloudflared)*, lấy token đưa vào `.env` (`CLOUDFLARE_TUNNEL_TOKEN`).
* `docker compose --profile tunnel up -d cloudflared`. Container này nằm trong mạng `traefik_proxy`.
* *Public hostnames*: `domaina.com`, `www.domaina.com`, `domainb.com`, `www.domainb.com` → `https://traefik:443` với *Origin Server Name* = hostname tương ứng (hoặc `http://traefik:80` nếu Traefik có entrypoint HTTP nội bộ).
* Đóng hẳn cổng 80/443 trên firewall VPS.

| Ưu | Nhược |
|----|-------|
| Không mở cổng nào trên VPS; IP VPS không lộ | Thêm một thành phần (`cloudflared`) phải theo dõi |
| Không cần cập nhật danh sách IP Cloudflare | Mọi traffic phụ thuộc tunnel; cấu hình hostname ở dashboard Zero Trust |
| Chống quét / DDoS trực tiếp vào IP | Traefik thấy IP của `cloudflared`; IP thật chỉ có trong `CF-Connecting-IP` |

### Cách 2 — Giới hạn IP Cloudflare bằng `DOCKER-USER`

* Docker publish cổng bằng iptables NAT, đi **trước** chain INPUT của ufw, nên **ufw không chặn được** cổng do Docker publish. Luật phải nằm trong chain `DOCKER-USER`.
* `sudo EXT_IFACE=eth0 ./scripts/cloudflare-ips.sh`: tạo chain `CLOUDFLARE-ONLY`, chỉ cho dải IP Cloudflare (v4 + v6) vào 80/443, còn lại DROP.
* Cron hằng ngày để cập nhật dải IP, và chạy lại sau khi reboot (systemd unit hoặc `@reboot`).
* Traefik: khai báo dải IP Cloudflare trong `entryPoints.websecure.forwardedHeaders.trustedIPs` (đã có trong `traefik/traefik.example.yml`), để access log ghi đúng IP client.

| Ưu | Nhược |
|----|-------|
| Không cần thêm container; đường đi ngắn nhất | Phải cập nhật dải IP định kỳ (script + cron) |
| Traefik thấy IP Cloudflare thật, log rõ ràng | IP VPS vẫn lộ (bị quét cổng; nhưng gói tin bị DROP) |
| Dễ debug | Sai một luật iptables có thể chặn nhầm; phải nhớ IPv6 |

Kiểm tra: từ máy ngoài `curl -k --resolve domaina.com:443:<IP VPS> https://domaina.com/` phải bị timeout.

## 4. Cache Rules (gói Free: tối đa 10 rule)

*Caching → Cache Rules* (tạo ở **mỗi zone**). Thứ tự quan trọng: rule bypass đặt sau, vì rule sau ghi đè rule trước.

1. **Cache HTML theo origin**
   * When: `(http.host in {"domaina.com"})` (zone B: `"domainb.com"`)
   * Then: *Eligible for cache*; *Edge TTL → Use cache-control header if present, bypass cache if not*; *Browser TTL → Respect origin*.
   * Origin gửi `public, max-age=0, s-maxage=300` cho trang công khai và `private, no-store` cho trang cá nhân, nên Cloudflare tự làm đúng.
2. **Bypass admin / search / healthz**
   * When: `starts_with(http.request.uri.path, "/quan-tri-he-thong/") or starts_with(http.request.uri.path, "/search") or starts_with(http.request.uri.path, "/en/search") or http.request.uri.path eq "/healthz/"`
   * Then: *Bypass cache*.
3. (Tuỳ chọn) **Bypass khi có cookie phiên**: `http.cookie contains "sessionid"` → *Bypass cache*.

Kiểm tra bằng header `cf-cache-status` (`HIT`, `MISS`, `BYPASS`, `DYNAMIC`); xem README, Phase 5.

### Purge tự động

* API token: *Create Custom Token* → quyền **Zone · Cache Purge · Purge**, Zone Resources: 2 zone. Đặt vào `CLOUDFLARE_PURGE_TOKEN`; Zone ID (*Overview → API*) vào `CLOUDFLARE_ZONE_ID_A/B`.
* Khi publish/unpublish: Wagtail purge chính trang đó (cả `/` và `/en/`), `core/signals.py` purge các trang cha liên quan và feed RSS.

## 5. Video

Chỉ nhúng YouTube (`YouTubeBlock`, facade + `youtube-nocookie.com`). Không tự host video qua Cloudflare CDN: điều khoản gói Free/Pro/Business không cho phục vụ lượng lớn video/nội dung không phải trang web qua CDN. Dùng YouTube hoặc Cloudflare Stream nếu cần.

## 6. Giới hạn kích thước upload

* Cloudflare Free: tối đa **100 MB** mỗi request.
* Traefik: `buffering.maxRequestBodyBytes` (`TRAEFIK_MAX_BODY_BYTES`, mặc định 20 MB).
* Django: `MAX_UPLOAD_MB` → `DATA_UPLOAD_MAX_MEMORY_SIZE`, `WAGTAILIMAGES_MAX_UPLOAD_SIZE`.
* Giữ `TRAEFIK_MAX_BODY_BYTES = MAX_UPLOAD_MB × 1048576` và ≤ 100 MB.
