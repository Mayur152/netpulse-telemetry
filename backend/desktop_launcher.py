import os
import sys
import threading
import time
import traceback
import urllib.request
import webbrowser

print("====================================================", flush=True)
print("  NetPulse Desktop Engine Starting...", flush=True)
print("====================================================", flush=True)

try:
    if getattr(sys, "frozen", False):
        base_dir = sys._MEIPASS
        backend_dir = os.path.join(base_dir, "backend")
        if backend_dir not in sys.path:
            sys.path.insert(0, backend_dir)
    else:
        backend_dir = str(Path(__file__).resolve().parent)
        if backend_dir not in sys.path:
            sys.path.insert(0, backend_dir)

    import uvicorn
    from main import app  # noqa: E402

    def _open_browser(url: str):
        for _ in range(40):
            try:
                with urllib.request.urlopen(f"{url}/api/health", timeout=1) as resp:
                    if resp.status == 200:
                        webbrowser.open(url)
                        return
            except Exception:
                time.sleep(0.25)

    if __name__ == "__main__":
        host = "127.0.0.1"
        port = 8000
        url = f"http://{host}:{port}"

        print(f"  Dashboard URL : {url}", flush=True)
        print(f"  Metrics URL   : {url}/metrics", flush=True)
        print("  Press Ctrl+C or close this window to stop.", flush=True)
        print("====================================================", flush=True)

        threading.Thread(target=_open_browser, args=(url,), daemon=True).start()
        uvicorn.run(app, host=host, port=port, log_level="warning")
except Exception:
    traceback.print_exc()
    input("\nStartup failed. Press Enter to exit...")
