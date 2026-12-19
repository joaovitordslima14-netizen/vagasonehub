"""LinkedIn via alertas de e-mail (sem scraping, sem risco pra conta).

Como usar:
1. No LinkedIn, crie alertas de vaga (cargo + localidade) com envio diário.
2. Salve os e-mails de alerta como arquivo .eml ou .html e importe no app
   (ou deixe os arquivos na pasta dados/alertas/ pra coleta local).
3. Este coletor lê os arquivos e extrai título/empresa/local/link.

O .eml que o Gmail baixa é MIME: o HTML costuma vir codificado em
quoted-printable ou base64. Por isso a extração primeiro decodifica o
e-mail de verdade (biblioteca `email`) e só depois procura os links —
procurar direto no arquivo cru não acha nada.
"""
import email
import html
import os
import quopri
import re
from email import policy

PASTA = os.path.join(os.path.dirname(__file__), "..", "dados", "alertas")

# href com aspas duplas, simples ou sem aspas; aceita /comm/jobs/view/ e
# também o formato com slug: /jobs/view/desenvolvedor-junior-at-empresa-123
PADRAO_LINK = re.compile(
    r'href\s*=\s*["\']?(https?://(?:www\.)?linkedin\.com/(?:comm/)?jobs/view/[^"\'\s>]+)'
    r'["\']?[^>]*>(.*?)</a>',
    re.IGNORECASE | re.DOTALL,
)
PADRAO_URL_SOLTA = re.compile(
    r'https?://(?:www\.)?linkedin\.com/(?:comm/)?jobs/view/[^\s<>"\')]+',
    re.IGNORECASE,
)

# Textos de botão/link genérico que apontam pra mesma vaga do título
TITULOS_GENERICOS = {
    "ver vaga", "ver a vaga", "visualizar vaga", "candidatar-se",
    "candidatura simplificada", "apply", "view job", "ver emprego",
    "saiba mais", "clique aqui",
}


def _limpar(texto):
    texto = re.sub(r"<[^>]+>", " ", texto or "")
    return html.unescape(re.sub(r"\s+", " ", texto)).strip()


def _partes_decodificadas(conteudo):
    """Devolve os textos (HTML e/ou puro) já decodificados do arquivo.

    Aceita .eml MIME (multipart, quoted-printable, base64), HTML solto e
    texto puro. Se não parecer e-mail, devolve o conteúdo como está.
    """
    bruto = conteudo if isinstance(conteudo, bytes) else conteudo.encode(
        "utf-8", errors="ignore")
    cabeca = bruto[:4000].lower()
    parece_email = (b"content-type:" in cabeca or b"mime-version:" in cabeca
                    or b"content-transfer-encoding:" in cabeca)
    if parece_email:
        try:
            msg = email.message_from_bytes(bruto, policy=policy.default)
            partes = []
            for parte in msg.walk():
                if parte.get_content_maintype() != "text":
                    continue
                try:
                    partes.append(parte.get_content())
                except Exception:
                    payload = parte.get_payload(decode=True)
                    if payload:
                        partes.append(payload.decode("utf-8", errors="ignore"))
            if partes:
                return partes
        except Exception:
            pass
    texto = bruto.decode("utf-8", errors="ignore")
    # HTML solto mas ainda em quoted-printable (href=3D"https://...")
    if "=3d" in texto.lower() or "=\n" in texto or "=\r\n" in texto:
        try:
            texto = quopri.decodestring(bruto).decode("utf-8", errors="ignore")
        except Exception:
            pass
    return [texto]


def _link_limpo(link):
    link = html.unescape(link).strip().rstrip(").,;")
    link = link.split("?")[0].split("#")[0]
    # /comm/jobs/view/123 -> /jobs/view/123 (link público da vaga)
    return link.replace("linkedin.com/comm/jobs/", "linkedin.com/jobs/")


def _contexto(html_texto, fim_ancora):
    """Empresa/cidade/modalidade do cartão da vaga, logo após o título.

    No e-mail do LinkedIn vem algo como:
    "Empresa X · Porto Alegre, Rio Grande do Sul, Brasil (Híbrido)"
    """
    trecho = _limpar(html_texto[fim_ancora:fim_ancora + 900])
    empresa = cidade = estado = modalidade = ""
    m = re.search(r"(remoto|híbrido|hibrido|presencial|home office)",
                  trecho, re.IGNORECASE)
    if m:
        modalidade = {"hibrido": "Híbrido", "híbrido": "Híbrido",
                      "remoto": "Remoto", "home office": "Remoto",
                      "presencial": "Presencial"}[m.group(1).lower()]
    # "Empresa · Cidade, Estado" ou "Empresa · Cidade"
    m = re.match(r"^(.{2,80}?)\s*[·•|]\s*([^·•|()]{2,80})", trecho)
    if m:
        empresa = m.group(1).strip(" -–—")
        local = m.group(2).strip(" -–—,")
        local = re.sub(r",?\s*brasil\s*$", "", local, flags=re.IGNORECASE)
        pedacos = [p.strip() for p in local.split(",") if p.strip()]
        if pedacos:
            cidade = pedacos[0]
        if len(pedacos) > 1:
            estado = pedacos[1]
    return empresa, cidade, estado, modalidade


def extrair(conteudo):
    """Extrai vagas de um e-mail de alerta do LinkedIn (texto/HTML/.eml)."""
    por_link = {}
    for texto in _partes_decodificadas(conteudo):
        for m in PADRAO_LINK.finditer(texto):
            link = _link_limpo(m.group(1))
            titulo = _limpar(m.group(2))
            if not titulo or len(titulo) < 4:
                continue
            if titulo.lower() in TITULOS_GENERICOS:
                continue
            empresa, cidade, estado, modalidade = _contexto(texto, m.end())
            atual = por_link.get(link)
            # A mesma vaga aparece 2x no e-mail (título e botão); fica a
            # versão com título mais completo / com empresa identificada
            if atual and (atual["empresa"] or len(atual["titulo"]) >= len(titulo)):
                continue
            por_link[link] = {
                "fonte": "LinkedIn (alerta)",
                "titulo": titulo,
                "empresa": empresa,
                "cidade": cidade,
                "estado": estado,
                "modalidade": modalidade,
                "descricao": " ".join(
                    p for p in (empresa, cidade, estado, modalidade) if p),
                "link": link,
                "publicada_em": "",
            }
        # E-mail em texto puro: só a URL, sem título clicável
        if not por_link:
            for url in PADRAO_URL_SOLTA.findall(texto):
                link = _link_limpo(url)
                slug = link.rstrip("/").rsplit("/", 1)[-1]
                slug = re.sub(r"-\d+$", "", slug).replace("-", " ").strip()
                titulo = slug.capitalize() if len(slug) >= 4 else "Vaga do LinkedIn"
                por_link.setdefault(link, {
                    "fonte": "LinkedIn (alerta)",
                    "titulo": titulo,
                    "empresa": "", "cidade": "", "estado": "",
                    "modalidade": "", "descricao": "",
                    "link": link, "publicada_em": "",
                })
    return list(por_link.values())


def buscar():
    vagas = []
    if not os.path.isdir(PASTA):
        return vagas
    for nome in sorted(os.listdir(PASTA)):
        if not nome.lower().endswith((".eml", ".html", ".htm", ".txt")):
            continue
        with open(os.path.join(PASTA, nome), "rb") as f:
            vagas += extrair(f.read())
    return vagas
