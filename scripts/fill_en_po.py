"""Fill English msgstr for the UI strings (source language is Vietnamese).

Run after makemessages:  python scripts/fill_en_po.py
Only empty msgstr entries are filled, so manual edits are kept.
"""
from pathlib import Path

import polib

EN = {
    "Tiếng Việt": "Tiếng Việt", "English": "English",
    "Chỉ chấp nhận URL video YouTube.": "Only YouTube video URLs are allowed.",
    "Tiêu đề": "Heading", "Trích dẫn": "Quote", "Nguồn": "Source", "Chú thích": "Caption",
    "Toàn chiều rộng": "Full width", "Căn giữa": "Centered", "Nhãn": "Label",
    "Nhập mã màu Hex dạng #RRGGBB.": "Enter a hex colour in the form #RRGGBB.",
    "Site A — Blog review truyện": "Site A — Novel review blog", "Site B — Báo điện tử": "Site B — News",
    "Bộ template dùng cho site này. Để trống: dùng templates/default/.":
        "Template set for this site. Empty: use templates/default/.",
    "Màu sắc": "Colours", "Giao diện": "Theme", "Ảnh Open Graph": "Open Graph image", "Tên": "Name",
    "Giới thiệu": "Bio", "Tác giả bài viết": "Writer", "Tên thể loại": "Genre name", "Thể loại": "Genre",
    "Trang chủ báo (Site B)": "News home (Site B)", "Chuyên mục": "Section", "Ngày xuất bản": "Publish date",
    "Tác giả": "Author", "Ảnh đại diện": "Featured image", "Tin nổi bật": "Featured", "Nội dung": "Body",
    "Bài viết": "Article", "Trang chủ blog (Site A)": "Blog home (Site A)", "Danh sách truyện": "Novels",
    "Đang ra": "Ongoing", "Hoàn thành": "Completed", "Tạm ngưng": "On hiatus", "Tên gốc": "Original title",
    "Tác giả truyện": "Novel author", "Ảnh bìa": "Cover", "Trạng thái": "Status",
    "Tổng số chương": "Total chapters", "Link nguồn đọc / NXB": "Source / publisher link",
    "Điểm tổng (1–10)": "Overall score (1–10)", "Tóm tắt (không spoiler)": "Summary (spoiler-free)",
    "Truyện": "Novel", "Số kỳ": "Episode number", "Từ chương": "From chapter", "Đến chương": "To chapter",
    "Điểm kỳ này": "Episode score", "Có spoiler": "Contains spoilers", "Người viết": "Writer",
    "Ảnh đại diện (tuỳ chọn)": "Featured image (optional)", "Kỳ review": "Review episode",
    "Chương kết thúc phải lớn hơn hoặc bằng chương bắt đầu.": "The last chapter must be ≥ the first chapter.",
    "Số kỳ %(n)s đã tồn tại trong truyện này.": "Episode %(n)s already exists for this novel.",
    "Kỳ": "Episode", "Không tìm thấy trang.": "Page not found.", "Về trang chủ": "Back to home",
    "Tìm kiếm": "Search", "Không tìm thấy kết quả nào.": "No results found.",
    "Cảnh báo spoiler": "Spoiler warning", "Phát video": "Play video", "Ngôn ngữ": "Language",
    "Phân trang": "Pagination", "Trước": "Previous", "Sau": "Next", "Bài liên quan": "Related articles",
    "Tìm": "Search", "Bỏ qua tới nội dung": "Skip to content", "Kỳ review mới": "Latest reviews",
    "Đọc tiếp": "Read more", "Chưa có bài viết.": "No articles yet.", "Tất cả": "All", "Lọc": "Filter",
    "Không có truyện nào.": "No novels.", "Điểm": "Score", "Theo dõi qua RSS": "Follow via RSS",
    "Đã review tới chương %(x)s": "Reviewed up to chapter %(x)s", "Mục lục": "Contents",
    "chương": "chapters", "Mới nhất": "Latest", "Chưa có kỳ review nào.": "No episodes yet.",
    "Bài viết có tiết lộ nội dung truyện.": "This article reveals plot details.",
    "Điều hướng kỳ": "Episode navigation", "Tin mới nhất": "Latest news", "Theo dõi": "Follow",
    # Aurora (site A) / AITECH24H (site B) designs
    "Đổi giao diện sáng/tối": "Switch light/dark theme", "Giao diện tối": "Dark theme",
    "Giao diện sáng": "Light theme", "Mở menu": "Open menu", "Khám phá": "Explore", "Nổi bật": "Featured",
    "Khám phá tin mới": "Explore the latest", "Đọc theo chuyên mục": "Browse by section",
    "Tiêu điểm": "In focus", "Xem chuyên mục": "Open section", "Xem tất cả": "View all",
    "Về tác giả": "About the author", "Điều hướng chính": "Main navigation", "Trang chủ": "Home",
    "Tìm truyện, kỳ review…": "Search novels and reviews…", "Review truyện": "Novel reviews",
    "Đọc kỳ mới nhất": "Read the latest episode", "Tóm tắt": "Summary", "Tiến độ đọc": "Reading progress",
}
PLURALS = {
    "%(n)s phút đọc": ("%(n)s min read", "%(n)s min read"),
    "%(counter)s kết quả cho “%(query)s”": ("%(counter)s result for “%(query)s”", "%(counter)s results for “%(query)s”"),
}

path = Path(__file__).resolve().parent.parent / "locale" / "en" / "LC_MESSAGES" / "django.po"
po = polib.pofile(str(path))
for entry in po:
    if entry.msgid_plural and entry.msgid in PLURALS and not any(entry.msgstr_plural.values()):
        one, other = PLURALS[entry.msgid]
        entry.msgstr_plural = {0: one, 1: other}
    elif not entry.msgid_plural and not entry.msgstr and entry.msgid in EN:
        entry.msgstr = EN[entry.msgid]
    if "fuzzy" in entry.flags:
        entry.flags.remove("fuzzy")
po.metadata["Language"] = "en"
po.metadata["Plural-Forms"] = "nplurals=2; plural=(n != 1);"
po.save()
missing = [e.msgid for e in po if not e.translated()]
print(f"{path}: {len(po) - len(missing)}/{len(po)} translated", "missing:" if missing else "", missing or "")
