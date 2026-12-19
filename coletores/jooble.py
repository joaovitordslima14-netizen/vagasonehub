"""Coletor Jooble (API oficial, chave gratuita mediante cadastro).
Cadastro: https://jooble.org/api/about -> defina JOOBLE_API_KEY no ambiente.
Sem a chave, este coletor é pulado.
"""
import json
import os
import urllib.request


def buscar(termo, local="Porto Alegre"):
    chave = os.environ.get("JOOBLE_API_KEY")
    if not chave:
        return []
    corpo = json.dumps({"keywords": termo, "location": local}).encode()
    req = urllib.request.Request(
        f"https://br.jooble.org/api/{chave}",
        data=corpo,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            dados = json.loads(resp.read().decode("utf-8"))
    except Exception as e:
        print(f"[jooble] erro: {e}")
        return []
    vagas = []
    for v in dados.get("jobs", []):
        vagas.append({
            "fonte": "Jooble",
            "titulo": v.get("title", ""),
            "empresa": v.get("company", ""),
            "cidade": v.get("location", ""),
            "estado": "",
            "modalidade": v.get("type", ""),
            "descricao": v.get("snippet", "") or "",
            "link": v.get("link", ""),
            "publicada_em": v.get("updated", ""),
        })
    return vagas
