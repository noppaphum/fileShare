from functools import partial
import html
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import io
import os
import re
import socket
import threading
import tkinter as tk
from tkinter import filedialog, messagebox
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


class CustomShareHandler(SimpleHTTPRequestHandler):

  def do_GET(self):
    if self.path == "/":
      files = os.listdir(self.directory)
      file_items = []
      for f in sorted(files):
        full_path = os.path.join(self.directory, f)
        if os.path.isfile(full_path):
          size_mb = os.path.getsize(full_path) / (1024 * 1024)
          file_items.append(
              f'<li><a href="{html.escape(f)}" download>{html.escape(f)}</a> '
              f'<span class="size">({size_mb:.2f} MB)</span></li>'
          )
      list_html = (
          "".join(file_items)
          if file_items
          else "<li>No File Here!</li>"
      )

      page = f"""<!DOCTYPE html>
<html lang="th"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>I Am FileShare</title>
<style>
  body {{ font-family: system-ui, sans-serif; background: #121212; color: #f0f0f0; max-width: 600px; margin: 20px auto; padding: 0 16px; }}
  .card {{ background: #1e1e24; padding: 18px; border-radius: 12px; margin-bottom: 20px; border: 1px solid #333; }}
  h3 {{ margin-top: 0; color: #a78bfa; }}
  input[type=file] {{ width: 100%; margin: 10px 0; color: #ccc; }}
  button {{ background: linear-gradient(135deg, #7c3aed, #3b82f6); color: white; border: none; padding: 10px 20px; border-radius: 8px; font-size: 16px; cursor: pointer; width: 100%; font-weight: bold; }}
  ul {{ list-style: none; padding: 0; }}
  li {{ padding: 10px 0; border-bottom: 1px solid #2e2e36; display: flex; justify-content: space-between; }}
  a {{ color: #60a5fa; text-decoration: none; word-break: break-all; }}
  .size {{ color: #888; font-size: 0.85em; margin-left: 8px; white-space: nowrap; }}
</style></head>
<body>
  <div class="card">
    <h3>Sending File to Computer</h3>
    <form method="POST" enctype="multipart/form-data">
      <input type="file" name="file" multiple required>
      <button type="submit">Up load File</button>
    </form>
  </div>
  <div class="card">
    <h3>📂 Computer File (Click to download)</h3>
    <ul>{list_html}</ul>
  </div>
</body></html>"""
      self.send_response(200)
      self.send_header("Content-type", "text/html; charset=utf-8")
      self.end_headers()
      self.wfile.write(page.encode("utf-8"))
    else:
      super().do_GET()

  def do_POST(self):
    content_type = self.headers.get("Content-Type", "")
    boundary_match = re.search(r"boundary=(.+)", content_type)
    if not boundary_match:
      self.send_error(400, "Bad Request")
      return

    boundary = boundary_match.group(1).encode()
    content_length = int(self.headers.get("Content-Length", 0))
    body = self.rfile.read(content_length)

    parts = body.split(b"--" + boundary)
    for part in parts:
      if b'filename="' in part:
        header, _, file_data = part.partition(b"\r\n\r\n")
        file_data = file_data.rstrip(b"\r\n")
        fname_match = re.search(rb'filename="([^"]+)"', header)
        if fname_match and fname_match.group(1):
          filename = os.path.basename(
              fname_match.group(1).decode("utf-8", errors="replace")
          )
          save_path = os.path.join(self.directory, filename)
          with open(save_path, "wb") as f:
            f.write(file_data)

    self.send_response(303)
    self.send_header("Location", "/")
    self.end_headers()

  def log_message(self, format, *args):
    pass  # close log on console avoid delay when create .exe


class MiniFileShareApp:

  def __init__(self, root):
    self.root = root
    self.root.title("I am FileShare")
    self.root.geometry("360x490")
    self.root.configure(bg="#18181b")
    self.root.resizable(False, False)

    self.port = 8080
    self.shared_dir = None  # Start with no folder selected on every launch.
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

    # Show currently selected folder path
    self.dir_label = tk.Label(
        root,
        text="Folder: Not selected",
        font=("Segoe UI", 8),
        bg="#27272a",
        fg="#e4e4e7",
        wraplength=310,
        pady=6,
        padx=10,
    )
    self.dir_label.pack(pady=10, fill="x", padx=20)

    tk.Button(
        root,
        text="Pick up Folder",
        command=self.choose_folder,
        bg="#3f3f46",
        fg="white",
        relief="flat",
        font=("Segoe UI", 9),
        cursor="hand2",
    ).pack(pady=2)

    #QR Code area
    self.qr_label = tk.Label(root, bg="#18181b")
    self.qr_label.pack(pady=12)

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

    #Open/Close Server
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

    # Clear the selected folder and stop the server when the window closes.
    self.root.protocol("WM_DELETE_WINDOW", self.on_close)

  def on_close(self):
    """Stop sharing and clear the selected folder before exiting."""
    if self.server:
      self.server.shutdown()
      self.server.server_close()
      self.server = None
    self.shared_dir = None
    self.root.destroy()

  def choose_folder(self):
    """Open a folder picker dialog to choose the folder to share."""
    if self.is_running:
      messagebox.showwarning(
          "Warning", "Please Stop Sharing File before Change Path"
      )
      return False
    folder = filedialog.askdirectory(
        title="Select a folder to share", parent=self.root
    )
    if folder:
      self.shared_dir = folder
      self.dir_label.config(text=f"Folder: {self.shared_dir}")
      return True
    return False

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
      # Require the user to choose a folder before sharing can start.
      if not self.shared_dir:
        self.choose_folder()
      if not self.shared_dir or not os.path.isdir(self.shared_dir):
        self.shared_dir = None
        self.dir_label.config(text="Folder: Not selected")
        messagebox.showwarning(
            "No Folder Selected",
            "Please select a folder before sharing.",
            parent=self.root,
        )
        return

      ip = get_local_ip()
      url = f"http://{ip}:{self.port}"
      handler = partial(CustomShareHandler, directory=self.shared_dir)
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
      # Clear the selected folder when sharing stops.
      self.shared_dir = None
      self.dir_label.config(text="Folder: Not selected")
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
    app.shared_dir = None