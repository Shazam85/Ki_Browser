"""Tạo hồ sơ trình duyệt GIẢ trên máy build để kiểm tra chức năng nhập dữ liệu của Ki.
Chỉ dùng trong GitHub Actions (bước "Thử cài và mở Ki"). Không chạy trên máy của bạn."""
import json, os, sqlite3, time

local = os.environ["LOCALAPPDATA"]
roaming = os.environ["APPDATA"]

# --- Cốc Cốc (nhân Chromium): Bookmarks (JSON) + History (SQLite)
cc = os.path.join(local, "CocCoc", "Browser", "User Data", "Default")
os.makedirs(cc, exist_ok=True)
bookmarks = {"roots": {
    "bookmark_bar": {"type": "folder", "name": "Bar", "children": [
        {"type": "url", "name": "Ki test 1", "url": "https://example.org/ki1"},
        {"type": "folder", "name": "Thu muc", "children": [
            {"type": "url", "name": "Ki test 2", "url": "https://example.org/ki2"}]}]},
    "other": {"type": "folder", "name": "Other", "children": [
        {"type": "url", "name": "Ki test 3", "url": "https://example.org/ki3"}]},
    "synced": {"type": "folder", "name": "Mobile", "children": []}}, "version": 1}
with open(os.path.join(cc, "Bookmarks"), "w", encoding="utf-8") as f:
    json.dump(bookmarks, f, ensure_ascii=False)

chrome_now = int((time.time() + 11644473600) * 1_000_000)
db = sqlite3.connect(os.path.join(cc, "History"))
db.execute("CREATE TABLE IF NOT EXISTS urls(id INTEGER PRIMARY KEY, url LONGVARCHAR, title LONGVARCHAR,"
           " visit_count INTEGER DEFAULT 0, typed_count INTEGER DEFAULT 0,"
           " last_visit_time INTEGER NOT NULL, hidden INTEGER DEFAULT 0)")
db.executemany("INSERT INTO urls(url, title, visit_count, last_visit_time, hidden) VALUES (?,?,?,?,?)", [
    ("https://example.org/h1", "Lịch sử 1", 3, chrome_now, 0),
    ("https://example.org/h2", "Lịch sử 2", 1, chrome_now - 60_000_000, 0),
    ("https://example.org/hidden", "Ẩn", 1, chrome_now, 1),
])
db.commit(); db.close()

# --- Firefox: places.sqlite (dấu trang + lịch sử)
ff = os.path.join(roaming, "Mozilla", "Firefox", "Profiles", "kitest.default-release")
os.makedirs(ff, exist_ok=True)
now_us = int(time.time() * 1_000_000)
db = sqlite3.connect(os.path.join(ff, "places.sqlite"))
db.executescript("""
CREATE TABLE IF NOT EXISTS moz_places(id INTEGER PRIMARY KEY, url LONGVARCHAR, title LONGVARCHAR,
  visit_count INTEGER DEFAULT 0, hidden INTEGER DEFAULT 0, last_visit_date INTEGER);
CREATE TABLE IF NOT EXISTS moz_bookmarks(id INTEGER PRIMARY KEY, type INTEGER, fk INTEGER DEFAULT NULL,
  parent INTEGER, position INTEGER, title LONGVARCHAR, dateAdded INTEGER, guid TEXT);
""")
db.executemany("INSERT INTO moz_places(id, url, title, visit_count, hidden, last_visit_date) VALUES (?,?,?,?,?,?)", [
    (1, "https://example.org/ff1", "Firefox 1", 2, 0, now_us),
    (2, "https://example.org/ff2", "Firefox 2", 1, 0, now_us - 1000),
])
db.executemany("INSERT INTO moz_bookmarks(id, type, fk, parent, position, title, dateAdded, guid) VALUES (?,?,?,?,?,?,?,?)", [
    (1, 2, None, 0, 0, "", now_us, "root________"),
    (2, 2, None, 1, 0, "toolbar", now_us, "toolbar_____"),
    (3, 2, None, 2, 0, "FF thu muc", now_us, "kifolder0001"),
    (4, 1, 1, 2, 1, "Firefox 1", now_us, "kibookmark01"),
    (5, 1, 2, 3, 0, "Firefox 2", now_us, "kibookmark02"),
])
db.commit(); db.close()
print("Đã tạo hồ sơ thử:", cc, ff)
