"""LinkedIn via alertas de e-mail (sem scraping, sem risco pra conta).

Como usar:
1. No LinkedIn, crie alertas de vaga (cargo + localidade) com envio diário.
2. Salve os e-mails de alerta como arquivo .eml ou .html na pasta dados/alertas/
   (ou configure leitura IMAP da sua caixa e salve os anexos lá).
3. Este coletor lê os arquivos e extrai título/empresa/link das vagas.
"""
import html
import os
import re

PASTA = os.path.join(os.path.dirname(__file__), "..", "dados", "alertas")

PADRAO_LINK = re.compile(
    r'href="(https://www\.linkedin\.com/(?:comm/)?jobs/view/[^"]+)"[^>]*>(.*?)</a>',
    re.IGNORECASE | re.DOTALL,
)


def _limpar(texto):
    texto = re.sub(r"<[^>]+>", " ", texto)
    return html.unescape(re.sub(r"\s+", " ", texto)).strip()


def extrair(conteudo):
    """Extrai vagas de um e-mail de alerta do LinkedIn (texto/HTML)."""
    vagas = []
    if True:
        for link, titulo in PADRAO_LINK.findall(conteudo):
            titulo = _limpar(titulo)
            if not titulo or len(titulo) < 4:
                continue
            vagas.append({
                "fonte": "LinkedIn (alerta)",
                "titulo": titulo,
                "empresa": "",
                "cidade": "",
                "estado": "",
                "modalidade": "",
                "descricao": "",
                "link": html.unescape(link).split("?")[0],
                "publicada_em": "",
            })
    return vagas


def buscar():
    vagas = []
    if not os.path.isdir(PASTA):
        return vagas
    for nome in sorted(os.listdir(PASTA)):
        if not nome.lower().endswith((".eml", ".html", ".htm", ".txt")):
            continue
        with open(os.path.join(PASTA, nome), encoding="utf-8",
                  errors="ignore") as f:
            vagas += extrair(f.read())
    return vagas
