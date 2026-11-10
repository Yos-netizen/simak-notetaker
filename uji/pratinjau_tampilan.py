"""Buka tampilan Simak dengan data contoh di browser, tanpa jendela aplikasi dan tanpa database.

Cara pakai (dari folder Notula):
    .venv\\Scripts\\python.exe uji\\pratinjau_tampilan.py
lalu buka http://127.0.0.1:8765/index.html?pratinjau
(atau ?pratinjau=kosong untuk keadaan belum ada rapat). Hanya bisa dibuka dari laptop ini.
"""

import functools
import http.server
from pathlib import Path

FOLDER = Path(__file__).resolve().parent.parent / "notula" / "tampilan"
PORT = 8765


def main():
    penangan = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(FOLDER))
    with http.server.ThreadingHTTPServer(("127.0.0.1", PORT), penangan) as server:
        print(f"Pratinjau: http://127.0.0.1:{PORT}/index.html?pratinjau  (Ctrl+C untuk berhenti)")
        server.serve_forever()


if __name__ == "__main__":
    main()
