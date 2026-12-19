"""Coletor Adzuna (API oficial, chave gratuita).
Cadastro: https://developer.adzuna.com  -> defina no ambiente:
  ADZUNA_APP_ID e ADZUNA_APP_KEY
Sem as chaves, este coletor é pulado.
"""
import json
import os
import urllib.parse
import urllib.request


def buscar(termo, local="Porto Alegre", limite=30):
    app_id = os.environ.get("ADZUNA_APP_ID")
    app_key = os.environ.get("ADZUNA_APP_KEY")
    if not app_id or not app_key:
        return []
    params = urllib.parse.urlencode({
        "app_id": app_id, "app_key": app_key,
        "what": termo, "where": local,
        "results_per_page": limite, "content-type": "application/json",
    })
    url = f"https://api.adzuna.com/v1/api/jobs/br/search/1?{params}"
    try:
        with urllib.request.urlopen(url, timeout=20) as resp:
            dados = json.loads(resp.read().decode("utf-8"))
    except Exception as e:
        print(f"[adzuna] erro: {e}")
        return []
    vagas = []
    for v in dados.get("results", []):
        vagas.append({
            "fonte": "Adzuna",
            "titulo": v.get("title", ""),
            "empresa": (v.get("company") or {}).get("display_name", ""),
            "cidade": (v.get("location") or {}).get("display_name", ""),
            "estado": "",
            "modalidade": "",
            "descricao": v.get("description", "") or "",
            "link": v.get("redirect_url", ""),
            "publicada_em": v.get("created", ""),
        })
    return vagas
