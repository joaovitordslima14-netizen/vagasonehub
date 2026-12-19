"""Banco SQLite do app: usuários e currículos."""
import os
import sqlite3

BASE = os.path.dirname(os.path.abspath(__file__))
PASTA_DADOS = os.path.join(BASE, "dados")
PASTA_CURRICULOS = os.path.join(PASTA_DADOS, "curriculos")
BANCO = os.path.join(PASTA_DADOS, "app.db")


def conectar():
    os.makedirs(PASTA_CURRICULOS, exist_ok=True)
    con = sqlite3.connect(BANCO)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    return con


def iniciar():
    con = conectar()
    con.executescript("""
    CREATE TABLE IF NOT EXISTS usuarios (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        nome TEXT NOT NULL,
        email TEXT NOT NULL UNIQUE,
        senha_hash TEXT NOT NULL,
        preferencia TEXT NOT NULL DEFAULT 'recente',
        criado_em TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
    );
    CREATE TABLE IF NOT EXISTS curriculos (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        usuario_id INTEGER NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
        nome TEXT NOT NULL,
        area TEXT NOT NULL DEFAULT 'geral',
        arquivo TEXT NOT NULL,
        texto TEXT NOT NULL DEFAULT '',
        skills TEXT NOT NULL DEFAULT '[]',
        criado_em TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
    );
    """)
    # Preferências de localização (migração pra bancos já existentes)
    colunas = {l[1] for l in con.execute("PRAGMA table_info(usuarios)")}
    novas = {
        "modalidades": "TEXT NOT NULL DEFAULT 'remoto,hibrido,presencial'",
        "pais": "TEXT NOT NULL DEFAULT 'Brasil'",
        "estado": "TEXT NOT NULL DEFAULT ''",
        "cidade": "TEXT NOT NULL DEFAULT ''",
        "proximidade": "TEXT NOT NULL DEFAULT 'vizinhas'",
    }
    for nome, definicao in novas.items():
        if nome not in colunas:
            con.execute(f"ALTER TABLE usuarios ADD COLUMN {nome} {definicao}")
    con.commit()
    con.close()
