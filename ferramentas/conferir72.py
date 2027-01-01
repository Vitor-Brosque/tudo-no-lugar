"""Confere as 72 fases numa das versões, num Chrome sem janela.

  python ferramentas/conferir72.py a        (ou b)
  python ferramentas/conferir72.py a 0 11   (só as fases 0 a 11)

A página abre com ?conf=1, monta cada fase 3 vezes e testa 20 ordens de caixas em cada montagem.
Demora de 10 a 30 minutos. Se alguma fase não tiver solução, termina com erro."""
import os, shutil, subprocess, sys, tempfile, threading, time
from functools import partial
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from urllib.parse import unquote

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from publicar import RAIZ, CHROMES

pasta = sys.argv[1] if len(sys.argv) > 1 else ""
if pasta not in ("a", "b", "t"):
    print(__doc__); sys.exit(2)
extra = ("&de=%s&ate=%s" % (sys.argv[2], sys.argv[3])) if len(sys.argv) > 3 else ""
chrome = next((c for c in CHROMES if os.path.exists(c)), None)
if not chrome:
    print("PAROU: não achei o Chrome."); sys.exit(1)
resultado = {}


class H(SimpleHTTPRequestHandler):
    def do_GET(self):
        if self.path.startswith("/__autoteste"):
            resultado["r"] = unquote(self.path.split("r=", 1)[-1])
            self.send_response(204); self.end_headers(); return
        return super().do_GET()

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def log_message(self, *a):
        pass


srv = ThreadingHTTPServer(("127.0.0.1", 0), partial(H, directory=RAIZ))
threading.Thread(target=srv.serve_forever, daemon=True).start()
perfil = tempfile.mkdtemp(prefix="tnl-chrome-")
url = "http://127.0.0.1:%d/%s/?conf=1%s" % (srv.server_address[1], pasta, extra)
proc = subprocess.Popen([chrome, "--headless=new", "--user-data-dir=" + perfil, "--no-first-run",
                         "--enable-unsafe-swiftshader", "--window-size=430,900", url],
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
t0 = time.time()
while "r" not in resultado and time.time() - t0 < 3000:
    time.sleep(1)
subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True)
srv.shutdown()
time.sleep(.5)
shutil.rmtree(perfil, ignore_errors=True)
r = resultado.get("r", "FALHOU: a página não terminou em 50 minutos")
print("conferência das fases de %s/: %s (%.0f min)" % (pasta, r, (time.time() - t0) / 60))
sys.exit(0 if r.startswith("OK") else 1)
