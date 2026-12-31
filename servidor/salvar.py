#!/usr/bin/env python3
"""Guarda o progresso do jogo Tudo no Lugar.

Um arquivo JSON por jogador em ./dados/<id>.json. Só a biblioteca padrão do Python.
  GET  /s/<id>  -> devolve o progresso (404 se não existir)
  PUT  /s/<id>  -> grava o progresso (guarda o anterior em <id>.bak)
  GET  /ok      -> teste de vida
Escuta só em 127.0.0.1; quem publica para fora é o Tailscale Funnel.
"""
import json
import os
import re
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PORTA = 8790
PASTA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "dados")
ORIGENS = {"https://vitor-brosque.github.io", "http://localhost:8000", "http://127.0.0.1:8000"}
ID_OK = re.compile(r"^[a-z0-9-]{4,40}$")
MAX_BYTES = 20_000      # um progresso completo tem cerca de 1 KB
MAX_JOGADORES = 200     # trava contra alguém de fora enchendo o disco


def valido(d):
    return (isinstance(d, dict) and d.get("v") == 1 and isinstance(d.get("levels"), dict)
            and isinstance(d.get("coins"), (int, float)) and len(d["levels"]) <= 200)


class Pedido(BaseHTTPRequestHandler):
    server_version = "tnl-save"

    def _resposta(self, codigo, corpo=None):
        dados = json.dumps(corpo, ensure_ascii=False).encode() if corpo is not None else b""
        self.send_response(codigo)
        origem = self.headers.get("Origin", "")
        if origem in ORIGENS:
            self.send_header("Access-Control-Allow-Origin", origem)
            self.send_header("Vary", "Origin")
            self.send_header("Access-Control-Allow-Methods", "GET, PUT, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type")
            self.send_header("Access-Control-Max-Age", "86400")
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(dados)))
        self.end_headers()
        self.wfile.write(dados)

    def _arquivo(self):
        m = re.match(r"^/s/([^/?#]+)$", self.path)
        if not m or not ID_OK.match(m.group(1)):
            return None
        return os.path.join(PASTA, m.group(1) + ".json")

    def do_OPTIONS(self):
        self._resposta(204)

    def do_GET(self):
        if self.path == "/ok":
            return self._resposta(200, {"ok": True})
        arq = self._arquivo()
        if not arq:
            return self._resposta(400, {"erro": "pedido invalido"})
        if not os.path.exists(arq):
            return self._resposta(404, {"erro": "sem progresso"})
        with open(arq, encoding="utf-8") as f:
            self._resposta(200, json.load(f))

    def do_PUT(self):
        arq = self._arquivo()
        tamanho = int(self.headers.get("Content-Length") or 0)
        if not arq or tamanho <= 0 or tamanho > MAX_BYTES:
            return self._resposta(400, {"erro": "pedido invalido"})
        try:
            d = json.loads(self.rfile.read(tamanho).decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return self._resposta(400, {"erro": "json invalido"})
        if not valido(d):
            return self._resposta(400, {"erro": "progresso invalido"})
        novo = not os.path.exists(arq)
        if novo and len([n for n in os.listdir(PASTA) if n.endswith(".json")]) >= MAX_JOGADORES:
            return self._resposta(507, {"erro": "limite de jogadores"})
        if not novo:
            os.replace(arq, arq[:-5] + ".bak")
        d["salvo_em"] = int(time.time())
        tmp = arq + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False)
        os.replace(tmp, arq)
        self._resposta(200, {"ok": True})

    def log_message(self, fmt, *args):
        print("%s %s" % (self.address_string(), fmt % args), flush=True)


if __name__ == "__main__":
    os.makedirs(PASTA, exist_ok=True)
    print("ouvindo em 127.0.0.1:%d, dados em %s" % (PORTA, PASTA), flush=True)
    ThreadingHTTPServer(("127.0.0.1", PORTA), Pedido).serve_forever()
