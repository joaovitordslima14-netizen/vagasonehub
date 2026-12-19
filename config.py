# Configurações do app de vagas do João
# Edite as listas abaixo do seu jeito.

# Empresas na Gupy: é o subdomínio da página de vagas.
# Ex.: https://grupoiesa.gupy.io  ->  "grupoiesa"
EMPRESAS_GUPY = [
    "grupoiesa",
    "iphac",
    # adicione aqui as empresas que você mira, ex.:
    # "totvs", "senior", "dbserver", "ciandt",
]

# Seu perfil (baseado no currículo): skills e pesos
SKILLS = {
    "python": 3, "java": 2, "javascript": 3, "typescript": 3,
    "react": 3, "node": 3, "flask": 2, "api rest": 2, "rest": 1,
    "sql": 3, "postgresql": 2, "sql server": 2, "power bi": 3,
    "dax": 2, "etl": 2, "bigquery": 2, "excel": 1, "linux": 1,
    "intune": 1, "suporte": 1, "dados": 2, "dashboard": 2,
}

# Cargos/áreas de interesse (palavras no título)
CARGOS_INTERESSE = [
    "desenvolvedor", "desenvolvimento", "programador", "software",
    "dados", "data", "bi", "suporte", "analista de sistemas",
    "analista de ti", "assistente de ti", "técnico de ti",
    "administrativo",
]

# Termos que eliminam a vaga (nível incompatível)
CARGOS_EXCLUIR = [
    "sênior", "senior", " sr", "sr ", "sr/", "sr -", "especialista",
    "gerente", "coordenador", "arquiteto", "tech lead", "principal",
    " iii", " iv", "confidencial",
]

# Localidades aceitas para presencial/híbrido (remoto Brasil sempre entra)
CIDADES_ACEITAS = [
    "gravataí", "cachoeirinha", "alvorada", "viamão",
    "porto alegre", "canoas",
]

# Buscas para Adzuna/Jooble (quando tiver as chaves gratuitas)
BUSCAS = [
    "desenvolvedor", "desenvolvedor junior", "desenvolvedor full stack",
    "desenvolvedor python", "desenvolvedor java", "desenvolvedor react",
    "programador", "analista de sistemas", "analista de dados",
    "suporte de ti", "suporte tecnico", "assistente de ti",
    "analista de ti", "desenvolvedor de software",
]
LOCAL_BUSCA = "Porto Alegre"
