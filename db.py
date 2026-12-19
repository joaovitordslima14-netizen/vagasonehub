"""Banco de dados do app: usuários, currículos e vagas coletadas.

- Com a variável de ambiente DATABASE_URL (Postgres, ex.: Neon), tudo fica
  salvo fora do servidor e sobrevive a reinícios e deploys.
- Sem ela (uso local), usa SQLite em dados/app.db.

O arquivo de cada currículo é guardado dentro do banco (coluna conteudo),
então nada importante depende do disco do servidor.
"""
import os
import sqlite3

BASE = os.path.dirname(os.path.abspath(__file__))
PASTA_DADOS = os.path.join(BASE, "dados")
BANCO = os.path.join(PASTA_DADOS, "app.db")
DATABASE_URL = os.environ.get("DATABASE_URL", "")


def _postgres():
    return DATABASE_URL.startswith(("postgres://", "postgresql://"))


def conectar():
    if _postgres():
        import psycopg
        from psycopg.rows import dict_row
        return psycopg.connect(DATABASE_URL, row_factory=dict_row)
    os.makedirs(PASTA_DADOS, exist_ok=True)
    con = sqlite3.connect(BANCO)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    return con


def _sql(sql):
    return sql.replace("?", "%s") if _postgres() else sql


def todos(sql, params=()):
    con = conectar()
    try:
        linhas = con.execute(_sql(sql), params).fetchall()
        return [dict(l) for l in linhas]
    finally:
        con.close()


def um(sql, params=()):
    linhas = todos(sql, params)
    return linhas[0] if linhas else None


def executar(sql, params=()):
    """INSERT/UPDATE/DELETE com commit. Retorna o id inserido, se houver."""
    con = conectar()
    try:
        if (_postgres() and sql.strip().upper().startswith("INSERT")
                and "vagas_cache" not in sql):
            cur = con.execute(_sql(sql) + " RETURNING id", params)
            novo_id = cur.fetchone()["id"]
        else:
            cur = con.execute(_sql(sql), params)
            novo_id = getattr(cur, "lastrowid", None)
        con.commit()
        return novo_id
    finally:
        con.close()


def iniciar():
    if _postgres():
        comandos = [
            """CREATE TABLE IF NOT EXISTS usuarios (
                id SERIAL PRIMARY KEY,
                nome TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                senha_hash TEXT NOT NULL,
                preferencia TEXT NOT NULL DEFAULT 'recente',
                modalidades TEXT NOT NULL DEFAULT 'remoto,hibrido,presencial',
                pais TEXT NOT NULL DEFAULT 'Brasil',
                estado TEXT NOT NULL DEFAULT '',
                cidade TEXT NOT NULL DEFAULT '',
                proximidade TEXT NOT NULL DEFAULT 'vizinhas',
                criado_em TIMESTAMP NOT NULL DEFAULT now())""",
            """CREATE TABLE IF NOT EXISTS curriculos (
                id SERIAL PRIMARY KEY,
                usuario_id INTEGER NOT NULL REFERENCES usuarios(id)
                    ON DELETE CASCADE,
                nome TEXT NOT NULL,
                area TEXT NOT NULL DEFAULT 'geral',
                arquivo TEXT NOT NULL,
                conteudo BYTEA,
                texto TEXT NOT NULL DEFAULT '',
                skills TEXT NOT NULL DEFAULT '[]',
                criado_em TIMESTAMP NOT NULL DEFAULT now())""",
            """CREATE TABLE IF NOT EXISTS alertas_linkedin (
                usuario_id INTEGER PRIMARY KEY REFERENCES usuarios(id)
                    ON DELETE CASCADE,
                vagas TEXT NOT NULL DEFAULT '[]',
                atualizado_em TIMESTAMP NOT NULL DEFAULT now())""",
            """CREATE TABLE IF NOT EXISTS vagas_cache (
                usuario_id INTEGER PRIMARY KEY REFERENCES usuarios(id)
                    ON DELETE CASCADE,
                dados TEXT NOT NULL DEFAULT '[]',
                atualizado_em TIMESTAMP NOT NULL DEFAULT now())""",
        ]
        con = conectar()
        for comando in comandos:
            con.execute(comando)
        con.commit()
        con.close()
        return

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
    CREATE TABLE IF NOT EXISTS alertas_linkedin (
        usuario_id INTEGER PRIMARY KEY REFERENCES usuarios(id) ON DELETE CASCADE,
        vagas TEXT NOT NULL DEFAULT '[]',
        atualizado_em TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
    );
    CREATE TABLE IF NOT EXISTS vagas_cache (
        usuario_id INTEGER PRIMARY KEY REFERENCES usuarios(id) ON DELETE CASCADE,
        dados TEXT NOT NULL DEFAULT '[]',
        atualizado_em TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
    );
    """)
    # Migrações pra bancos locais já existentes
    colunas_u = {l[1] for l in con.execute("PRAGMA table_info(usuarios)")}
    for nome, definicao in {
        "modalidades": "TEXT NOT NULL DEFAULT 'remoto,hibrido,presencial'",
        "pais": "TEXT NOT NULL DEFAULT 'Brasil'",
        "estado": "TEXT NOT NULL DEFAULT ''",
        "cidade": "TEXT NOT NULL DEFAULT ''",
        "proximidade": "TEXT NOT NULL DEFAULT 'vizinhas'",
    }.items():
        if nome not in colunas_u:
            con.execute(f"ALTER TABLE usuarios ADD COLUMN {nome} {definicao}")
    colunas_c = {l[1] for l in con.execute("PRAGMA table_info(curriculos)")}
    if "conteudo" not in colunas_c:
        con.execute("ALTER TABLE curriculos ADD COLUMN conteudo BLOB")
    con.commit()
    con.close()
