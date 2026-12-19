# Importing articles from Google Docs, Word and Markdown

Review episodes (site A) and news posts (site B) can be written outside Wagtail and imported.
On the **create** or **edit** page of a review episode or a post, use the import button in the
footer next to **Save draft**; its arrow lists the other formats:

- **Import from Google Docs** (only when the Google Picker is set up, see below)
- **Import from Word (.docx)**
- **Import from Markdown (.md)**

The import only **fills the form**: nothing is saved until you press *Save draft* or
*Publish*, so you can check the result first. On an existing page the import replaces the
title and the body after a confirmation, and the URL (slug) is never changed.

For a new episode, the episode number, chapter range, author and the `ky-N` slug are still
prefilled; the document fills the title and the body.

## How to format the document

The same rules apply to all three formats.

| You write | You get |
|---|---|
| First line as **Heading 1** (Markdown `# …`) | The page title |
| **Heading 2** (Markdown `## …`) | Section heading (H2, shown in the table of contents) |
| **Heading 3** (`### …`) | Sub-section heading (H3, in the table of contents) |
| Heading 4–6 | Small heading (H4) |
| Normal paragraphs, **bold**, *italic*, links, bulleted and numbered lists | Rich text |
| A paragraph starting with `>` | Quote box. A line starting with `—` right after it (or as its last line) is the source: `— Tác giả` |
| A paragraph that is only a YouTube link | YouTube video |
| `[spoiler]` on its own line … `[/spoiler]` on its own line | Collapsible spoiler box. Give it a label with `[spoiler: Kết truyện]` |
| Images in a Google Doc | Image blocks (added to the Wagtail image library) |
| Tables (Word, Google Docs, Markdown pipe tables) | Table block; the first row is the header. Inside a spoiler: plain lines, cells separated by a vertical bar |
| A bulleted list whose items all start with `[ ]` or `[x]` (Markdown `- [ ] Đọc chương 1`) | Checklist; `[x]` items are ticked |

Not imported, so add them in the editor after importing:

- Images in Word and Markdown files. Upload them in Wagtail; this keeps the server from
  downloading arbitrary URLs.
- Colours, fonts, underline, text alignment and other styling. The site's design takes care of these.
- Raw HTML in Markdown. Only the formatting listed above is kept, and `<script>`, `<iframe>`
  and similar tags are removed.
- Headings or quotes inside a spoiler. They become bold and italic text there. Checklists inside a
  spoiler stay a normal bulleted list.

If the document has no Heading 1 at the top, the title comes from the Google Doc's name, the
Word document's *Title* property, or the Markdown file name. You can edit it before saving.

### Example (Markdown)

[docs/samples/review-episode.md](samples/review-episode.md) is a complete sample you can copy.

```markdown
# Đại chiến phần 3

Kỳ này tác giả đẩy nhịp truyện lên rất nhanh, **nhiều plot twist**.

## Diễn biến chính

- Nhân vật chính rời tông môn
- Gặp lại sư phụ cũ

> Kẻ mạnh không phải là kẻ không bao giờ ngã.
> — Lời sư phụ

https://www.youtube.com/watch?v=VIDEO_ID

[spoiler: Kết chương 60]
Sư phụ thật ra là **phản diện**.
[/spoiler]

## Đánh giá

Điểm cộng là phần đối thoại, điểm trừ là tiết tấu cuối hơi vội.
```

In Google Docs or Word, use the same text with the built-in heading styles
(*Heading 1*, *Heading 2*, …) instead of `#`.

## Setting up Google Docs import (once, by an administrator)

Word and Markdown import need no setup. For Google Docs, the editor signs in with Google in
the browser and picks a document, and the browser sends the document to Wagtail.

1. In the [Google Cloud console](https://console.cloud.google.com/), create a project (or
   reuse one) and enable the **Google Docs API** and the **Google Picker API**.
2. Configure the **OAuth consent screen**. Choose *Internal* if your editors share a Google
   Workspace domain. Otherwise choose *External* and add the editors as test users: the app
   asks for read-only access to Docs and Drive (`documents.readonly`, `drive.readonly`), so it
   stays in testing mode rather than going through Google verification.
3. **Credentials → Create credentials → OAuth client ID**, type *Web application*. Under
   *Authorized JavaScript origins* add the admin address, for example `https://domaina.com`,
   and for local testing `http://domaina.localhost:8580`.
4. **Credentials → Create credentials → API key**. Restrict it to the *Google Picker API*,
   with *HTTP referrers* set to the same admin addresses.
5. Put the values in `.env` and restart the `web` container:

   ```bash
   GOOGLE_DOCS_CLIENT_ID=1234567890-abc.apps.googleusercontent.com
   GOOGLE_DOCS_PROJECT_ID=your-project-id
   GOOGLE_DOCS_PICKER_API_KEY=AIza...
   ```

   The client ID, project ID and API key are used in the editor's browser, so they are not
   secrets. Never put the OAuth **client secret** in `.env`: it is not needed.

"Import from Google Docs" appears once both `GOOGLE_DOCS_CLIENT_ID` and
`GOOGLE_DOCS_PICKER_API_KEY` are set.

## For developers

- Code: `core/content_import.py` (mapper, Markdown parser, upload pickers), the hooks at the end
  of `core/wagtail_hooks.py`, and `ArticleImportMixin` on `ReviewPage` and `PostPage`.
- Package: [wagtail-content-import](https://github.com/torchbox/wagtail-content-import). It
  parses Google Docs and `.docx`; this project adds Markdown and maps everything onto
  `ArticleStreamBlock`.
- To make another page type importable, add `ArticleImportMixin` to it. The page needs a
  `body = StreamField(ArticleStreamBlock())`.
- Tests: `tests/test_content_import.py`.
