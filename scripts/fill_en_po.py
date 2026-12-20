"""Fill English msgstr for the UI strings (source language is Vietnamese).

Run after makemessages:  python scripts/fill_en_po.py
Only empty msgstr entries are filled, so manual edits are kept. Fuzzy guesses from
makemessages are replaced from the dictionary (or cleared).
"""
from pathlib import Path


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
    # Admin shortcuts
    "Viết nhanh": "Quick actions", "Thêm truyện mới": "Add a novel", "Viết bài mới": "Write a post",
    "Tất cả truyện": "All novels", "Tất cả bài viết": "All posts",
    "Thêm kỳ review cho truyện": "Add an episode to a novel", "+ Kỳ %(n)s": "+ Episode %(n)s",
    "Kỳ": "Episode", "+ Kỳ mới": "+ New episode", "Kỳ mới nhất": "Latest episode",
    "Thêm kỳ review mới cho %(title)s": "Add a new review episode to %(title)s",
    "Không đọc được tệp “%(name)s”. Hãy kiểm tra định dạng tệp.": "Could not read “%(name)s”. Check the file format.",
    "Tin tức": "News", "Viết bài vào chuyên mục": "Write in a section", "+ Bài mới": "+ New post",
    "Viết bài mới trong %(title)s": "Write a new post in %(title)s",
    "Tô sáng": "Highlight", "Khung ghi chú": "Callout box",
    "Danh sách kiểm": "Checklist", "Đã xong": "Done", "Chưa xong": "Not done", "Mục": "Items", "Bảng": "Table",
    "Việc cần làm": "Task",
    "Mẫu bài viết": "Writing templates", "Tên mẫu": "Template name", "Mô tả": "Description",
    "Dùng cho": "Use for", "Nội dung mẫu": "Template body", "Mọi loại bài": "All article types",
    "Kỳ review truyện": "Novel review episode", "Bài viết tin tức": "News post", "Bắt đầu trống": "Start blank",
    "Lưu làm mẫu": "Save as template", "Đang lưu…": "Saving…",
    "Mô tả bài viết": "Page description", "Mô tả bài:": "Page description:",
    "Điền sẵn ảnh đại diện của bài mới và hiện trong danh sách chọn mẫu.": "Prefills the new page's featured image and is shown in the template picker.",
    "Điền sẵn ô “Search description” của bài mới: đoạn mô tả hiện ở thẻ bài và trong kết quả tìm kiếm.": "Prefills the new page's “Search description”: the summary shown on article cards and in search results.",
    "Đã có mẫu tên này. Hãy đặt tên khác.": "A template with this name already exists. Choose another name.",
    "Đã lưu “%(page)s” thành mẫu “%(name)s”.": "Saved “%(page)s” as the template “%(name)s”.",
    "Chọn một mẫu để bắt đầu với bố cục có sẵn. Biểu mẫu sẽ tải lại, nên hãy chọn trước khi viết.":
        "Pick a template to start from a ready-made layout. The form reloads, so choose before you write.",
    "Kệ truyện": "Bookshelf", "Đọc kỳ này": "Read this episode", "Điểm %(score)s trên 10": "Score %(score)s out of 10",
}
PLURALS = {
    "%(n)s bài": ("%(n)s post", "%(n)s posts"),
    "%(n)s phút đọc": ("%(n)s min read", "%(n)s min read"),
    "%(counter)s kết quả cho “%(query)s”": ("%(counter)s result for “%(query)s”", "%(counter)s results for “%(query)s”"),
}


def main():
    import polib

    path = Path(__file__).resolve().parent.parent / "locale" / "en" / "LC_MESSAGES" / "django.po"
    po = polib.pofile(str(path))
    for entry in po:
        # A fuzzy entry holds makemessages' guess from a *similar* msgid, which is usually
        # wrong ("Tất cả truyện" -> "Novel author"): replace it, or clear it so it shows as missing.
        fuzzy = "fuzzy" in entry.flags
        if fuzzy:
            entry.flags.remove("fuzzy")
            entry.previous_msgid = entry.previous_msgid_plural = None
        if entry.msgid_plural:
            if entry.msgid in PLURALS and (fuzzy or not any(entry.msgstr_plural.values())):
                one, other = PLURALS[entry.msgid]
                entry.msgstr_plural = {0: one, 1: other}
            elif fuzzy:
                entry.msgstr_plural = {0: "", 1: ""}
        elif entry.msgid in EN and (fuzzy or not entry.msgstr):
            entry.msgstr = EN[entry.msgid]
        elif fuzzy:
            entry.msgstr = ""
    po.metadata["Language"] = "en"
    po.metadata["Plural-Forms"] = "nplurals=2; plural=(n != 1);"
    po.save()
    missing = [e.msgid for e in po if not e.translated()]
    print(f"{path}: {len(po) - len(missing)}/{len(po)} translated", "missing:" if missing else "", missing or "")


if __name__ == "__main__":
    main()
