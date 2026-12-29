# VERSAO VULNERAVEL: tem falhas de IDOR DE PROPOSITO.
# Logins de teste: ana / ana123   e   bruno / bruno123
# So roda na tua maquina (127.0.0.1). Nunca publique nem use dados reais.

import html
import secrets
import sqlite3
import sys
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlparse

# --- Banco de dados (fica so na memoria, zera quando fecha) ---
db = sqlite3.connect(":memory:")
db.executescript("""
CREATE TABLE pacientes (id INTEGER, usuario TEXT, senha TEXT);
CREATE TABLE consultas (id INTEGER, paciente_id INTEGER, medico TEXT, motivo TEXT, status TEXT);
INSERT INTO pacientes VALUES (1, 'ana', 'ana123'), (2, 'bruno', 'bruno123');
INSERT INTO consultas VALUES
  (1042, 1, 'Dra. Lima', 'Retorno do exame de vista', 'marcada'),
  (1043, 2, 'Dr. Souza', 'Dor no joelho', 'marcada');
""")

sessoes = {}  # codigo do cookie -> id do paciente

LOGIN = """<h1>Clinica</h1><form method="post" action="/login">
<label>Usuario <input name="usuario"></label>
<label>Senha <input name="senha" type="password"></label>
<button>Entrar</button></form>"""


class Clinica(BaseHTTPRequestHandler):
    def responder(self, corpo, status=200, cabecalhos=()):
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        for nome, valor in cabecalhos:
            self.send_header(nome, valor)
        self.end_headers()
        self.wfile.write(corpo.encode())

    def paciente_logado(self):
        cookie = SimpleCookie(self.headers.get("Cookie", "")).get("sessao")
        return sessoes.get(cookie.value) if cookie else None

    def do_POST(self):
        tamanho = int(self.headers.get("Content-Length", 0))
        form = parse_qs(self.rfile.read(tamanho).decode())
        if urlparse(self.path).path == "/cancelar":
            return self.cancelar_consulta(form)
        achou = db.execute(
            "SELECT id FROM pacientes WHERE usuario = ? AND senha = ?",
            (form.get("usuario", [""])[0], form.get("senha", [""])[0]),
        ).fetchone()
        if not achou:
            return self.responder("<p>Login errado.</p>" + LOGIN, 401)
        codigo = secrets.token_hex(16)
        sessoes[codigo] = achou[0]
        self.responder("", 303, [
            ("Set-Cookie", f"sessao={codigo}; HttpOnly; SameSite=Lax"),
            ("Location", "/"),
        ])

    def do_GET(self):
        url = urlparse(self.path)
        paciente_id = self.paciente_logado()
        if paciente_id is None:
            return self.responder(LOGIN)
        if url.path == "/consulta":
            return self.ver_consulta(url, paciente_id)
        minhas = db.execute(
            "SELECT id FROM consultas WHERE paciente_id = ?", (paciente_id,)
        ).fetchall()
        links = "".join(f'<li><a href="/consulta?id={i}">Consulta {i}</a></li>' for (i,) in minhas)
        self.responder(f"<h1>Minhas consultas</h1><ul>{links}</ul>")

    def ver_consulta(self, url, paciente_id):
        consulta_id = parse_qs(url.query).get("id", [""])[0]
        c = db.execute(
            "SELECT id, medico, motivo, status FROM consultas WHERE id = ?",
            (consulta_id,),
        ).fetchone()
        if not c:
            return self.responder("<p>Consulta nao encontrada.</p>", 404)
        self.responder(f"<h1>Consulta {c[0]}</h1><p>Medico: {html.escape(c[1])}</p>"
                       f"<p>Motivo: {html.escape(c[2])}</p><p>Status: {c[3]}</p>"
                       f'<form method="post" action="/cancelar">'
                       f'<input type="hidden" name="id" value="{c[0]}">'
                       f'<input type="hidden" name="paciente_id" value="{paciente_id}">'
                       f"<button>Cancelar consulta</button></form><a href='/'>Voltar</a>")

    def cancelar_consulta(self, form):
        if self.paciente_logado() is None:
            return self.responder(LOGIN, 401)
        consulta_id = form.get("id", [""])[0]
        paciente_id = form.get("paciente_id", [""])[0]
        mudou = db.execute(
            "UPDATE consultas SET status = 'cancelada' WHERE id = ? AND paciente_id = ?",
            (consulta_id, paciente_id),
        ).rowcount
        if not mudou:
            return self.responder("<p>Consulta nao encontrada.</p>", 404)
        self.responder(f"<p>Consulta {html.escape(consulta_id)} cancelada.</p><a href='/'>Voltar</a>")


if __name__ == "__main__":
    porta = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
    print(f"Clinica no ar: http://localhost:{porta}  (Ctrl+C para parar)")
    HTTPServer(("127.0.0.1", porta), Clinica).serve_forever()
