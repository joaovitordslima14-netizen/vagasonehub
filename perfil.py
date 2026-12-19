"""Leitura de currículos: extrai texto, skills e área; monta o perfil de busca."""
import io
import json
import re
import unicodedata
import zipfile

# Catálogo de skills reconhecidas no currículo (nome -> peso base)
CATALOGO = {
    "python": 3, "java": 2, "javascript": 3, "typescript": 3, "php": 2,
    "c#": 2, "c++": 2, "react": 3, "angular": 2, "vue": 2, "node": 3,
    "flask": 2, "django": 2, "express": 2, "spring": 2, "laravel": 2,
    "html": 1, "css": 1, "api rest": 2, "rest": 1, "git": 1, "docker": 2,
    "sql": 3, "postgresql": 2, "mysql": 2, "sql server": 2, "mongodb": 2,
    "power bi": 3, "dax": 2, "etl": 2, "bigquery": 2, "excel": 1,
    "pandas": 2, "machine learning": 2, "linux": 1, "intune": 1,
    "suporte": 1, "redes": 1, "windows server": 1, "dados": 2,
    "dashboard": 2, "scrum": 1, "kanban": 1,
}

AREAS = {
    "desenvolvimento": ["desenvolvedor", "desenvolvimento de software",
                        "programador", "full stack", "fullstack", "back-end",
                        "front-end", "software"],
    "dados": ["dados", "data", "power bi", "business intelligence", " bi ",
              "etl", "dashboard", "analista de dados"],
    "suporte": ["suporte", "help desk", "infraestrutura", "field",
                "tecnico de ti", "analista de suporte"],
    "administrativo": ["administrativo", "assistente administrativo",
                       "auxiliar administrativo", "administracao"],
}
ROTULOS_AREA = {"desenvolvimento": "Desenvolvimento", "dados": "Dados / BI",
                "suporte": "Suporte de TI", "administrativo": "Administrativo",
                "geral": "Geral", "recente": "Currículo mais recente"}


def _norm(texto):
    texto = unicodedata.normalize("NFKD", (texto or "").lower())
    return "".join(c for c in texto if not unicodedata.combining(c))


def extrair_texto(nome_arquivo, conteudo):
    ext = nome_arquivo.rsplit(".", 1)[-1].lower()
    if ext == "txt":
        return conteudo.decode("utf-8", errors="ignore")
    if ext == "docx":
        with zipfile.ZipFile(io.BytesIO(conteudo)) as z:
            xml = z.read("word/document.xml").decode("utf-8", errors="ignore")
        xml = re.sub(r"</w:p>", "\n", xml)
        return re.sub(r"<[^>]+>", " ", xml)
    if ext == "pdf":
        from pypdf import PdfReader  # pip install pypdf
        leitor = PdfReader(io.BytesIO(conteudo))
        return "\n".join(p.extract_text() or "" for p in leitor.pages)
    raise ValueError("Formato não suportado. Envie PDF, DOCX ou TXT.")


def detectar_skills(texto):
    t = _norm(texto)
    return [s for s in CATALOGO if _norm(s) in t]


def detectar_area(texto, nome=""):
    t = " " + _norm(nome + " " + texto) + " "
    pontos = {a: sum(t.count(_norm(p)) for p in palavras)
              for a, palavras in AREAS.items()}
    melhor = max(pontos, key=pontos.get)
    return melhor if pontos[melhor] > 0 else "geral"


def area_da_vaga(titulo):
    return detectar_area("", titulo)


def detectar_local(texto):
    """Tenta achar cidade/estado no currículo (ex.: 'Gravataí/RS').

    Retorna (cidade, estado) com o que encontrar; '' no que não achar.
    """
    import locais
    t = texto or ""
    # Padrão Cidade/UF ou Cidade - UF
    m = re.search(r"([A-ZÀ-Ú][\wÀ-ú]+(?: [A-ZÀ-Úa-zà-ú]+){0,3})\s*[/\-–]\s*"
                  r"(AC|AL|AP|AM|BA|CE|DF|ES|GO|MA|MT|MS|MG|PA|PB|PR|PE|PI|"
                  r"RJ|RN|RS|RO|RR|SC|SP|SE|TO)\b", t)
    if m:
        return m.group(1).strip(), locais.ESTADOS[m.group(2).lower()]
    # Cidade conhecida das regiões metropolitanas + estado por extenso
    tn = _norm(t)
    for cidade, vizinhas in locais.VIZINHAS.items():
        for v in vizinhas:
            if _norm(v) in tn:
                for uf, nome in locais.ESTADOS.items():
                    if _norm(nome) in tn:
                        return v.title(), nome
                return v.title(), ""
    for uf, nome in locais.ESTADOS.items():
        if _norm(nome) in tn:
            return "", nome
    return "", ""


def montar_perfil(curriculos, preferencia, localizacao=None):
    """curriculos: lista de dicts (mais recente primeiro), com skills em lista.

    preferencia: 'recente' ou uma área. Retorna o perfil usado no ranking:
    skills com peso (o currículo preferido pesa mais) + área preferida.
    """
    if not curriculos:
        return None
    if preferencia and preferencia != "recente":
        ordenados = sorted(curriculos,
                           key=lambda c: 0 if c["area"] == preferencia else 1)
        area_preferida = preferencia
    else:
        ordenados = list(curriculos)  # já vem do mais recente pro mais antigo
        area_preferida = ordenados[0]["area"]
    pesos = [1.0, 0.7, 0.5, 0.35, 0.25]
    skills = {}
    for i, cv in enumerate(ordenados):
        fator = pesos[i] if i < len(pesos) else 0.2
        for s in cv["skills"]:
            peso = CATALOGO.get(s, 1) * fator
            skills[s] = max(skills.get(s, 0), peso)
    return {"skills": skills, "area_preferida": area_preferida,
            "curriculos": ordenados,
            "principal": ordenados[0]["nome"],
            "localizacao": localizacao}


def skills_json(skills):
    return json.dumps(skills, ensure_ascii=False)
