import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import app


class FazerLoginTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = Path(self.temp_dir.name) / "usuarios.db"
        conexao = sqlite3.connect(self.database)
        try:
            conexao.execute(
                "CREATE TABLE usuarios (username TEXT PRIMARY KEY, password_hash TEXT NOT NULL)"
            )
            conexao.execute(
                "INSERT INTO usuarios (username, password_hash) VALUES (?, ?)",
                ("aluna", app.hash_senha("Senha-segura-123")),
            )
            conexao.commit()
        finally:
            conexao.close()
        self.database_patch = patch.object(app, "BANCO_DADOS", self.database)
        self.database_patch.start()

    def tearDown(self):
        self.database_patch.stop()
        self.temp_dir.cleanup()

    def test_autentica_senha_correta(self):
        self.assertEqual(app.fazer_login("aluna", "Senha-segura-123"), "Access Granted")

    def test_rejeita_senha_incorreta(self):
        self.assertEqual(app.fazer_login("aluna", "senha-errada"), "Denied")

    def test_entrada_manipulada_nao_contorna_autenticacao(self):
        usuario = "' OR 1=1 --"
        self.assertEqual(app.fazer_login(usuario, "qualquer-senha"), "Denied")

    def test_rejeita_entradas_invalidas_sem_consultar_banco(self):
        entradas_invalidas = (
            (None, "senha"),
            ("aluna", None),
            ("", "senha"),
            ("aluna", ""),
            ("x" * 129, "senha"),
            ("\ud800", "senha"),
            ("aluna", "x" * 1025),
        )
        for usuario, senha in entradas_invalidas:
            with self.subTest(usuario=usuario, senha=senha):
                self.assertEqual(app.fazer_login(usuario, senha), "Denied")

    def test_hash_invalido_e_rejeitado(self):
        self.assertFalse(app.verificar_senha("senha", "x" * 10000))
        self.assertFalse(app.verificar_senha("senha", None))

    def test_banco_ausente_falha_fechado_sem_criar_arquivo(self):
        banco_ausente = self.database.parent / "ausente.db"
        with patch.object(app, "BANCO_DADOS", banco_ausente):
            with self.assertLogs("app", level="ERROR"):
                self.assertEqual(app.fazer_login("aluna", "senha"), "Denied")
        self.assertFalse(banco_ausente.exists())

    def test_hash_usa_salt_diferente_e_valida_senha(self):
        primeiro = app.hash_senha("Senha-segura-123")
        segundo = app.hash_senha("Senha-segura-123")
        self.assertNotEqual(primeiro, segundo)
        self.assertTrue(app.verificar_senha("Senha-segura-123", primeiro))
        self.assertFalse(app.verificar_senha("outra-senha", primeiro))


if __name__ == "__main__":
    unittest.main()
