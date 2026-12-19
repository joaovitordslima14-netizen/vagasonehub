"""Coletor Gupy: usa o endpoint público do portal de vagas da Gupy.

Busca por termo (jobName) em todas as empresas da plataforma,
sem login e sem chave. Requisições espaçadas para não sobrecarregar.
"""
import json
import time
import urllib.parse
import urllib.request

BASE = "https://portal.gupy.io/api/job-search/jobs"  # endpoint atual do portal (o antigo employability-portal retornava 404)
HEADERS = {
    "User-Agent": "Mozilla/5.0 (vagas-app pessoal)",
    "Accept": "application/json",
    "Referer": "https://portal.gupy.io/",
}


def buscar(termo, limite=50, paginas=2):
    vagas = []
    for pagina in range(paginas):
        params = urllib.parse.urlencode({
            "jobName": termo,
            "limit": limite,
            "offset": pagina * limite,
        })
        req = urllib.request.Request(f"{BASE}?{params}", headers=HEADERS)
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                dados = json.loads(resp.read().decode("utf-8"))
        except Exception as e:
            print(f"[gupy] erro buscando '{termo}': {e}")
            break
        itens = dados.get("data", []) if isinstance(dados, dict) else []
        if not itens:
            break
        for v in itens:
            vagas.append({
                "fonte": "Gupy",
                "titulo": v.get("name", ""),
                "empresa": v.get("careerPageName", ""),
                "cidade": v.get("city", ""),
                "estado": v.get("state", ""),
                "modalidade": {"remote": "Remoto", "hybrid": "Híbrido",
                               "on-site": "Presencial"}.get(
                                   v.get("workplaceType", ""),
                                   "Remoto" if v.get("isRemoteWork") else "Presencial"),
                "descricao": v.get("description", "") or "",
                "link": v.get("jobUrl", ""),
                "publicada_em": v.get("publishedDate", ""),
                "prazo": v.get("applicationDeadline", ""),
            })
        time.sleep(1.5)  # educado com o servidor
    return vagas
