# Aurora theme (site A): how to change the look

Site A uses the **"Trăng & Kim"** (moon and gold) design: a full-width banner from your hero picture,
glass panels over the fixed starry background, thin gold lines, a gold glow, cinnabar seal scores
and golden dust in the banner.

Almost everything you may want to change is a **CSS variable** in one place:

> `core/static/css/theme-aurora.css`, in the two blocks marked **TUNING**:
> `:root { … }` is the **light** theme, `.dark { … }` is the **dark** theme.

Change the value, save, and reload the page (dev server). In production, rebuild the image
(`docker compose build && docker compose up -d`). Static files get a new hashed name on each
build, so you do not need to purge the Cloudflare cache for CSS.

A variable set only in `:root` also applies to the dark theme unless `.dark` sets it again.

---

## 1. Transparency (glass)

| Variable | What it does | Default (light / dark) |
|---|---|---|
| `--au-glass-alpha` | Opacity of cards, sections, the shelf, the footer. `0` = fully see-through, `1` = solid. | `0.62` / `0.52` |
| `--au-header-alpha` | Opacity of the top menu bar. It becomes 0.2 more solid once you scroll. | `0.7` / `0.55` |
| `--au-glass-blur` | How much the background is blurred behind glass. `0px` turns the blur off. | `16px` |
| `--au-glass-rgb` | Tint of the glass, as `r g b` (spaces, no commas, no alpha). | `255 253 248` / `11 19 38` |

Examples:

```css
.dark {
  --au-glass-alpha: 0.75;   /* darker, easier to read */
  --au-glass-blur: 24px;    /* softer background */
  --au-glass-rgb: 20 12 40; /* violet tint */
}
```

**Only one section:** variables cascade, so you can override them on a single element in a template:

```html
<section class="au-section" style="--au-glass-alpha: 0.9">…</section>
```

## 2. Lines

| Variable | What it does | Default (light / dark) |
|---|---|---|
| `--au-line-rgb` | Colour of the hairlines around panels and between rows, as `r g b`. | `184 137 60` / `217 179 108` (gold) |
| `--au-line-alpha` | Strength of panel borders. | `0.38` / `0.32` |
| `--au-line-soft-alpha` | Strength of row dividers. | `0.2` |
| `--au-line-width` | Thickness of panel borders. | `1px` |
| `--au-radius` | Corner rounding of panels, cards and buttons. `0` = sharp, `14px` = soft. | `6px` |

The **moving gold line** (under the banner, under section titles and on the shelf) is the class
`au-gold-line`. Its speed is the `6s` in `.au-gold-line { … animation: au-sheen 6s … }`; a larger
number is slower. To keep the line but stop the movement, delete `animation: au-sheen 6s linear infinite;`.
To remove a line, delete the `<div class="au-gold-line …">` from the template.

## 3. Fonts

| Variable | Used for | Default |
|---|---|---|
| `--au-font-serif` | Titles, the logo, numbers, the seal | `"Cormorant Garamond"` |
| `--au-font-sans` | Body text, menus, buttons | `"Be Vietnam Pro"` |
| `--au-display` | Banner and page title size | `clamp(3.5rem, 1.6rem + 5vw, 6.5rem)` |
| `--au-h1`, `--au-h2`, `--au-h3` | Heading sizes | see the file |

To use another Google font:

1. Check on Google Fonts that it supports **Vietnamese** (filter "Language: Vietnamese"),
   or accents like ỗ, ự, ẫ will fall back to another font.
2. Add it to the font `<link>` in `templates/site_a/base.html`, for example
   `family=Noto+Serif+Display:wght@500;600`.
3. Set the variable: `--au-font-serif: "Noto Serif Display", Georgia, serif;`

Sizes use `clamp(min, preferred, max)`: the size grows with the screen width but stays between
`min` and `max`. Change only the first and last numbers if unsure.

## 4. Banner (homepage)

| Variable | What it does | Default |
|---|---|---|
| `--au-hero` | The banner picture (light and dark themes each have their own). | `hero-light.webp` / `hero-dark.webp` |
| `--au-hero-position` | Which part of the picture stays in view when it is cropped: `x% y%`. | `70% 30%` |
| `--au-hero-height` | Banner height. | `clamp(30rem, 78vh, 46rem)` |
| `--au-hero-veil` | Darkens the picture to make text easier to read: `0` = none, `0.4` = 40%. | `0` |

To **replace the picture**, put your files in `core/static/site_a/` (WebP, about 2400 px wide,
keep the left side calm because the text sits there) and point the variable at them:

```css
:root { --au-hero: url("../site_a/my-banner-light.webp"); }
.dark { --au-hero: url("../site_a/my-banner-dark.webp"); }
```

The same picture also appears behind the novel list page title (`au-hero-art`).

**Golden dust:** the number of particles is `data-particles="30"` on the `<canvas>` in
`templates/site_a/novels/blog_home_page.html`. `0` or deleting the `<canvas>` turns it off.
Visitors who turned on "reduce motion" see still dots.

## 5. Page background (behind everything)

| Variable | What it does | Default |
|---|---|---|
| `--au-full-art` | The fixed full-screen background picture. | `aurora-full-bg-light.webp` / `aurora-full-bg-dark.webp` |
| `--au-full-base` | Colour shown while the picture loads, and behind it. | `#f5f7ff` / `#070d1c` |
| `--au-full-tint` | A colour laid over the picture (use an `rgba` with low alpha). | very light |

Without touching code, an editor can replace the background in the admin:
**Settings → Theme settings → Background image**. That picture is used in both themes and
overrides `--au-full-art`.

## 6. Section backgrounds

| Variable | What it does | Default |
|---|---|---|
| `--au-section-bg` | Background of grouped sections (the bookshelf panel, class `au-section`). | the glass colour |

Examples:

```css
.dark { --au-section-bg: rgb(7 13 28 / 0.85); }   /* darker shelf */
.dark { --au-section-bg: var(--au-bg); }          /* solid, no glass */
```

Cards (`au-glass`, `au-story`) use the glass settings from section 1.

## 7. Glow and colours

| Variable | What it does | Default (light / dark) |
|---|---|---|
| `--au-glow-strength` | All glows: titles, buttons, seals, card hover. `0` = off, `1.5` = stronger. | `0.6` / `1` |
| `--au-gold` | Accent: buttons, big numbers, lines on hover. | `#b8893c` / `#d9b36c` |
| `--au-gold-strong` | Accent used as text (darker in light mode so it stays readable). | `#8f6421` / `#e6c483` |
| `--au-on-gold` | Text colour on gold buttons. | `#1a1206` |
| `--au-seal` | The red score stamp. | `#b8453a` |
| `--au-ink`, `--au-ink-soft`, `--au-muted` | Main, secondary and quiet text. | see the file |

Keep text readable: text colours need a contrast of at least 4.5:1 against the glass behind them.
If you make the glass more transparent, check the page over the brightest part of the background.

## Where each part lives

| Part | Template |
|---|---|
| Top menu, footer | `templates/site_a/base.html` |
| Banner, featured review, "Kỳ review mới", "Kệ truyện" | `templates/site_a/novels/blog_home_page.html` |
| Review card (with seal) | `templates/site_a/novels/_review_card.html` |
| Novel cover card | `templates/site_a/novels/_novel_card.html` |
| Novel list, novel, review pages | `templates/site_a/novels/novel_index_page.html`, `novel_page.html`, `review_page.html` |
