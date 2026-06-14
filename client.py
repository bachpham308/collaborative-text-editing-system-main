import socket
import threading
import json
import tkinter as tk
from tkinter import scrolledtext, messagebox, ttk

HOST = '127.0.0.1'
PORT = 65432


# ── Login Dialog ─────────────────────────────────────────────────────────────

class LoginDialog:
    """Modal login/register dialog. After success, sets .success, .username, .socket, .buffer."""

    def __init__(self, parent):
        self.win = tk.Toplevel(parent)
        self.win.title("Đăng nhập — Collaborative Editor")
        self.win.geometry("360x230")
        self.win.resizable(False, False)
        self.win.grab_set()
        self.win.protocol("WM_DELETE_WINDOW", self.win.destroy)

        self.success  = False
        self.username = None
        self.socket   = None
        self.buffer   = ""

        self._build_ui()

    def _build_ui(self):
        frame = tk.Frame(self.win, padx=24, pady=18)
        frame.pack(fill=tk.BOTH, expand=True)

        tk.Label(frame, text="Collaborative Text Editor",
                 font=("Arial", 13, "bold")).grid(row=0, column=0, columnspan=2, pady=(0, 16))

        tk.Label(frame, text="Tên đăng nhập:").grid(row=1, column=0, sticky=tk.W, pady=4)
        self._uname = tk.Entry(frame, width=22)
        self._uname.grid(row=1, column=1, pady=4, sticky=tk.W)

        tk.Label(frame, text="Mật khẩu:").grid(row=2, column=0, sticky=tk.W, pady=4)
        self._pwd = tk.Entry(frame, width=22, show="*")
        self._pwd.grid(row=2, column=1, pady=4, sticky=tk.W)

        btn_row = tk.Frame(frame)
        btn_row.grid(row=3, column=0, columnspan=2, pady=12)
        tk.Button(btn_row, text="Đăng nhập", width=12,
                  bg="#4CAF50", fg="white",
                  command=lambda: self._auth("login")).pack(side=tk.LEFT, padx=6)
        tk.Button(btn_row, text="Đăng ký", width=12,
                  bg="#2196F3", fg="white",
                  command=lambda: self._auth("register")).pack(side=tk.LEFT, padx=6)

        self._status = tk.Label(frame, text="", fg="red", font=("Arial", 9))
        self._status.grid(row=4, column=0, columnspan=2)

        self._uname.focus_set()
        self.win.bind('<Return>', lambda _: self._auth("login"))

    def _auth(self, auth_type: str):
        uname = self._uname.get().strip()
        pwd   = self._pwd.get()

        if not uname or not pwd:
            self._status.config(text="Vui lòng nhập đầy đủ thông tin!")
            return
        if len(uname) < 3:
            self._status.config(text="Tên đăng nhập phải từ 3 ký tự trở lên!")
            return

        self._status.config(text="Đang kết nối...", fg="gray")
        self.win.update()

        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.connect((HOST, PORT))
            sock.sendall((json.dumps({"type": auth_type,
                                      "username": uname,
                                      "password": pwd}) + "\n").encode('utf-8'))

            sock.settimeout(5.0)
            buf, result = "", None
            while result is None:
                data = sock.recv(4096)
                if not data:
                    break
                buf += data.decode('utf-8')
                while "\n" in buf:
                    raw, buf = buf.split("\n", 1)
                    if raw.strip():
                        result = json.loads(raw)
                        break

            sock.settimeout(None)

            if result and result.get('type') == 'auth_result':
                if result['success']:
                    self.success  = True
                    self.username = uname
                    self.socket   = sock
                    self.buffer   = buf  # may contain full_text / online_users already
                    self.win.destroy()
                else:
                    self._status.config(text=result['message'], fg="red")
                    sock.close()
            else:
                self._status.config(text="Lỗi: không nhận được phản hồi từ server!", fg="red")
                sock.close()

        except ConnectionRefusedError:
            self._status.config(text=f"Không thể kết nối tới {HOST}:{PORT}!", fg="red")
        except Exception as e:
            self._status.config(text=f"Lỗi: {e}", fg="red")


# ── Sub-windows ───────────────────────────────────────────────────────────────

class HistoryWindow:
    """Read-only table of recent edits."""

    def __init__(self, parent, history: list):
        win = tk.Toplevel(parent)
        win.title("Lịch sử chỉnh sửa")
        win.geometry("520x400")

        tk.Label(win, text="Lịch sử chỉnh sửa gần đây",
                 font=("Arial", 12, "bold"), pady=8).pack()

        cols = ("Thời gian", "Người dùng", "Số ký tự")
        tree = ttk.Treeview(win, columns=cols, show='headings', height=16)
        tree.heading("Thời gian",  text="Thời gian")
        tree.heading("Người dùng", text="Người dùng")
        tree.heading("Số ký tự",   text="Số ký tự")
        tree.column("Thời gian",  width=170)
        tree.column("Người dùng", width=140)
        tree.column("Số ký tự",   width=90,  anchor=tk.CENTER)

        for entry in history:
            tree.insert("", tk.END, values=(
                entry['edited_at'],
                entry['username'],
                entry['char_count'],
            ))

        sb = ttk.Scrollbar(win, orient=tk.VERTICAL, command=tree.yview)
        tree.configure(yscrollcommand=sb.set)
        tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(10, 0), pady=10)
        sb.pack(side=tk.LEFT, fill=tk.Y, pady=10)


class VersionsWindow:
    """List of saved versions with a 'View' button."""

    def __init__(self, parent, editor):
        self.editor = editor

        self.win = tk.Toplevel(parent)
        self.win.title("Quản lý phiên bản")
        self.win.geometry("560x420")
        self.win.protocol("WM_DELETE_WINDOW", self._on_close)

        tk.Label(self.win, text="Danh sách phiên bản",
                 font=("Arial", 12, "bold"), pady=8).pack()

        cols = ("Phiên bản", "Người lưu", "Thời gian")
        self.tree = ttk.Treeview(self.win, columns=cols, show='headings', height=15)
        self.tree.heading("Phiên bản", text="Phiên bản")
        self.tree.heading("Người lưu", text="Người lưu")
        self.tree.heading("Thời gian", text="Thời gian")
        self.tree.column("Phiên bản", width=90,  anchor=tk.CENTER)
        self.tree.column("Người lưu", width=140)
        self.tree.column("Thời gian", width=175)

        sb = ttk.Scrollbar(self.win, orient=tk.VERTICAL, command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(10, 0), pady=10)
        sb.pack(side=tk.LEFT, fill=tk.Y, pady=10)

        tk.Button(self.win, text="👁  Xem nội dung phiên bản",
                  command=self._view_selected,
                  bg="#2196F3", fg="white", padx=12, pady=5).pack(pady=10)

        self._id_map = {}  # treeview row id → version db id

    def update_list(self, versions: list):
        self.tree.delete(*self.tree.get_children())
        self._id_map = {}
        for v in versions:
            row = self.tree.insert("", tk.END, values=(
                f"v{v['version_number']}",
                v['username'],
                v['saved_at'],
            ))
            self._id_map[row] = v['id']

    def _view_selected(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showinfo("Thông báo", "Hãy chọn một phiên bản để xem!",
                                parent=self.win)
            return
        self.editor._send({"type": "get_version_content",
                            "version_id": self._id_map[sel[0]]})

    def _on_close(self):
        self.editor._versions_win = None
        self.win.destroy()


class VersionViewWindow:
    """Read-only viewer for a specific version's content."""

    def __init__(self, parent, data: dict):
        win = tk.Toplevel(parent)
        win.title(f"Nội dung — Version v{data['version_number']}")
        win.geometry("620x460")

        info = (f"  Version v{data['version_number']}  |  "
                f"Lưu bởi: {data['username']}  |  {data['saved_at']}")
        tk.Label(win, text=info, font=("Arial", 10),
                 bg="#e8f5e9", anchor=tk.W, pady=6).pack(fill=tk.X)

        txt = scrolledtext.ScrolledText(win, wrap=tk.WORD,
                                         font=("Arial", 11), state=tk.DISABLED)
        txt.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        txt.config(state=tk.NORMAL)
        txt.insert("1.0", data['content'])
        txt.config(state=tk.DISABLED)


# ── Main Editor ───────────────────────────────────────────────────────────────

class CollaborativeEditor:
    """Main editor UI. Requires an already-authenticated socket."""

    def __init__(self, root: tk.Tk, username: str,
                 sock: socket.socket, initial_buffer: str = ""):
        self.root            = root
        self.username        = username
        self.client_socket   = sock
        self._initial_buffer = initial_buffer
        self._running        = True
        self._versions_win   = None

        self._build_ui()
        threading.Thread(target=self._receive_loop, daemon=True).start()

    # ── UI construction ───────────────────────────────────────────────────

    def _build_ui(self):
        # Toolbar
        toolbar = tk.Frame(self.root, bg="#f0f0f0", bd=1, relief=tk.RAISED)
        toolbar.pack(side=tk.TOP, fill=tk.X)

        tk.Button(toolbar, text="💾  Lưu phiên bản",
                  command=self._save_version,
                  bg="#4CAF50", fg="white", padx=10, pady=3
                  ).pack(side=tk.LEFT, padx=6, pady=4)
        tk.Button(toolbar, text="📋  Lịch sử chỉnh sửa",
                  command=self._open_history,
                  bg="#FF9800", fg="white", padx=10, pady=3
                  ).pack(side=tk.LEFT, padx=6, pady=4)
        tk.Button(toolbar, text="📌  Quản lý phiên bản",
                  command=self._open_versions,
                  bg="#9C27B0", fg="white", padx=10, pady=3
                  ).pack(side=tk.LEFT, padx=6, pady=4)

        # Main area
        main = tk.Frame(self.root)
        main.pack(fill=tk.BOTH, expand=True)

        # Left panel — online users
        left = tk.Frame(main, width=160, bg="#2c3e50")
        left.pack(side=tk.LEFT, fill=tk.Y)
        left.pack_propagate(False)

        tk.Label(left, text="🟢 Đang Online", bg="#2c3e50", fg="white",
                 font=("Arial", 10, "bold"), pady=10).pack()

        self._users_lb = tk.Listbox(
            left, bg="#34495e", fg="white",
            selectbackground="#2c3e50",
            font=("Arial", 10), bd=0, highlightthickness=0,
        )
        self._users_lb.pack(fill=tk.BOTH, expand=True, padx=6, pady=(0, 6))

        # Center — text editor
        self._text = scrolledtext.ScrolledText(main, wrap=tk.WORD,
                                                font=("Arial", 12))
        self._text.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        self._text.bind('<KeyRelease>', self._send_update)

        # Status bar
        self._status = tk.Label(
            self.root,
            text=f"Đã kết nối tới {HOST}:{PORT}  —  {self.username}",
            bd=1, relief=tk.SUNKEN, anchor=tk.W,
            bg="#e8e8e8", font=("Arial", 9), padx=6,
        )
        self._status.pack(side=tk.BOTTOM, fill=tk.X)

        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    # ── Network send/receive ──────────────────────────────────────────────

    def _send(self, data_dict: dict):
        try:
            self.client_socket.sendall(
                (json.dumps(data_dict, ensure_ascii=False) + "\n").encode('utf-8')
            )
        except Exception:
            self._status.config(text="Mất kết nối!", fg="red")

    def _send_update(self, event):
        if event.keysym in ('Up', 'Down', 'Left', 'Right',
                             'Shift_L', 'Shift_R', 'Control_L', 'Control_R',
                             'Alt_L', 'Alt_R', 'Caps_Lock'):
            return
        content = self._text.get("1.0", tk.END)
        self._send({"type": "update_text", "content": content})

    def _receive_loop(self):
        buffer = self._initial_buffer

        # Process any data that arrived during the auth phase
        while "\n" in buffer:
            raw, buffer = buffer.split("\n", 1)
            if raw.strip():
                try:
                    self.root.after(0, self._process_packet, json.loads(raw))
                except json.JSONDecodeError:
                    pass

        # Main receive loop
        while self._running:
            try:
                data = self.client_socket.recv(4096)
                if not data:
                    break
                buffer += data.decode('utf-8')
                while "\n" in buffer:
                    raw, buffer = buffer.split("\n", 1)
                    if raw.strip():
                        try:
                            self.root.after(0, self._process_packet, json.loads(raw))
                        except json.JSONDecodeError:
                            pass
            except Exception:
                break

        try:
            if self._running:
                self.root.after(0, lambda: self._status.config(
                    text="Mất kết nối với server!", fg="red"))
        except Exception:
            pass

    # ── Packet dispatcher ─────────────────────────────────────────────────

    def _process_packet(self, msg: dict):
        t = msg.get('type')

        if t in ('full_text', 'update_text'):
            try:
                pos = self._text.index(tk.INSERT)
                self._text.delete("1.0", tk.END)
                self._text.insert("1.0", msg['content'].rstrip('\n'))
                self._text.mark_set(tk.INSERT, pos)
            except Exception:
                pass

        elif t == 'online_users':
            self._users_lb.delete(0, tk.END)
            for u in msg.get('users', []):
                marker = "★" if u == self.username else "•"
                self._users_lb.insert(tk.END, f"  {marker} {u}")

        elif t == 'notification':
            self._status.config(text=msg['content'], fg="#222222")

        elif t == 'history_data':
            HistoryWindow(self.root, msg['history'])

        elif t == 'versions_data':
            if self._versions_win:
                try:
                    self._versions_win.update_list(msg['versions'])
                except Exception:
                    pass

        elif t == 'version_content':
            VersionViewWindow(self.root, msg)

    # ── Toolbar actions ───────────────────────────────────────────────────

    def _save_version(self):
        self._send({"type": "save_version"})

    def _open_history(self):
        self._send({"type": "get_history"})

    def _open_versions(self):
        if self._versions_win is None:
            self._versions_win = VersionsWindow(self.root, self)
        self._send({"type": "get_versions"})

    # ── Cleanup ───────────────────────────────────────────────────────────

    def _on_close(self):
        self._running = False
        try:
            self.client_socket.close()
        except Exception:
            pass
        self.root.destroy()


# ── Entry Point ───────────────────────────────────────────────────────────────

def main():
    root = tk.Tk()
    root.withdraw()

    dialog = LoginDialog(root)
    root.wait_window(dialog.win)

    if not dialog.success:
        root.destroy()
        return

    root.deiconify()
    root.geometry("920x620")
    root.title(f"Collaborative Editor V4.0 — {dialog.username}")
    CollaborativeEditor(root, dialog.username, dialog.socket, dialog.buffer)
    root.mainloop()


if __name__ == "__main__":
    main()
