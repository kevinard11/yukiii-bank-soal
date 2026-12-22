"""Start the local server once, leaving other listeners untouched."""
import os
import subprocess
import sys
from http.client import HTTPConnection, HTTPException

host, port = "127.0.0.1", 8016
url = f"http://{host}:{port}"
conn = HTTPConnection(host, port, timeout=2)
try:
    conn.connect()
except ConnectionRefusedError:
    subprocess.run(["make", "build"], check=True)
    os.execv(sys.executable, [
        sys.executable, "-m", "uvicorn", "backend.app.main:app",
        "--host", host, "--port", str(port)
    ])

try:
    conn.request("GET", "/")
    response = conn.getresponse()
    if response.status == 200 and b"<title>Ruang Uji</title>" in response.read(8192):
        print(f"Ruang Uji sudah berjalan di {url}")
        sys.exit(0)
except (OSError, HTTPException):
    pass
finally:
    conn.close()
sys.exit(f"Port {port} sedang digunakan. Periksa dengan lsof -nP -iTCP:{port} -sTCP:LISTEN")
