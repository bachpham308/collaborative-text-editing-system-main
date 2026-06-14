import socket
import threading
import json
import time
import db_manager

HOST = '127.0.0.1'
PORT = 65432

clients = {}           # {socket: username}
current_text = ""
lock = threading.Lock()

last_edit_time = {}    # {username: float} — throttle history writes
HISTORY_THROTTLE = 3   # seconds between history records per user


# ── Helpers ────────────────────────────────────────────────────────────────

def send_json(sock, data_dict):
    try:
        sock.sendall((json.dumps(data_dict, ensure_ascii=False) + "\n").encode('utf-8'))
    except (ConnectionResetError, BrokenPipeError, OSError):
        pass


def broadcast(msg_dict, exclude=None):
    with lock:
        targets = list(clients.keys())
    for s in targets:
        if s is not exclude:
            send_json(s, msg_dict)


def broadcast_online_users():
    with lock:
        users = list(clients.values())
        targets = list(clients.keys())
    msg = {"type": "online_users", "users": users}
    for s in targets:
        send_json(s, msg)


def remove_client(sock):
    with lock:
        if sock in clients:
            name = clients.pop(sock)
            try:
                sock.close()
            except Exception:
                pass
            print(f"[-] {name} đã thoát.")
            return name
    return None


def should_record_history(username: str) -> bool:
    now = time.time()
    with lock:
        last = last_edit_time.get(username, 0)
        if now - last > HISTORY_THROTTLE:
            last_edit_time[username] = now
            return True
    return False


# ── Client Handler ──────────────────────────────────────────────────────────

def handle_client(client_socket):
    global current_text
    username = None
    buffer = ""

    try:
        # ── AUTH PHASE ────────────────────────────────────────────────────
        while username is None:
            chunk = client_socket.recv(4096)
            if not chunk:
                return
            buffer += chunk.decode('utf-8')

            while "\n" in buffer:
                raw, buffer = buffer.split("\n", 1)
                if not raw.strip():
                    continue
                try:
                    req = json.loads(raw)
                except json.JSONDecodeError:
                    continue

                rtype = req.get('type')
                uname = req.get('username', '').strip()
                pwd   = req.get('password', '')

                if rtype == 'register':
                    ok, msg = db_manager.register_user(uname, pwd)
                    send_json(client_socket, {"type": "auth_result", "success": ok, "message": msg})
                    if ok:
                        username = uname

                elif rtype == 'login':
                    ok, msg = db_manager.login_user(uname, pwd)
                    send_json(client_socket, {"type": "auth_result", "success": ok, "message": msg})
                    if ok:
                        username = uname

                if username:
                    break

        # ── POST-AUTH SETUP ───────────────────────────────────────────────
        with lock:
            clients[client_socket] = username
        print(f"[+] {username} đã kết nối.")

        broadcast({"type": "notification", "content": f"🔵 {username} đã tham gia!"},
                  exclude=client_socket)
        with lock:
            doc = current_text
        send_json(client_socket, {"type": "full_text", "content": doc})
        broadcast_online_users()

        # ── EDIT PHASE ────────────────────────────────────────────────────
        while True:
            chunk = client_socket.recv(4096)
            if not chunk:
                break
            buffer += chunk.decode('utf-8')

            while "\n" in buffer:
                raw, buffer = buffer.split("\n", 1)
                if not raw.strip():
                    continue
                try:
                    req = json.loads(raw)
                except json.JSONDecodeError:
                    continue

                rtype = req.get('type')

                if rtype == 'update_text':
                    content = req['content']
                    with lock:
                        current_text = content
                    db_manager.save_document(content)
                    if should_record_history(username):
                        db_manager.add_edit_history(username, len(content))
                    broadcast({"type": "update_text", "content": content,
                               "username": username}, exclude=client_socket)

                elif rtype == 'save_version':
                    with lock:
                        content = current_text
                    ver_num = db_manager.create_version(username, content)
                    broadcast({"type": "notification",
                               "content": f"📌 {username} lưu Version v{ver_num}"})
                    send_json(client_socket,
                              {"type": "versions_data",
                               "versions": db_manager.get_versions()})

                elif rtype == 'get_history':
                    send_json(client_socket,
                              {"type": "history_data",
                               "history": db_manager.get_edit_history()})

                elif rtype == 'get_versions':
                    send_json(client_socket,
                              {"type": "versions_data",
                               "versions": db_manager.get_versions()})

                elif rtype == 'get_version_content':
                    data = db_manager.get_version_content(req['version_id'])
                    if data:
                        send_json(client_socket, {"type": "version_content", **data})

    except Exception as e:
        print(f"[!] Lỗi {username or 'Unknown'}: {e}")
    finally:
        name = remove_client(client_socket)
        if name:
            broadcast({"type": "notification", "content": f"🔴 {name} đã rời đi."})
            broadcast_online_users()


# ── Entry Point ─────────────────────────────────────────────────────────────

def start_server():
    global current_text
    db_manager.init_db()
    current_text = db_manager.load_document()
    print(f"[*] Đã tải document từ DB ({len(current_text)} ký tự)")

    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind((HOST, PORT))
    srv.listen()
    print(f"[*] Server V4.0 chạy tại {HOST}:{PORT}")

    while True:
        sock, addr = srv.accept()
        threading.Thread(target=handle_client, args=(sock,), daemon=True).start()


if __name__ == "__main__":
    start_server()
