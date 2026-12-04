from functools import partial
import html
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import io
import os
import re
import shutil
import socket
import threading
import tkinter as tk
from tkinter import filedialog, messagebox
from urllib.parse import quote, unquote, urlsplit
from PIL import Image, ImageTk
import qrcode


def get_local_ip():
  """get current IPv4 Wi-Fi """
  s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
  try:
    s.connect(("8.8.8.8", 80))
    ip = s.getsockname()[0]
  except Exception:
    ip = "127.0.0.1"
  finally:
    s.close()
  return ip


def build_folder_labels(folders):
  """Return human-readable unique display labels without exposing full paths."""
  base_names = [os.path.basename(os.path.normpath(p)) or p for p in folders]
  totals = {}
  for name in base_names:
    key = name.lower()
    totals[key] = totals.get(key, 0) + 1

  seen = {}
  labels = []
  for name in base_names:
    key = name.lower()
    if totals[key] > 1:
      seen[key] = seen.get(key, 0) + 1
      labels.append(f"{name} ({seen[key]})")
    else:
      labels.append(name)
  return labels


class CustomShareHandler(SimpleHTTPRequestHandler):

  def __init__(self, *args, shared_dirs=None, directory=None, **kwargs):
    if shared_dirs is not None:
      self.shared_dirs = [os.path.normpath(d) for d in shared_dirs]
    elif directory is not None:
      self.shared_dirs = [os.path.normpath(directory)]
    else:
      self.shared_dirs = []
    default_dir = self.shared_dirs[0] if self.shared_dirs else None
    super().__init__(*args, directory=default_dir, **kwargs)

  def _list_folder_files(self, folder_path):
    """Return sorted (filename, size_mb) tuples for regular files in a folder."""
    files = []
    try:
      entries = sorted(os.listdir(folder_path))
    except OSError:
      return files

    for fname in entries:
      full_path = os.path.join(folder_path, fname)
      if os.path.isfile(full_path):
        size_mb = os.path.getsize(full_path) / (1024 * 1024)
        files.append((fname, size_mb))
    return files

  def _render_file_items(self, idx, folder_path):
    files = self._list_folder_files(folder_path)
    if not files:
      return "<li>No File Here!</li>"
    items = []
    for fname, size_mb in files:
      href = f"/download/{idx}/{quote(fname)}"
      items.append(
          f'<li><a href="{href}" download>{html.escape(fname)}</a> '
          f'<span class="size">({size_mb:.2f} MB)</span></li>'
      )
    return "".join(items)

  def _render_page(self, title, body_html):
    return f"""<!DOCTYPE html>
<html lang="th"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)}</title>
<style>
  body {{ font-family: system-ui, sans-serif; background: #121212; color: #f0f0f0; max-width: 600px; margin: 20px auto; padding: 0 16px; }}
  .card {{ background: #1e1e24; padding: 18px; border-radius: 12px; margin-bottom: 20px; border: 1px solid #333; }}
  h3 {{ margin-top: 0; margin-bottom: 12px; color: #a78bfa; word-break: break-word; }}
  .back-link {{ display: inline-block; margin-bottom: 14px; color: #a78bfa; text-decoration: none; font-weight: bold; }}
  .back-link:hover {{ text-decoration: underline; }}
  label {{ display: block; font-size: 0.9em; color: #ccc; margin-top: 8px; margin-bottom: 4px; }}
  select {{ width: 100%; padding: 8px 10px; border-radius: 8px; border: 1px solid #444; background: #27272a; color: #f0f0f0; font-size: 14px; margin-bottom: 8px; }}
  input[type=file] {{ width: 100%; margin: 10px 0; color: #ccc; }}
  button {{ background: linear-gradient(135deg, #7c3aed, #3b82f6); color: white; border: none; padding: 10px 20px; border-radius: 8px; font-size: 16px; cursor: pointer; width: 100%; font-weight: bold; }}
  ul {{ list-style: none; padding: 0; margin: 0; }}
  li {{ padding: 10px 0; border-bottom: 1px solid #2e2e36; display: flex; justify-content: space-between; align-items: center; gap: 8px; }}
  li:last-child {{ border-bottom: none; }}
  a {{ color: #60a5fa; text-decoration: none; word-break: break-all; }}
  .folder-item {{ padding: 0; }}
  .folder-link {{ display: flex; justify-content: space-between; align-items: center; width: 100%; padding: 12px 10px; border-radius: 8px; color: #f0f0f0; text-decoration: none; transition: background 0.15s; }}
  .folder-link:hover {{ background: #2a2a34; }}
  .folder-name {{ color: #60a5fa; font-weight: 600; word-break: break-word; }}
  .size {{ color: #888; font-size: 0.85em; margin-left: 8px; white-space: nowrap; }}
</style></head>
<body>
{body_html}
</body></html>"""

  def _render_index(self):
    labels = build_folder_labels(self.shared_dirs)
    multi = len(self.shared_dirs) > 1

    if multi:
      option_items = [
          f'<option value="{idx}">{html.escape(label)}</option>'
          for idx, label in enumerate(labels)
      ]
      folder_selector = (
          '      <label for="folder_idx">Target Folder</label>\n'
          f'      <select id="folder_idx" name="folder_idx">{"".join(option_items)}</select>\n'
      )

      folder_items = []
      for idx, (folder_path, label) in enumerate(zip(self.shared_dirs, labels)):
        file_count = len(self._list_folder_files(folder_path))
        count_text = "1 file" if file_count == 1 else f"{file_count} files"
        folder_items.append(
            f'<li class="folder-item">'
            f'<a class="folder-link" href="/folder/{idx}">'
            f'<span class="folder-name">📁 {html.escape(label)}</span>'
            f'<span class="size">{count_text} ›</span>'
            f'</a></li>'
        )
      download_card = f"""  <div class="card">
    <h3>📂 Shared Folders (Click to open)</h3>
    <ul>{"".join(folder_items)}</ul>
  </div>"""
    else:
      folder_selector = '      <input type="hidden" name="folder_idx" value="0">\n'
      if self.shared_dirs:
        label = labels[0]
        folder_path = self.shared_dirs[0]
        list_html = self._render_file_items(0, folder_path)
        download_card = f"""  <div class="card">
    <h3>📂 {html.escape(label)} (Click to download)</h3>
    <ul>{list_html}</ul>
  </div>"""
      else:
        download_card = """  <div class="card">
    <h3>📂 Computer File</h3>
    <ul><li>No Folder Shared!</li></ul>
  </div>"""

    body_html = f"""  <div class="card">
    <h3>Sending File to Computer</h3>
    <form method="POST" enctype="multipart/form-data">
{folder_selector}      <input type="file" name="file" multiple required>
      <button type="submit">Upload File</button>
    </form>
  </div>
{download_card}"""
    return self._render_page("I Am FileShare", body_html)

  def _render_folder(self, idx):
    labels = build_folder_labels(self.shared_dirs)
    label = labels[idx]
    folder_path = self.shared_dirs[idx]
    list_html = self._render_file_items(idx, folder_path)

    body_html = f"""  <a class="back-link" href="/">← Back to Folders</a>
  <div class="card">
    <h3>Sending File to {html.escape(label)}</h3>
    <form method="POST" action="/" enctype="multipart/form-data">
      <input type="hidden" name="folder_idx" value="{idx}">
      <input type="hidden" name="return_to" value="/folder/{idx}">
      <input type="file" name="file" multiple required>
      <button type="submit">Upload File</button>
    </form>
  </div>
  <div class="card">
    <h3>📂 {html.escape(label)} (Click to download)</h3>
    <ul>{list_html}</ul>
  </div>"""
    return self._render_page(f"{label} - I Am FileShare", body_html)

  def _send_html(self, page):
    self.send_response(200)
    self.send_header("Content-type", "text/html; charset=utf-8")
    self.end_headers()
    self.wfile.write(page.encode("utf-8"))

  def _serve_download(self, rel_path):
    idx_str, sep, raw_filename = rel_path.partition("/")
    if not sep or not idx_str.isdigit():
      self.send_error(404, "Not Found")
      return

    idx = int(idx_str)
    if idx < 0 or idx >= len(self.shared_dirs):
      self.send_error(404, "Folder Not Found")
      return

    filename = unquote(raw_filename)
    if (
        not filename
        or "/" in filename
        or "\\" in filename
        or os.path.basename(filename) != filename
        or filename in (".", "..")
    ):
      self.send_error(400, "Invalid filename")
      return

    folder_real = os.path.realpath(self.shared_dirs[idx])
    file_real = os.path.realpath(os.path.join(folder_real, filename))
    try:
      common = os.path.commonpath([folder_real, file_real])
    except ValueError:
      self.send_error(403, "Forbidden")
      return

    if common != folder_real or not os.path.isfile(file_real):
      self.send_error(404, "File Not Found")
      return

    ctype = self.guess_type(file_real)
    file_size = os.path.getsize(file_real)
    self.send_response(200)
    self.send_header("Content-Type", ctype)
    self.send_header("Content-Length", str(file_size))
    self.send_header(
        "Content-Disposition",
        f"attachment; filename*=UTF-8''{quote(filename)}",
    )
    self.end_headers()
    try:
      with open(file_real, "rb") as f:
        shutil.copyfileobj(f, self.wfile)
    except (BrokenPipeError, ConnectionResetError):
      pass

  def do_GET(self):
    parsed_path = urlsplit(self.path).path
    if parsed_path == "/":
      self._send_html(self._render_index())
    elif parsed_path.startswith("/folder/"):
      idx_str = parsed_path[len("/folder/"):].rstrip("/")
      if idx_str.isdigit():
        idx = int(idx_str)
        if 0 <= idx < len(self.shared_dirs):
          self._send_html(self._render_folder(idx))
          return
      self.send_error(404, "Folder Not Found")
    elif parsed_path.startswith("/download/"):
      self._serve_download(parsed_path[len("/download/"):])
    else:
      self.send_error(404, "Not Found")

  def do_POST(self):
    if not self.shared_dirs:
      self.send_error(400, "No shared folders available")
      return

    content_type = self.headers.get("Content-Type", "")
    boundary_match = re.search(r'boundary="?([^";]+)"?', content_type)
    if not boundary_match:
      self.send_error(400, "Bad Request")
      return

    boundary = boundary_match.group(1).strip().encode()
    content_length = int(self.headers.get("Content-Length", 0))
    body = self.rfile.read(content_length)

    target_idx = 0
    return_to = "/"
    uploaded_files = []

    parts = body.split(b"--" + boundary)
    for part in parts:
      if not part or part in (b"--\r\n", b"--"):
        continue
      header, sep, data = part.partition(b"\r\n\r\n")
      if not sep:
        continue
      if data.endswith(b"\r\n"):
        data = data[:-2]

      if b'filename="' in header:
        fname_match = re.search(rb'filename="([^"]+)"', header)
        if fname_match and fname_match.group(1):
          filename = os.path.basename(
              fname_match.group(1).decode("utf-8", errors="replace")
          )
          if filename and filename not in (".", ".."):
            uploaded_files.append((filename, data))
      elif b'name="folder_idx"' in header:
        try:
          parsed_idx = int(data.decode("utf-8", errors="replace").strip())
          if 0 <= parsed_idx < len(self.shared_dirs):
            target_idx = parsed_idx
        except ValueError:
          pass
      elif b'name="return_to"' in header:
        candidate = data.decode("utf-8", errors="replace").strip()
        if candidate == "/":
          return_to = "/"
        elif candidate.startswith("/folder/"):
          ret_idx_str = candidate[len("/folder/"):]
          if ret_idx_str.isdigit() and 0 <= int(ret_idx_str) < len(self.shared_dirs):
            return_to = f"/folder/{int(ret_idx_str)}"

    target_dir = self.shared_dirs[target_idx]
    for filename, file_data in uploaded_files:
      save_path = os.path.join(target_dir, filename)
      with open(save_path, "wb") as f:
        f.write(file_data)

    self.send_response(303)
    self.send_header("Location", return_to)
    self.end_headers()

  def log_message(self, format, *args):
    pass  # close log on console avoid delay when create .exe


class MiniFileShareApp:

  def __init__(self, root):
    self.root = root
    self.root.title("I am FileShare")
    self.root.geometry("380x580")
    self.root.configure(bg="#18181b")
    self.root.resizable(False, False)

    self.port = 8080
    self.shared_dirs = []  # Start with no folders selected on every launch.
    self.server = None
    self.is_running = False

    # Head
    tk.Label(
        root,
        text="I am FileShare",
        font=("Segoe UI", 16, "bold"),
        bg="#18181b",
        fg="#a78bfa",
    ).pack(pady=(15, 5))
    tk.Label(
        root,
        text="Share with Wi-Fi Faster",
        font=("Segoe UI", 9),
        bg="#18181b",
        fg="#a1a1aa",
    ).pack()

    # Selected folders header
    self.dir_count_label = tk.Label(
        root,
        text="Folders (0): Not selected",
        font=("Segoe UI", 9, "bold"),
        bg="#18181b",
        fg="#e4e4e7",
        anchor="w",
    )
    self.dir_count_label.pack(pady=(10, 4), fill="x", padx=20)

    # Selected folders list
    list_frame = tk.Frame(root, bg="#27272a", bd=0)
    list_frame.pack(fill="x", padx=20)

    scrollbar = tk.Scrollbar(list_frame, orient="vertical")
    self.folder_listbox = tk.Listbox(
        list_frame,
        selectmode=tk.EXTENDED,
        height=5,
        font=("Segoe UI", 8),
        bg="#27272a",
        fg="#e4e4e7",
        selectbackground="#7c3aed",
        selectforeground="white",
        highlightthickness=0,
        borderwidth=0,
        activestyle="none",
        yscrollcommand=scrollbar.set,
    )
    scrollbar.config(command=self.folder_listbox.yview)
    self.folder_listbox.pack(side="left", fill="both", expand=True, padx=6, pady=6)
    scrollbar.pack(side="right", fill="y")

    # Folder action buttons
    btn_frame = tk.Frame(root, bg="#18181b")
    btn_frame.pack(pady=(8, 4), padx=20, fill="x")

    tk.Button(
        btn_frame,
        text="+ Add Folder",
        command=self.add_folder,
        bg="#3f3f46",
        fg="white",
        relief="flat",
        font=("Segoe UI", 9),
        cursor="hand2",
    ).pack(side="left", expand=True, fill="x", padx=(0, 4), ipady=3)

    tk.Button(
        btn_frame,
        text="Remove",
        command=self.remove_selected_folders,
        bg="#3f3f46",
        fg="white",
        relief="flat",
        font=("Segoe UI", 9),
        cursor="hand2",
    ).pack(side="left", expand=True, fill="x", padx=4, ipady=3)

    tk.Button(
        btn_frame,
        text="Clear",
        command=self.clear_folders,
        bg="#3f3f46",
        fg="white",
        relief="flat",
        font=("Segoe UI", 9),
        cursor="hand2",
    ).pack(side="left", expand=True, fill="x", padx=(4, 0), ipady=3)

    # QR Code area
    self.qr_label = tk.Label(root, bg="#18181b")
    self.qr_label.pack(pady=10)

    # Link URL
    self.url_var = tk.StringVar(value="Click Share Button")
    self.url_entry = tk.Entry(
        root,
        textvariable=self.url_var,
        font=("Consolas", 10, "bold"),
        justify="center",
        bg="#27272a",
        fg="#60a5fa",
        relief="flat",
        readonlybackground="#27272a",
        state="readonly",
    )
    self.url_entry.pack(pady=5, padx=25, fill="x", ipady=5)

    # Open/Close Server
    self.toggle_btn = tk.Button(
        root,
        text="Share File",
        command=self.toggle_server,
        bg="#7c3aed",
        fg="white",
        font=("Segoe UI", 11, "bold"),
        relief="flat",
        cursor="hand2",
    )
    self.toggle_btn.pack(pady=12, padx=25, fill="x", ipady=6)

    # Clear the selected folders and stop the server when the window closes.
    self.root.protocol("WM_DELETE_WINDOW", self.on_close)

  def refresh_folder_list(self):
    """Sync the Listbox and header count with self.shared_dirs."""
    self.folder_listbox.delete(0, tk.END)
    for folder in self.shared_dirs:
      self.folder_listbox.insert(tk.END, folder)

    count = len(self.shared_dirs)
    if count == 0:
      self.dir_count_label.config(text="Folders (0): Not selected")
    else:
      self.dir_count_label.config(text=f"Selected Folders ({count}):")

  def on_close(self):
    """Stop sharing and clear the selected folders before exiting."""
    if self.server:
      self.server.shutdown()
      self.server.server_close()
      self.server = None
    self.shared_dirs.clear()
    self.root.destroy()

  def add_folder(self):
    """Open a folder picker dialog to add a folder to the share list."""
    if self.is_running:
      messagebox.showwarning(
          "Warning",
          "Please Stop Sharing File before Change Path",
          parent=self.root,
      )
      return False
    folder = filedialog.askdirectory(
        title="Select a folder to share", parent=self.root
    )
    if folder:
      normalized = os.path.normpath(folder)
      existing_keys = {os.path.normcase(p) for p in self.shared_dirs}
      if os.path.normcase(normalized) in existing_keys:
        messagebox.showinfo(
            "Already Added",
            "This folder is already in the share list.",
            parent=self.root,
        )
        return False
      self.shared_dirs.append(normalized)
      self.refresh_folder_list()
      return True
    return False

  def remove_selected_folders(self):
    """Remove the highlighted folder(s) from the share list."""
    if self.is_running:
      messagebox.showwarning(
          "Warning",
          "Please Stop Sharing File before Change Path",
          parent=self.root,
      )
      return
    selected = self.folder_listbox.curselection()
    if not selected:
      return
    for idx in reversed(selected):
      del self.shared_dirs[idx]
    self.refresh_folder_list()

  def clear_folders(self):
    """Remove all folders from the share list."""
    if self.is_running:
      messagebox.showwarning(
          "Warning",
          "Please Stop Sharing File before Change Path",
          parent=self.root,
      )
      return
    self.shared_dirs.clear()
    self.refresh_folder_list()

  def generate_qr(self, url):
    qr = qrcode.QRCode(box_size=5, border=2)
    qr.add_data(url)
    qr.make(fit=True)
    img = qr.make_image(fill_color="#18181b", back_color="white")
    bio = io.BytesIO()
    img.save(bio, format="PNG")
    pil_img = Image.open(bio)
    self.tk_img = ImageTk.PhotoImage(pil_img)
    self.qr_label.config(image=self.tk_img)

  def toggle_server(self):
    if not self.is_running:
      # Require the user to choose at least one folder before sharing can start.
      if not self.shared_dirs:
        self.add_folder()

      self.shared_dirs = [d for d in self.shared_dirs if os.path.isdir(d)]
      self.refresh_folder_list()

      if not self.shared_dirs:
        messagebox.showwarning(
            "No Folder Selected",
            "Please select at least one folder before sharing.",
            parent=self.root,
        )
        return

      ip = get_local_ip()
      url = f"http://{ip}:{self.port}"
      handler = partial(CustomShareHandler, shared_dirs=list(self.shared_dirs))
      try:
        self.server = ThreadingHTTPServer(("0.0.0.0", self.port), handler)
      except OSError:
        self.port += 1
        url = f"http://{ip}:{self.port}"
        self.server = ThreadingHTTPServer(("0.0.0.0", self.port), handler)

      threading.Thread(target=self.server.serve_forever, daemon=True).start()
      self.is_running = True
      self.url_var.set(url)
      self.generate_qr(url)
      self.toggle_btn.config(text="Stop File Share", bg="#dc2626")
    else:
      if self.server:
        self.server.shutdown()
        self.server.server_close()
        self.server = None
      self.is_running = False
      self.url_var.set("File Share Stoped")
      self.qr_label.config(image="")
      self.toggle_btn.config(text="Share File", bg="#7c3aed")


if __name__ == "__main__":
  root = tk.Tk()
  app = MiniFileShareApp(root)
  try:
    root.mainloop()
  finally:
    app.shared_dirs.clear()