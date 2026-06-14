# Collaborative Text Editing System

Một ứng dụng cho phép nhiều người cùng chỉnh sửa một văn bản trong thời gian thực — xây dựng bằng Python thuần, không phụ thuộc thư viện bên ngoài.

> Bài tập lớn môn **Các Hệ thống Phân tán**
```

---

## Ý tưởng

Hệ thống mô phỏng cách hoạt động cơ bản của Google Docs: nhiều người mở cùng một tài liệu, ai gõ gì thì người khác thấy ngay. Toàn bộ giao tiếp đi qua TCP Socket, dữ liệu được lưu trữ bằng SQLite, giao diện dựng bằng Tkinter.

---

## Cách chạy

**Yêu cầu duy nhất:** Python 3.x (đã có sẵn `tkinter` và `sqlite3`).

```bash
# Clone project
git clone https://github.com/bachpham308/collaborative-text-editing-system-main.git
cd collaborative-text-editing-system-main
```

**Bật server trước:**

```bash
python server.py
```

```
[*] Đã tải document từ DB (0 ký tự)
[*] Server V4.0 chạy tại 127.0.0.1:65432
```

**Mở client — mỗi người dùng 1 terminal riêng:**

```bash
# Terminal 2
python client.py

# Terminal 3 (giả lập người thứ 2)
python client.py
```

Lần đầu nhấn **Đăng ký** để tạo tài khoản, các lần sau nhấn **Đăng nhập**.

> Trên Linux nếu thiếu Tkinter: `sudo apt-get install python3-tk`

---

## Cách hoạt động

```
┌──────────┐     TCP/JSON      ┌──────────┐     TCP/JSON      ┌──────────┐
│ Client A │ ───────────────▶  │  Server  │  ◀─────────────── │ Client B │
│ (Tkinter)│ ◀───────────────  │ (Socket) │  ───────────────▶ │ (Tkinter)│
└──────────┘                   └────┬─────┘                   └──────────┘
                                    │
                               ┌────▼─────┐
                               │  SQLite  │
                               │   (.db)  │
                               └──────────┘
```

**Luồng chính:**

1. Client kết nối tới server qua TCP, xác thực bằng username/password (mật khẩu hash SHA-256).
2. Server gửi toàn bộ nội dung document hiện tại cho client mới.
3. Khi một client gõ phím → gửi toàn bộ text lên server → server broadcast cho tất cả client còn lại.
4. Chiến lược đồng bộ: **Last-Writer-Wins** — bản cập nhật mới nhất luôn ghi đè bản cũ.

**Xử lý đồng thời:**

- Server tạo 1 thread riêng cho mỗi client (thread-per-connection).
- Các tài nguyên dùng chung được bảo vệ bằng `threading.Lock()`.
- Client chạy 1 thread nền để nhận dữ liệu, tách biệt khỏi thread GUI.

---

## Tính năng

| Chức năng | Mô tả |
|---|---|
| Đồng bộ real-time | Gõ phím ở client này, client kia thấy ngay |
| Đăng ký / Đăng nhập | Tài khoản lưu trong SQLite, mật khẩu được hash |
| Lưu phiên bản | Snapshot nội dung tại thời điểm bất kỳ, xem lại sau |
| Lịch sử chỉnh sửa | Ghi nhận ai sửa, lúc nào, bao nhiêu ký tự |
| Danh sách online | Hiển thị realtime ai đang kết nối |

---

## Cấu trúc file

```
├── server.py        Server TCP — nhận kết nối, broadcast, điều phối
├── client.py        Client GUI — đăng nhập, soạn thảo, nhận cập nhật
├── db_manager.py    Tầng database — CRUD cho users, document, versions
└── collaborative.db SQLite database (tự sinh khi chạy lần đầu)
```

---

## Kỹ thuật sử dụng

| Kỹ thuật | Áp dụng ở đâu |
|---|---|
| TCP Socket | Giao tiếp client ↔ server |
| JSON + newline delimiter | Giao thức truyền tin (framing) |
| Thread-per-client | Xử lý nhiều kết nối song song |
| Mutex Lock | Bảo vệ shared state |
| SHA-256 | Hash mật khẩu |
| Time-based throttle | Giới hạn tần suất ghi lịch sử (3s/user) |
| Last-Writer-Wins | Giải quyết xung đột khi nhiều người gõ cùng lúc |

---

## Chạy trên mạng LAN

Mặc định server chỉ lắng nghe `127.0.0.1` (localhost). Để nhiều máy cùng kết nối:

1. Trong `server.py` — đổi `HOST = '127.0.0.1'` thành `HOST = '0.0.0.0'`
2. Trong `client.py` — đổi `HOST = '127.0.0.1'` thành IP máy chạy server (ví dụ `192.168.1.100`)
3. Mở port `65432` trên firewall máy server

---

## Lỗi thường gặp

| Lỗi | Nguyên nhân | Cách sửa |
|---|---|---|
| `ConnectionRefusedError` | Server chưa bật | Chạy `python server.py` trước |
| `No module named 'tkinter'` | Thiếu Tkinter (Linux) | `sudo apt-get install python3-tk` |
| `Address already in use` | Port đang bị chiếm | Tắt server cũ hoặc đổi PORT |
| Muốn reset dữ liệu | — | Xóa file `collaborative.db` |

---

## License

Project phục vụ mục đích học tập và nghiên cứu.
