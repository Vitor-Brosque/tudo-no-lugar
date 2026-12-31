#!/usr/bin/env python3
"""Guarda o progresso do jogo Tudo no Lugar.

Banco SQLite em ./dados/progresso.db (um arquivo só; vem junto com o Python, nada para instalar).
  tabela progresso: uma linha por jogador, com o progresso atual
  tabela historico: as últimas gravações de cada jogador, para poder voltar atrás

  GET  /s/<id>  -> devolve o progresso (404 se não existir)
  PUT  /s/<id>  -> grava o progresso (o anterior vai para o histórico)
  GET  /ok      -> teste de vida

Não tem login: o id comprido e sorteado de cada jogador é a senha dele.
Escuta só em 127.0.0.1; quem publica para fora é o Tailscale Funnel.

Para olhar o banco no home_lab:
  python3 salvar.py listar            -> jogadores e data da última gravação
  python3 salvar.py historico <id>    -> gravações guardadas de um jogador
  python3 salvar.py voltar <id> <n>   -> faz a gravação número n voltar a ser a atual
"""
import glob
import json
import os
import re
import sqlite3
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PORTA = int(os.environ.get("TNL_PORTA", "8790"))
PASTA = os.environ.get("TNL_DADOS") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "dados")
BANCO = os.path.join(PASTA, "progresso.db")
ORIGENS = {"https://vitor-brosque.github.io", "http://localhost:8000", "http://127.0.0.1:8000"}
ID_OK = re.compile(r"^[a-z0-9-]{4,40}$")
MAX_BYTES = 20_000      # um progresso completo tem cerca de 1 KB
MAX_JOGADORES = 200     # trava contra alguém de fora enchendo o disco
MAX_HISTORICO = 20      # gravações antigas guardadas por jogador


def valido(d):
    return (isinstance(d, dict) and d.get("v") == 1 and isinstance(d.get("levels"), dict)
            and isinstance(d.get("coins"), (int, float)) and len(d["levels"]) <= 200)


def abrir():
    """Uma conexão por pedido. O SQLite grava tudo ou nada: se a luz cair no meio, vale a gravação anterior."""
    con = sqlite3.connect(BANCO, timeout=10)
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA synchronous=FULL")
    return con


def preparar():
    os.makedirs(PASTA, exist_ok=True)
    con = abrir()
    with con:
        con.execute("CREATE TABLE IF NOT EXISTS progresso("
                    "id TEXT PRIMARY KEY, dados TEXT NOT NULL, salvo_em INTEGER NOT NULL)")
        con.execute("CREATE TABLE IF NOT EXISTS historico("
                    "n INTEGER PRIMARY KEY AUTOINCREMENT, id TEXT NOT NULL, dados TEXT NOT NULL, salvo_em INTEGER NOT NULL)")
        con.execute("CREATE INDEX IF NOT EXISTS historico_id ON historico(id, n)")
    # Traz para o banco os arquivos do formato antigo (um .json por jogador). Os arquivos ficam onde estão.
    trazidos = 0
    for arq in sorted(glob.glob(os.path.join(PASTA, "*.json"))):
        pid = os.path.basename(arq)[:-5]
        if not ID_OK.match(pid):
            continue
        try:
            with open(arq, encoding="utf-8") as f:
                d = json.load(f)
        except (OSError, ValueError):
            continue
        if not valido(d):
            continue
        quando = int(d.pop("salvo_em", 0) or os.path.getmtime(arq))
        with con:
            cur = con.execute("INSERT OR IGNORE INTO progresso(id, dados, salvo_em) VALUES(?,?,?)",
                              (pid, json.dumps(d, ensure_ascii=False), quando))
            trazidos += cur.rowcount
    con.close()
    return trazidos


def gravar(con, pid, d):
    """Devolve False se o limite de jogadores foi atingido."""
    texto = json.dumps(d, ensure_ascii=False, sort_keys=True)
    agora = int(time.time())
    with con:   # uma transação: ou entra tudo, ou não entra nada
        atual = con.execute("SELECT dados, salvo_em FROM progresso WHERE id=?", (pid,)).fetchone()
        if atual is None:
            if con.execute("SELECT COUNT(*) FROM progresso").fetchone()[0] >= MAX_JOGADORES:
                return False
        elif atual[0] != texto:
            con.execute("INSERT INTO historico(id, dados, salvo_em) VALUES(?,?,?)", (pid, atual[0], atual[1]))
            con.execute("DELETE FROM historico WHERE id=? AND n NOT IN "
                        "(SELECT n FROM historico WHERE id=? ORDER BY n DESC LIMIT ?)", (pid, pid, MAX_HISTORICO))
        con.execute("INSERT INTO progresso(id, dados, salvo_em) VALUES(?,?,?) "
                    "ON CONFLICT(id) DO UPDATE SET dados=excluded.dados, salvo_em=excluded.salvo_em",
                    (pid, texto, agora))
    return True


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
            # Aparelho dentro da rede Tailscale chega aqui por endereço interno; o Chrome só deixa com este aviso.
            self.send_header("Access-Control-Allow-Private-Network", "true")
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(dados)))
        self.end_headers()
        self.wfile.write(dados)

    def _id(self):
        m = re.match(r"^/s/([^/?#]+)$", self.path)
        return m.group(1) if m and ID_OK.match(m.group(1)) else None

    def do_OPTIONS(self):
        self._resposta(204)

    def do_GET(self):
        if self.path == "/ok":
            return self._resposta(200, {"ok": True})
        pid = self._id()
        if not pid:
            return self._resposta(400, {"erro": "pedido invalido"})
        con = abrir()
        try:
            linha = con.execute("SELECT dados, salvo_em FROM progresso WHERE id=?", (pid,)).fetchone()
        finally:
            con.close()
        if not linha:
            return self._resposta(404, {"erro": "sem progresso"})
        d = json.loads(linha[0])
        d["salvo_em"] = linha[1]
        self._resposta(200, d)

    def do_PUT(self):
        pid = self._id()
        try:
            tamanho = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            tamanho = 0
        if not pid or tamanho <= 0 or tamanho > MAX_BYTES:
            return self._resposta(400, {"erro": "pedido invalido"})
        try:
            d = json.loads(self.rfile.read(tamanho).decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return self._resposta(400, {"erro": "json invalido"})
        if not valido(d):
            return self._resposta(400, {"erro": "progresso invalido"})
        d.pop("salvo_em", None)
        con = abrir()
        try:
            coube = gravar(con, pid, d)
        finally:
            con.close()
        if not coube:
            return self._resposta(507, {"erro": "limite de jogadores"})
        self._resposta(200, {"ok": True})

    def log_message(self, fmt, *args):
        print("%s %s" % (self.address_string(), fmt % args), flush=True)


def resumo(texto):
    d = json.loads(texto)
    fases = d.get("levels", {})
    return "%d fases, %d estrelas, %d moedas" % (len(fases), sum(fases.values()), d.get("coins", 0))


def quando(t):
    return time.strftime("%d/%m/%Y %H:%M", time.localtime(t))


def comando(args):
    con = abrir()
    try:
        if args[0] == "listar":
            for pid, texto, t in con.execute("SELECT id, dados, salvo_em FROM progresso ORDER BY salvo_em DESC"):
                print("%-14s %s  %s" % (pid, quando(t), resumo(texto)))
        elif args[0] == "historico" and len(args) == 2:
            for n, texto, t in con.execute("SELECT n, dados, salvo_em FROM historico WHERE id=? ORDER BY n DESC", (args[1],)):
                print("%6d  %s  %s" % (n, quando(t), resumo(texto)))
        elif args[0] == "voltar" and len(args) == 3:
            linha = con.execute("SELECT dados FROM historico WHERE id=? AND n=?", (args[1], int(args[2]))).fetchone()
            if not linha:
                sys.exit("não achei essa gravação")
            gravar(con, args[1], json.loads(linha[0]))
            print("pronto: %s voltou para %s" % (args[1], resumo(linha[0])))
        else:
            sys.exit(__doc__)
    finally:
        con.close()


if __name__ == "__main__":
    trazidos = preparar()
    if len(sys.argv) > 1:
        comando(sys.argv[1:])
    else:
        print("ouvindo em 127.0.0.1:%d, banco em %s (%d trazidos do formato antigo)" % (PORTA, BANCO, trazidos), flush=True)
        ThreadingHTTPServer(("127.0.0.1", PORTA), Pedido).serve_forever()
