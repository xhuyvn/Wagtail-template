# CLAUDE.md

Wagtail CMS multi-site, bilingual (vi default, en), deployed with Docker behind an existing
Traefik and Cloudflare Free (CDN + R2). Original spec: `prompt-wagtail-multisite-traefik.md`.
Full docs: `README.md` (phases 1–5, run guide) and `docs/cloudflare.md`. Security review, release checklist and MVP2 backlog: `docs/security-review.md`.

## Stack (pinned in requirements.txt)

Python 3.13 · Django 6.1.4 · Wagtail 8.1.1 · wagtail-localize 1.15 · PostgreSQL 18.6 · Redis 8.2.
Wagtail 8.1 is not LTS: bump patch releases, and check wagtail-localize compatibility before a
minor or major upgrade.

## Layout

| Path | What |
|------|------|
| `config/settings/{base,dev,production,test}.py` | django-environ, reads `.env` (see `.env.example`) |
| `config/urls.py` | admin, documents, sitemap, robots, healthz **outside** `i18n_patterns`; search + Wagtail inside (`prefix_default_language=False`) |
| `core/` | shared: `slugs.py` (Vietnamese → ASCII slugs), `rich_text.py` (custom Draftail features, editor feature lists), `writing_templates.py` (start a page from a WritingTemplate snippet), `wagtail_hooks.py` (dashboard quick actions, editor slug JS), `blocks.py` (ArticleStreamBlock, YouTubeBlock, ChecklistBlock, ArticleTableBlock), `models.py` (ThemeSettings, SiteTemplateMixin, SeoMixin, Author, Genre), `middleware.py`, `signals.py` (Cloudflare purge), `views.py`, `templatetags/core_tags.py`, `management/commands/setup_sites.py` |
| `novels/` | Site A `domaina.com`: BlogHomePage → NovelIndexPage → NovelPage → ReviewPage |
| `news/` | Site B `domainb.com`: NewsHomePage → CategoryPage → PostPage |
| `templates/partials/` | `skeleton.html` (HTML shell), head meta, hreflang, theme vars, switcher, `blocks/` |
| `templates/{site_a,site_b,default}/` | per-site template sets, `default/` is the fallback |
| `core/static/css/theme-{aurora,aitech}.css` | site A "Aurora · Trăng & Kim" (full-width banner, glass panels, gold lines, glow, seal scores; tunable variables in the TUNING blocks, guide in `docs/aurora-theme.md`) and site B "AITECH24H Cover" (full-width, Midnight / Amber, one accent, sticky header) designs: plain CSS in `@layer components`, so they work with the dev Tailwind CDN too; theme art in `core/static/site_{a,b}/` |
| `tailwind/input.css` | Tailwind v4, built by the standalone CLI in the Dockerfile, scans `templates/` only |
| `locale/{vi,en}/` | `.po` files; msgids are Vietnamese |
| `docs/content-import.md` | importing from Google Docs, Word, Markdown: writing rules and Google Picker setup |
| `scripts/` | backup/restore, `cloudflare-ips.sh` (DOCKER-USER), `fill_en_po.py` |

## Commands

```bash
python3.13 -m venv .venv && source .venv/bin/activate && pip install -r requirements-dev.txt
pytest                                   # SQLite in-memory (config.settings.test)
TEST_DATABASE_URL=postgres://user@127.0.0.1:5432/db pytest --create-db   # PostgreSQL
DJANGO_SETTINGS_MODULE=config.settings.test python manage.py makemigrations core novels news
python manage.py makemessages -l vi -l en --ignore=venv/* --ignore=.venv/*
python scripts/fill_en_po.py             # fills empty English msgstr from its dictionary (and replaces fuzzy guesses)
python manage.py compilemessages --ignore=venv/* --ignore=.venv/*
python manage.py setup_sites             # idempotent: locales, sites, sample pages, en translations
```

Production: `docker compose build && docker compose run --rm web python manage.py migrate && docker compose up -d`.
Migrations are never run automatically on container start.

## Rules

- **Site lookup:** never use `request.site`. Use `Site.find_for_request(request)` in Python and `{% wagtail_site as current_site %}` in templates.
- **Templates:** every page model uses `SiteTemplateMixin`. Templates live at `<template_set>/<app>/<model_snake>.html`, with a fallback to `default/...`. The set comes from `ThemeSettings.template_set`; never hard-code a hostname.
- **Translations:**
  - A new page or snippet field needs a decision on translation: add it to `override_translatable_fields` as `SynchronizedField` (images, dates, authors, numbers, flags) or `TranslatableField` (text).
  - Translatable snippets use `TranslatableMixin`. Don't use tags for things that need translating.
- **Page tree:** set `parent_page_types` / `subpage_types` on every new page type.
- **Slugs:** ASCII only (`gia-vang`, not `giá-vàng`). Every page model starts with `AsciiSlugMixin` (`core/slugs.py`); `core/static/js/admin-slug.js` fixes Wagtail's preview, which turns "đ" into "dj". Old Vietnamese slugs: `python manage.py fix_slugs --apply` (creates redirects).
- **Admin shortcuts (both sites):** "Truyện" / "Bài viết" listings are `PageListingViewSet`s in `novels/` and `news/wagtail_hooks.py` (posts filter by category); "+ Kỳ mới" on novels and "+ Bài mới" on categories in the page explorer, default locale only; the dashboard "Viết nhanh" panel (`core/wagtail_hooks.py`) has one section per site. A new episode is prefilled by `ReviewPage.next_episode_defaults`.
- **Content import:** Google Docs / Word / Markdown fill `ReviewPage` and `PostPage` via `ArticleImportMixin` (`core/content_import.py`); writing rules and Google setup in `docs/content-import.md`. Keep `ArticleMapper` in step with `ArticleStreamBlock`. Never fetch image URLs from Markdown or Word (server-side request risk); Google Docs images are fetched only from `https://*.googleusercontent.com` (`is_allowed_image_url`).
- **Rich text editor (Draftail):** `ArticleStreamBlock.paragraph` and the spoiler text use `ARTICLE_FEATURES` / `SPOILER_FEATURES` from `core/rich_text.py`; never hard-code a feature list there. Custom features (`mark` highlight, `callout` box, `wordcount` toolbar counter) follow the Wagtail "Extending the Draftail editor" docs; their converters are imported lazily (blocks load while models are loading). Changing a feature list alters StreamField migrations, so run makemigrations. Style new markup in `.rich-text` (`core/static/css/app.css`) and editor-side in `core/static/css/admin-draftail.css`.
- **Translatable blocks:** wagtail-localize only knows core block types and raises "Unrecognised StreamField block type" for others. A new block that is not built from Char/Text/RichText/Struct/List/Stream/Chooser blocks must implement `get_translatable_segments` and `restore_translated_segments`, as `ArticleTableBlock` does (`wagtail.contrib.table_block`, plain-text cells).
- **Writing templates:** `WritingTemplate` snippets ("Mẫu bài viết" menu) hold a starting `ArticleStreamBlock` body. The add form for `ReviewPage` / `PostPage` shows `WritingTemplatePanel`; `?mau=<id>` is read by a `before_create_page` hook and copied into the new page by the `init_new_page` signal (nothing is saved). A page type opts in with `writing_template_kind` and the panel. A template's `image` fills the page's featured-image field (named by `writing_template_image_field`) and its `page_description` fills `search_description`. `setup_sites` creates the starter templates (`STARTER_TEMPLATES`) if missing. "Lưu làm mẫu" (page header "…" menu and explorer "More" menu, `core/admin_views.py`) copies a page's latest revision body, featured image and search description into a new template; it needs `core.add_writingtemplate` and edit permission on the page.
- **Responsive images:** front-end photos use `{% picture img fill-{…} format-{avif,webp} sizes="…" %}` (WebP is the `<img>` fallback); give every one a `sizes` that matches its layout. `picture { display: contents; }` in `app.css` keeps `<img>` layout classes working, so keep layout classes on the tag, not on a wrapper `picture` selector. Logos, author avatars, OG and theme background images stay single `{% image %}` renditions.
- **UI strings:** wrap them in `{% translate %}` / `{% blocktranslate %}` with Vietnamese source text. Add the English text to `scripts/fill_en_po.py`, then run makemessages → fill_en_po → compilemessages.
- **Light/dark:** `partials/theme_init.html` sets `.dark` on `<html>` before paint; `site.js` toggles it and saves it in localStorage. Style dark mode with the `.dark` tokens in the theme CSS, not with Tailwind `dark:` (that variant follows the OS only).
- **Theme colours:** always validate with `hex_color_validator` (`^#[0-9A-Fa-f]{6}$`), because the values are injected into CSS.
- **Security headers:**
  - Set them only in Django (`production.py`), never in Traefik or Cloudflare.
  - Keep `X_FRAME_OPTIONS = "DENY"`; Wagtail's preview views override it themselves.
- **Caching:**
  - `CacheControlMiddleware` decides public (`s-maxage=300`) versus `private, no-store`. Logged-in users, previews, admin, search and pages with a privacy setting (`is_restricted_page`, set by a `before_serve_page` hook) must stay private.
  - For fragment caching use `{% wagtailpagecache %}` / `{% wagtailcache %}`, never plain `{% cache %}`.
- **New listing pages:** if one must be purged when a child page is published, add its model to `LISTING_MODELS` in `core/signals.py`.
- **Admin:** it is served only on `ADMIN_HOST` at `ADMIN_URL`, and `/admin/` returns 404. Don't mount `django.contrib.admin`.
- **django-axes:** `AXES_IPWARE_META_PRECEDENCE_ORDER` trusts `CF-Connecting-IP`. That is only safe while the origin is locked to Cloudflare.
- **YouTube embeds:** `YouTubeBlock` accepts YouTube URLs only and renders as a facade; keep it that way, because the Cloudflare Free terms rule out self-hosted video.
- **Upload limits:** keep `MAX_UPLOAD_MB` (Django) and `TRAEFIK_MAX_BODY_BYTES` (Traefik) in sync, and at most 100 MB (the Cloudflare Free limit).
- **Tests:** every change gets pytest coverage in `tests/`, and `pytest` must pass before committing.

## Known gotchas

- Translating a parent and its children in one transaction can leave a stale treebeard `numchild=0` on translated parents, which causes 404s. `setup_sites` recounts after commit; otherwise run `python manage.py fixtree`.
- `ReviewPage.clean()` checks for duplicate episode numbers. A page being created isn't in the tree yet, so `ReviewPageForm` passes the parent in as `_validation_parent`.
- The healthcheck: `HealthCheckMiddleware` answers `/healthz/` before host validation, so `ALLOWED_HOSTS` stays strict.
- The sandbox may have no Docker daemon. If `docker build` was not run, say so.

## Git workflow

Work on a feature branch, commit, push and open a PR against `main`. Merge only when the user asks.
