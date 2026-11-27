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
2. Click **Pick up Folder** to select the folder you want to share (if no folder is selected when clicking **Share File**, you will be prompted to select one).
3. Click **Share File** to start the server (uses port `8080` by default and increments the port automatically if it is already in use).
4. The application will display the `http://<IP>:<Port>` URL and a QR Code.
5. Open a web browser on another device (or scan the QR Code) using the displayed IP and port to:
   - **Download files** from the shared folder on the host machine.
   - **Upload files** via IP from another machine into the folder on the machine with the open port (supports selecting multiple files).
6. Click **Stop File Share** to stop sharing (this shuts down the server and clears the selected folder; you must stop sharing before changing the folder).
