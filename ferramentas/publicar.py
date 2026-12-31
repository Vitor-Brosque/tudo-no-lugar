"""Publicação em duas etapas, para o endereço em que ela joga nunca receber versão que não abre.

  python ferramentas/publicar.py teste
      Carimba a versão em a/index.html, confere a sintaxe, gera t/index.html (endereço de teste)
      e abre essa página num Chrome sem janela: ela tem que começar uma fase e pegar um objeto sem erro.
      Depois: commit e push SÓ de t/. O endereço dela (a/ e b/) não muda.

  python ferramentas/publicar.py promover
      Só depois de o teste publicado ter sido conferido. Confere a/ de novo, gera b/ (gerar_b.py)
      e confere b/. Depois: commit e push de a/ e b/.

  python ferramentas/publicar.py conferir a|b|t
      Só roda a conferência automática numa das pastas.

Se qualquer conferência falhar, o programa para com erro e nada deve ser publicado.
Só usa a biblioteca padrão do Python, o node e o Chrome já instalado."""
import io, os, re, shutil, subprocess, sys, tempfile, threading, time
from functools import partial
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from urllib.parse import unquote

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHROMES = [r"C:\Program Files\Google\Chrome\Application\chrome.exe",
           r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
           os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe")]


def parar(msg):
    print("PAROU: " + msg)
    sys.exit(1)


def ler(rel):
    return io.open(os.path.join(RAIZ, rel), encoding="utf-8", newline="").read()


def gravar(rel, texto):
    os.makedirs(os.path.dirname(os.path.join(RAIZ, rel)), exist_ok=True)
    io.open(os.path.join(RAIZ, rel), "w", encoding="utf-8", newline="").write(texto)


def sintaxe(rel):
    """node --check em cada <script> escrito na página."""
    blocos = re.findall(r"<script>(.*?)</script>", ler(rel), re.S)
    if not blocos:
        parar("não achei <script> em " + rel)
    for i, js in enumerate(blocos):
        tmp = os.path.join(tempfile.gettempdir(), "tnl-sintaxe-%d.js" % i)
        io.open(tmp, "w", encoding="utf-8").write(js)
        r = subprocess.run(["node", "--check", tmp], capture_output=True, text=True)
        os.remove(tmp)
        if r.returncode:
            parar("erro de sintaxe no script %d de %s:\n%s" % (i + 1, rel, r.stderr[:600]))
    print("sintaxe ok: %s (%d scripts)" % (rel, len(blocos)))


def conferir(pasta, espera=90):
    """Abre <pasta>/?autoteste=1 num Chrome sem janela e espera a página dizer o resultado."""
    chrome = next((c for c in CHROMES if os.path.exists(c)), None)
    if not chrome:
        parar("não achei o Chrome para a conferência automática. Abra a página à mão, comece uma fase e veja o console.")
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
    url = "http://127.0.0.1:%d/%s/?autoteste=1" % (srv.server_address[1], pasta)
    proc = subprocess.Popen([chrome, "--headless=new", "--user-data-dir=" + perfil, "--no-first-run",
                             "--enable-unsafe-swiftshader", url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    t0 = time.time()
    while "r" not in resultado and time.time() - t0 < espera:
        time.sleep(.3)
    subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True)
    srv.shutdown()
    time.sleep(.5)
    shutil.rmtree(perfil, ignore_errors=True)
    r = resultado.get("r", "FALHOU: a página não respondeu em %d s (precisa de internet para as bibliotecas)" % espera)
    print("conferência de %s/: %s (%.0f s)" % (pasta, r, time.time() - t0))
    if not r.startswith("OK"):
        parar("a página %s/ não passou na conferência. Nada deve ser publicado." % pasta)


def teste():
    a = ler("a/index.html")
    a, n = re.subn(r"const VERSAO='\d+'", "const VERSAO='" + time.strftime("%Y%m%d%H%M") + "'", a)
    if n != 1:
        parar("esperava um único VERSAO em a/index.html, achei %d" % n)
    gravar("a/index.html", a)
    sintaxe("a/index.html")
    # A página de teste é a mesma, lendo os modelos da pasta a/ e sem o manifesto (não é para instalar).
    t, n = re.subn(r"const PACK=\{[^}]*\}", lambda m: m.group(0).replace("'models/", "'../a/models/"), a)
    if n != 1 or "'../a/models/" not in t:
        parar("não achei a tabela PACK dos modelos em a/index.html")
    for velho, novo in (('<link rel="manifest" href="app.webmanifest">', ''),
                        ('<title>Tudo no Lugar (3D com modelos de artistas)</title>', '<title>Tudo no Lugar (TESTE)</title>')):
        if t.count(velho) != 1:
            parar("trecho esperado não achado em a/index.html: " + velho)
        t = t.replace(velho, novo)
    gravar("t/index.html", t)
    conferir("t")
    print("\nPróximo passo: commit e push SÓ de t/index.html (git add t/index.html). Não use 'git commit -a'.")
    print("Depois abrir https://vitor-brosque.github.io/tudo-no-lugar/t/ e conferir. Só então: python ferramentas/publicar.py promover")


def promover():
    sintaxe("a/index.html")
    conferir("a")
    r = subprocess.run([sys.executable, os.path.join("ferramentas", "gerar_b.py")], cwd=RAIZ)
    if r.returncode:
        parar("o gerador da 2D falhou. Nada deve ser publicado.")
    try:
        os.remove(os.path.join(RAIZ, "c.js"))
    except OSError:
        pass
    sintaxe("b/index.html")
    conferir("b")
    print("\nPróximo passo: commit e push de a/index.html, b/index.html e b/app.webmanifest. Nunca com ela jogando.")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "teste":
        teste()
    elif cmd == "promover":
        promover()
    elif cmd == "conferir" and len(sys.argv) > 2 and sys.argv[2] in ("a", "b", "t"):
        conferir(sys.argv[2])
    else:
        print(__doc__)
        sys.exit(2)
