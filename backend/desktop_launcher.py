import os
import sys
import threading
import time
import traceback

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


def _run_server(host: str, port: int):
    uvicorn.run(app, host=host, port=port, log_level="warning")


if __name__ == "__main__":
    try:
        host = "127.0.0.1"
        port = 8000
        threading.Thread(target=_run_server, args=(host, port), daemon=True).start()
        while True:
            time.sleep(1.0)
    except KeyboardInterrupt:
        pass
    except Exception:
        traceback.print_exc()
