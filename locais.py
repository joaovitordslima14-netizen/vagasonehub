"""Localização: estados, cidades vizinhas e o filtro por modalidade/local.

A pessoa escolhe as modalidades aceitas (remoto, híbrido, presencial) e,
opcionalmente, país, estado e/ou cidade — em qualquer combinação. Campo
vazio = sem filtro naquele nível. No presencial, a proximidade define o
raio a partir da cidade escolhida: só a cidade, cidades vizinhas, o estado
inteiro ou qualquer lugar.
"""
import unicodedata

ESTADOS = {
    "ac": "Acre", "al": "Alagoas", "ap": "Amapá", "am": "Amazonas",
    "ba": "Bahia", "ce": "Ceará", "df": "Distrito Federal",
    "es": "Espírito Santo", "go": "Goiás", "ma": "Maranhão",
    "mt": "Mato Grosso", "ms": "Mato Grosso do Sul", "mg": "Minas Gerais",
    "pa": "Pará", "pb": "Paraíba", "pr": "Paraná", "pe": "Pernambuco",
    "pi": "Piauí", "rj": "Rio de Janeiro", "rn": "Rio Grande do Norte",
    "rs": "Rio Grande do Sul", "ro": "Rondônia", "rr": "Roraima",
    "sc": "Santa Catarina", "sp": "São Paulo", "se": "Sergipe",
    "to": "Tocantins",
}

# Regiões metropolitanas: cidade -> vizinhas aceitas no raio "vizinhas"
VIZINHAS = {
    "gravatai": ["gravataí", "cachoeirinha", "alvorada", "viamão",
                 "porto alegre", "canoas", "esteio", "sapucaia do sul"],
    "porto alegre": ["porto alegre", "canoas", "gravataí", "cachoeirinha",
                     "alvorada", "viamão", "esteio", "sapucaia do sul",
                     "são leopoldo", "novo hamburgo", "guaíba", "eldorado do sul"],
    "canoas": ["canoas", "porto alegre", "esteio", "sapucaia do sul",
               "gravataí", "cachoeirinha", "nova santa rita"],
    "sao paulo": ["são paulo", "guarulhos", "osasco", "santo andré",
                  "são bernardo do campo", "são caetano do sul", "diadema",
                  "mauá", "barueri", "taboão da serra"],
    "rio de janeiro": ["rio de janeiro", "niterói", "são gonçalo",
                       "duque de caxias", "nova iguaçu", "belford roxo"],
    "belo horizonte": ["belo horizonte", "contagem", "betim", "ribeirão das neves",
                       "santa luzia", "ibirité", "sabará"],
    "curitiba": ["curitiba", "são josé dos pinhais", "colombo", "pinhais",
                 "araucária", "fazenda rio grande", "campo largo"],
    "salvador": ["salvador", "lauro de freitas", "camaçari", "simões filho"],
    "recife": ["recife", "olinda", "jaboatão dos guararapes", "paulista",
               "camaragibe"],
    "fortaleza": ["fortaleza", "caucaia", "maracanaú", "maranguape"],
    "brasilia": ["brasília", "taguatinga", "ceilândia", "samambaia",
                 "águas claras", "gama", "planaltina"],
    "goiania": ["goiânia", "aparecida de goiânia", "senador canedo",
                "trindade", "goianira"],
    "manaus": ["manaus"],
    "belem": ["belém", "ananindeua", "marituba", "benevides"],
    "florianopolis": ["florianópolis", "são josé", "palhoça", "biguaçu"],
    "vitoria": ["vitória", "vila velha", "serra", "cariacica"],
}

PROXIMIDADES = {
    "cidade": "Somente a cidade escolhida",
    "vizinhas": "Cidade escolhida + cidades vizinhas (região metropolitana)",
    "estado": "Todo o estado",
    "qualquer": "Qualquer lugar (sem filtro de local no presencial)",
}


def _norm(texto):
    texto = unicodedata.normalize("NFKD", (texto or "").lower().strip())
    return "".join(c for c in texto if not unicodedata.combining(c))


def estado_canonico(valor):
    """'RS', 'rs' ou 'Rio Grande do Sul' -> 'rio grande do sul' (normalizado)."""
    v = _norm(valor)
    if v in ESTADOS:
        return _norm(ESTADOS[v])
    return v


def modalidade_da_vaga(vaga):
    m = _norm(vaga.get("modalidade", ""))
    if "remot" in m or "home" in m:
        return "remoto"
    if "hibrid" in m:
        return "hibrido"
    return "presencial"


def _bate_local(vaga, prefs, exigir_cidade):
    """Confere país/estado/cidade preenchidos contra a vaga.

    Vaga sem cidade/estado (comum no remoto) só é barrada se exigir_cidade.
    """
    pais = _norm(prefs.get("pais", ""))
    if pais and pais not in ("brasil", "brazil", "br"):
        # As fontes atuais são brasileiras; outro país não casa com nada
        return False
    estado_pref = estado_canonico(prefs.get("estado", ""))
    estado_vaga = estado_canonico(vaga.get("estado", ""))
    if estado_pref:
        if estado_vaga and estado_vaga != estado_pref:
            return False
        if not estado_vaga and exigir_cidade:
            return False
    cidade_pref = _norm(prefs.get("cidade", ""))
    cidade_vaga = _norm(vaga.get("cidade", ""))
    if cidade_pref:
        if cidade_vaga and cidade_vaga != cidade_pref:
            return False
        if not cidade_vaga and exigir_cidade:
            return False
    return True


def aceita(vaga, prefs):
    """prefs: modalidades (lista), pais, estado, cidade, proximidade.

    Retorna (True, None) ou (False, motivo).
    """
    # Vaga de alerta do LinkedIn sem local/modalidade legíveis no e-mail:
    # o alerta já foi criado com cargo+localidade pelo próprio usuário,
    # então não barrar por falta de dado (senão ela some da busca)
    if (str(vaga.get("fonte", "")).startswith("LinkedIn")
            and not _norm(vaga.get("modalidade", ""))
            and not _norm(vaga.get("cidade", ""))
            and not _norm(vaga.get("estado", ""))):
        return True, None
    modalidade = modalidade_da_vaga(vaga)
    aceitas = prefs.get("modalidades") or ["remoto", "hibrido", "presencial"]
    if modalidade not in aceitas:
        return False, f"modalidade {modalidade} não aceita"

    if modalidade == "remoto":
        # País/estado/cidade opcionais; vaga remota sem local passa
        if not _bate_local(vaga, prefs, exigir_cidade=False):
            return False, "local fora do filtro escolhido"
        return True, None

    # Híbrido e presencial: raio de proximidade a partir da cidade escolhida
    # (híbrido sem cidade informada passa, igual ao remoto)
    proximidade = prefs.get("proximidade") or "vizinhas"
    cidade_pref = _norm(prefs.get("cidade", ""))
    cidade_vaga = _norm(vaga.get("cidade", ""))
    if proximidade == "qualquer" or not cidade_pref:
        if not _bate_local(vaga, prefs, exigir_cidade=False):
            return False, "local fora do filtro escolhido"
        return True, None
    if modalidade == "hibrido" and not cidade_vaga:
        return True, None
    if proximidade == "cidade":
        if cidade_vaga != cidade_pref:
            return False, "fora da cidade escolhida"
        return True, None
    if proximidade == "estado":
        estado_pref = estado_canonico(prefs.get("estado", ""))
        estado_vaga = estado_canonico(vaga.get("estado", ""))
        if estado_pref and estado_vaga != estado_pref:
            return False, "fora do estado escolhido"
        return True, None
    # vizinhas
    vizinhas = [_norm(c) for c in VIZINHAS.get(cidade_pref, [cidade_pref])]
    if cidade_vaga in vizinhas:
        return True, None
    if cidade_pref not in VIZINHAS:
        # Cidade sem mapa de vizinhas: cai pro mesmo estado, se informado
        estado_pref = estado_canonico(prefs.get("estado", ""))
        estado_vaga = estado_canonico(vaga.get("estado", ""))
        if estado_pref and estado_vaga == estado_pref:
            return True, None
    return False, "fora das cidades próximas"
