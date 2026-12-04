# I am FileShare

A Python GUI (`tkinter`) and HTTP server application for sharing files over Wi-Fi / local network, with QR Code generation for opening the link from other devices.

## Required Libraries

Install the libraries needed to generate and display the QR Code before running:

```bash
pip install qrcode pillow
```

- `qrcode` — generates the QR Code
- `pillow` (`PIL`) — handles and displays the QR Code image in the application window

> Note: Other modules used in `fileshare.py` (`tkinter`, `http.server`, `socket`, `threading`, etc.) are part of Python's standard library.

## Usage

1. Run the application:
   ```bash
   python fileshare.py
   ```
2. Click **+ Add Folder** to add one or more folders you want to share (you can add multiple folders, use **Remove** to remove selected folders, or **Clear** to clear the list; if no folder is selected when clicking **Share File**, you will be prompted to select one).
3. Click **Share File** to start the server (uses port `8080` by default and increments the port automatically if it is already in use).
4. The application will display the `http://<IP>:<Port>` URL and a QR Code.
5. Open a web browser on another device (or scan the QR Code) using the displayed IP and port to:
   - **Download files** from any of the shared folders on the host machine (when multiple folders are shared, click a folder first to view and download the files inside it).
   - **Upload files** via IP from another machine by choosing the target shared folder and selecting one or more files.
6. Click **Stop File Share** to stop sharing (this shuts down the server while keeping your selected folders so you can adjust or share them again; the list resets when you restart the application).
