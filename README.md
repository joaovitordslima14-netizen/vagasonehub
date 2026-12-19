# VagasOneHub

App pessoal que reúne vagas da **Gupy** (portal público), **Adzuna** e
**Jooble** (APIs oficiais gratuitas) e **LinkedIn via alertas de e-mail**
(sem scraping, sem risco pra conta). Filtra por área, nível e
cidade/modalidade, remove duplicadas e rankeia contra as skills dos
currículos cadastrados. Cada vaga mostra o link direto pra candidatura
na fonte e qual currículo enviar.

## Funcionalidades

- **Login e cadastro** — conta com e-mail e senha (hash), dados em SQLite local
- **Currículos** — cadastre vários (PDF, DOCX ou TXT); o app extrai o texto,
  detecta as skills e a área de cada um automaticamente
- **Preferência de busca** — dar preferência ao currículo mais recente ou a
  uma área (desenvolvimento, dados, suporte, administrativo); a preferência
  pesa no ranking e cada vaga indica o currículo sugerido
- **Modalidade e localização** — escolha as modalidades aceitas (remoto,
  híbrido, presencial) e, opcionalmente, país, estado e/ou cidade em
  qualquer combinação; no híbrido/presencial, um raio de proximidade
  (só a cidade, cidades vizinhas, o estado ou qualquer lugar) a partir da
  cidade escolhida. A cidade/estado podem ser detectados do currículo
- **Filtros** — exclui vagas sênior/SR, que exigem graduação completa
  (salvo se aceitam quem está cursando), antigas demais, de empresa
  confidencial e presenciais fora das cidades aceitas

## Como rodar

```bash
pip install -r requirements.txt
python app.py           # abre http://localhost:5000
python app.py coletar   # coleta pelo terminal (perfil do config.py)
```

Na primeira vez: crie sua conta, cadastre seus currículos em
**Meus currículos**, escolha a preferência e clique em **Buscar vagas agora**.

## Chaves gratuitas (opcional, mas recomendado)

- **Adzuna**: cadastre em https://developer.adzuna.com e defina as variáveis
  de ambiente `ADZUNA_APP_ID` e `ADZUNA_APP_KEY`.
- **Jooble**: peça a chave em https://jooble.org/api/about e defina `JOOBLE_API_KEY`.
- Sem as chaves, esses coletores são pulados e o app roda só com Gupy + LinkedIn.

## LinkedIn sem scraping

1. No LinkedIn, busque o cargo, filtre localidade e ative **alerta de vaga**
   com envio diário por e-mail. Crie um alerta por cargo de interesse.
2. Salve os e-mails de alerta (.eml ou .html) na pasta `dados/alertas/`.
3. Rode a busca — os links dos alertas entram no ranking.

## Personalizar

Em `config.py`: cargos de interesse, termos que excluem (sênior, gerente...),
cidades aceitas e termos de busca. O catálogo de skills reconhecidas nos
currículos fica em `perfil.py`.

## Banco de dados e persistência

- **Local**: SQLite em `dados/app.db`.
- **Produção (Render)**: Postgres do próprio Render, declarado no
  `render.yaml` e ligado pela variável `DATABASE_URL`. Contas, currículos
  (arquivo guardado no banco), preferências e vagas coletadas sobrevivem a
  reinícios e deploys. Atenção: o Postgres gratuito do Render expira em
  30 dias; depois disso é preciso migrar ou assinar um plano.
- Nada pessoal vai pro repositório: `dados/` é ignorada pelo Git.
