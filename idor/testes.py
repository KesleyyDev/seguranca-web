# Testa os dois lados: o ataque e o uso normal.
# Rodar: python3 testes.py
import http.client
import subprocess
import sys
import time
import unittest
from pathlib import Path
from urllib.parse import urlencode

PASTA = Path(__file__).parent
PORTA = 8055


class Base:
    arquivo = None

    def setUp(self):
        # Sobe o servidor do zero em cada teste, com as consultas marcadas.
        self.servidor = subprocess.Popen(
            [sys.executable, str(PASTA / self.arquivo), str(PORTA)],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        self.addCleanup(self.desligar)
        for _ in range(50):
            try:
                self.pedir("GET", "/")
                break
            except ConnectionRefusedError:
                time.sleep(0.1)
        else:
            self.fail("o servidor nao subiu")
        self.ana = self.entrar("ana", "ana123")
        self.bruno = self.entrar("bruno", "bruno123")

    def desligar(self):
        self.servidor.terminate()
        self.servidor.wait()

    def pedir(self, metodo, caminho, dados=None, cookie=""):
        conexao = http.client.HTTPConnection("127.0.0.1", PORTA, timeout=5)
        try:
            conexao.request(metodo, caminho, urlencode(dados or {}), {"Cookie": cookie})
            resposta = conexao.getresponse()
            return resposta.status, resposta.read().decode(), resposta.getheader("Set-Cookie")
        finally:
            conexao.close()

    def entrar(self, usuario, senha):
        status, _, cookie = self.pedir("POST", "/login", {"usuario": usuario, "senha": senha})
        self.assertEqual(status, 303)
        return cookie.split(";")[0]

    def ver(self, cookie, consulta):
        return self.pedir("GET", f"/consulta?id={consulta}", cookie=cookie)

    def cancelar(self, cookie, consulta, paciente):
        return self.pedir("POST", "/cancelar", {"id": consulta, "paciente_id": paciente}, cookie)[0]


class Vulneravel(Base, unittest.TestCase):
    arquivo = "vulneravel.py"

    def test_ana_ve_a_consulta_do_bruno(self):
        status, pagina, _ = self.ver(self.ana, 1043)
        self.assertEqual(status, 200)
        self.assertIn("Dor no joelho", pagina)

    def test_ana_cancela_a_consulta_do_bruno(self):
        self.assertEqual(self.cancelar(self.ana, 1043, 2), 200)
        self.assertIn("Status: cancelada", self.ver(self.bruno, 1043)[1])


class Corrigido(Base, unittest.TestCase):
    arquivo = "corrigido.py"

    def test_ana_nao_ve_a_consulta_do_bruno(self):
        status, pagina, _ = self.ver(self.ana, 1043)
        self.assertEqual(status, 404)
        self.assertNotIn("Dor no joelho", pagina)

    def test_ana_nao_cancela_a_consulta_do_bruno(self):
        self.assertEqual(self.cancelar(self.ana, 1043, 2), 404)
        self.assertIn("Status: marcada", self.ver(self.bruno, 1043)[1])

    def test_sem_login_nao_cancela(self):
        self.assertEqual(self.cancelar("", 1043, 2), 401)
        self.assertIn("Status: marcada", self.ver(self.bruno, 1043)[1])

    def test_cada_um_ve_e_cancela_a_propria(self):
        for cookie, consulta, paciente in ((self.ana, 1042, 1), (self.bruno, 1043, 2)):
            self.assertEqual(self.ver(cookie, consulta)[0], 200)
            self.assertEqual(self.cancelar(cookie, consulta, paciente), 200)
            self.assertIn("Status: cancelada", self.ver(cookie, consulta)[1])


if __name__ == "__main__":
    unittest.main(verbosity=2)
