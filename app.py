import base64
import hashlib
import hmac
import logging
import os
import sqlite3
from contextlib import closing
from pathlib import Path


BANCO_DADOS = Path(__file__).resolve().with_name("banco_de_dados.db")
_LOGGER = logging.getLogger(__name__)
_SCRYPT_N = 2**14
_SCRYPT_R = 8
_SCRYPT_P = 1
_SCRYPT_DKLEN = 32
_SCRYPT_MAXMEM = 64 * 1024 * 1024
_TAMANHO_MAX_SENHA = 1024
_TAMANHO_MAX_USUARIO = 128


def _bytes_senha(senha):
    if not isinstance(senha, str) or not senha:
        raise ValueError("A senha deve ser um texto não vazio.")
    senha_bytes = senha.encode("utf-8")
    if len(senha_bytes) > _TAMANHO_MAX_SENHA:
        raise ValueError("A senha excede o tamanho máximo permitido.")
    return senha_bytes


def hash_senha(senha):
    """Gera um hash scrypt com salt aleatório para armazenamento."""
    senha_bytes = _bytes_senha(senha)
    salt = os.urandom(16)
    digest = hashlib.scrypt(
        senha_bytes,
        salt=salt,
        n=_SCRYPT_N,
        r=_SCRYPT_R,
        p=_SCRYPT_P,
        dklen=_SCRYPT_DKLEN,
        maxmem=_SCRYPT_MAXMEM,
    )
    return (
        f"scrypt$v1${base64.b64encode(salt).decode('ascii')}"
        f"${base64.b64encode(digest).decode('ascii')}"
    )


def verificar_senha(senha, senha_hash):
    """Compara uma senha com um hash scrypt sem comparação variável no tempo."""
    try:
        senha_bytes = _bytes_senha(senha)
        if not isinstance(senha_hash, str) or len(senha_hash) > 128:
            return False
        algoritmo, versao, salt_b64, digest_b64 = senha_hash.split("$", 3)
        if algoritmo != "scrypt" or versao != "v1":
            return False
        salt = base64.b64decode(salt_b64, validate=True)
        digest_armazenado = base64.b64decode(digest_b64, validate=True)
        if len(salt) != 16 or len(digest_armazenado) != _SCRYPT_DKLEN:
            return False
        digest_calculado = hashlib.scrypt(
            senha_bytes,
            salt=salt,
            n=_SCRYPT_N,
            r=_SCRYPT_R,
            p=_SCRYPT_P,
            dklen=_SCRYPT_DKLEN,
            maxmem=_SCRYPT_MAXMEM,
        )
        return hmac.compare_digest(digest_calculado, digest_armazenado)
    except (AttributeError, TypeError, ValueError):
        return False


def fazer_login(usuario, senha):
    """Autentica sem expor detalhes do banco ou aceitar SQL na entrada."""
    if (
        not isinstance(usuario, str)
        or not usuario
        or len(usuario) > _TAMANHO_MAX_USUARIO
    ):
        return "Denied"
    try:
        usuario.encode("utf-8")
        _bytes_senha(senha)
    except (AttributeError, TypeError, ValueError):
        return "Denied"

    caminho_uri = f"{Path(BANCO_DADOS).resolve().as_uri()}?mode=ro"
    try:
        with closing(
            sqlite3.connect(caminho_uri, uri=True, timeout=5)
        ) as conexao:
            resultado = conexao.execute(
                "SELECT password_hash FROM usuarios WHERE username = ? LIMIT 1",
                (usuario,),
            ).fetchone()
    except sqlite3.Error:
        _LOGGER.exception("Falha ao consultar o banco durante a autenticação.")
        return "Denied"

    if resultado and verificar_senha(senha, resultado[0]):
        return "Access Granted"
    return "Denied"
