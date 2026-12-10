"""Open the website on the local computer from the desktop application."""
import threading
import webbrowser
from http.server import ThreadingHTTPServer


_server = None
_lock = threading.Lock()


def website_address(path="/", port=0):
    """Start the read-only website on the desktop app's database."""
    global _server
    if not isinstance(path, str) or not path.startswith("/") or path.startswith("//"):
        raise ValueError("Жергілікті сайт беті қате көрсетілген.")
    with _lock:
        if _server is None:
            from backend.database import initialize
            from main import Handler

            initialize()
            server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            _server = server
        address = f"http://127.0.0.1:{_server.server_port}{path}"
    return address


def open_website(path="/"):
    address=website_address(path)
    webbrowser.open(address)
    return address
