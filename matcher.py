"""Filtros, deduplicação e ranking das vagas contra o perfil."""
import datetime
import re
import unicodedata

import config


def _norm(texto):
    texto = unicodedata.normalize("NFKD", (texto or "").lower())
    return "".join(c for c in texto if not unicodedata.combining(c))


def _contem(texto_norm, termos):
    return [t for t in termos if _norm(t) in texto_norm]


def avaliar(vaga, perfil=None):
    """Retorna (score, motivos, curriculo_sugerido) ou (None, motivo, None).

    Sem perfil, usa as skills fixas do config.py. Com perfil (currículos do
    usuário), usa as skills extraídas e dá bônus pra área preferida.
    """
    titulo = _norm(vaga["titulo"])
    texto = _norm(vaga["titulo"] + " " + vaga.get("descricao", ""))
    local = _norm(vaga.get("cidade", "") + " " + vaga.get("estado", ""))
    modalidade = _norm(vaga.get("modalidade", ""))

    # Vaga velha ou com prazo vencido não interessa (a Gupy guarda anúncio de anos atrás)
    hoje = datetime.date.today()
    for campo in ("prazo", "publicada_em"):
        valor = (vaga.get(campo) or "")[:10]
        try:
            data = datetime.date.fromisoformat(valor)
        except ValueError:
            continue
        if data.year < 2000:
            continue  # prazo ausente vem como 1970
        if campo == "prazo" and data < hoje:
            return None, "prazo de inscrição vencido", None
        if campo == "publicada_em" and (hoje - data).days > 120:
            return None, "vaga antiga demais", None

    # Graduação completa exigida fica fora até a formatura (2029),
    # a menos que aceite quem está cursando
    exige_superior = _contem(texto, ["superior completo", "graduacao completa",
                                     "ensino superior completo",
                                     "graduacao em ti", "formacao superior completa"])
    aceita_cursando = _contem(texto, ["cursando", "em andamento", "ultimos semestres"])
    if exige_superior and not aceita_cursando:
        return None, "exige graduação completa", None

    if _contem(titulo + " " + _norm(vaga.get("empresa", "")), config.CARGOS_EXCLUIR):
        return None, "nível acima do perfil / empresa confidencial", None
    if not _contem(titulo, config.CARGOS_INTERESSE):
        return None, "fora das áreas de interesse", None

    remoto = "remot" in modalidade or "remot" in local
    prefs_local = (perfil or {}).get("localizacao")
    if prefs_local:
        import locais
        ok, motivo = locais.aceita(vaga, prefs_local)
        if not ok:
            return None, motivo, None
    elif not remoto and local.strip():
        if not _contem(local, config.CIDADES_ACEITAS):
            return None, "cidade fora do raio aceito", None

    skills = perfil["skills"] if perfil else config.SKILLS
    score = 0
    motivos = []
    for skill, peso in skills.items():
        if _norm(skill) in texto:
            score += peso
            motivos.append(skill)
    if remoto:
        score += 2
        motivos.append("remoto")
    if "junior" in titulo or "júnior" in vaga["titulo"].lower():
        score += 3
        motivos.append("júnior")
    if "pleno" in titulo:
        score += 1

    sugerido = None
    if perfil:
        import perfil as perfil_mod
        area_vaga = perfil_mod.area_da_vaga(vaga["titulo"])
        if area_vaga == perfil["area_preferida"] and area_vaga != "geral":
            score += 6
            motivos.append("área preferida")
        # Currículo que mais combina com esta vaga (skills em comum)
        melhor, melhor_pontos = None, -1
        for cv in perfil["curriculos"]:
            pontos = sum(1 for s in cv["skills"] if _norm(s) in texto)
            if cv["area"] == area_vaga:
                pontos += 3
            if pontos > melhor_pontos:
                melhor, melhor_pontos = cv["nome"], pontos
        sugerido = melhor
    return round(score, 1), motivos, sugerido


def processar(vagas, perfil=None):
    """Deduplica por link e por título+empresa, filtra e ordena."""
    from collections import Counter
    excluidas = Counter()
    vistas = set()
    resultado = []
    for vaga in vagas:
        chave_link = vaga.get("link", "").split("?")[0].rstrip("/")
        chave_titulo = _norm(vaga["titulo"]) + "|" + _norm(vaga.get("empresa", ""))
        if (chave_link and chave_link in vistas) or chave_titulo in vistas:
            continue
        vistas.add(chave_link)
        vistas.add(chave_titulo)
        score, motivos, sugerido = avaliar(vaga, perfil)
        if score is None:
            excluidas[motivos] += 1
            continue
        vaga = dict(vaga, score=score, motivos=motivos,
                    curriculo_sugerido=sugerido)
        resultado.append(vaga)
    resultado.sort(key=lambda v: v["score"], reverse=True)
    for motivo, qtd in excluidas.most_common():
        print(f"  descartadas ({motivo}): {qtd}")
    return resultado
