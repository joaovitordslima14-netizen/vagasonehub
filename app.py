"""App pessoal de vagas do João.

Uso:
  python app.py           -> sobe o site em http://localhost:5000
  python app.py coletar   -> coleta vagas (perfil padrão do config.py)
Requer: pip install flask pypdf

No site: crie sua conta, cadastre seus currículos (PDF/DOCX/TXT) e escolha
a preferência (currículo mais recente ou uma área). A busca usa as skills
extraídas dos currículos e indica qual enviar em cada vaga.
"""
import json
import os
import secrets
import sys
from functools import wraps

import config
import db
import locais
import matcher
import perfil as perfil_mod
from coletores import adzuna, gupy, jooble, linkedin_email

BASE = os.path.dirname(os.path.abspath(__file__))


def arquivo_vagas(usuario_id=None):
    nome = f"vagas_{usuario_id}.json" if usuario_id else "vagas.json"
    return os.path.join(BASE, "dados", nome)


def curriculos_do_usuario(usuario_id):
    linhas = db.todos(
        "SELECT id, usuario_id, nome, area, arquivo, texto, skills, criado_em "
        "FROM curriculos WHERE usuario_id=? ORDER BY id DESC", (usuario_id,))
    for l in linhas:
        l["skills"] = json.loads(l["skills"])
        l["criado_em"] = str(l["criado_em"])[:16]
    return linhas


def prefs_localizacao(usuario_id):
    u = db.um("SELECT modalidades, pais, estado, cidade, proximidade "
              "FROM usuarios WHERE id=?", (usuario_id,))
    if not u:
        return None
    return {"modalidades": [m for m in u["modalidades"].split(",") if m],
            "pais": u["pais"], "estado": u["estado"], "cidade": u["cidade"],
            "proximidade": u["proximidade"]}


def coletar(usuario_id=None, preferencia="recente"):
    perfil = None
    if usuario_id:
        perfil = perfil_mod.montar_perfil(
            curriculos_do_usuario(usuario_id), preferencia,
            localizacao=prefs_localizacao(usuario_id))
    todas = []
    for termo in config.BUSCAS:
        print(f"Buscando '{termo}'...")
        todas += gupy.buscar(termo)
        todas += adzuna.buscar(termo, config.LOCAL_BUSCA)
        todas += jooble.buscar(termo, config.LOCAL_BUSCA)
    todas += linkedin_email.buscar()
    if usuario_id:
        db.iniciar()
        linha = db.um("SELECT vagas FROM alertas_linkedin WHERE usuario_id=?",
                      (usuario_id,))
        if linha:
            todas += json.loads(linha["vagas"])
    print(f"Coletadas: {len(todas)} vagas brutas")
    filtradas = matcher.processar(todas, perfil)
    print(f"Após filtros/dedupe: {len(filtradas)} vagas")
    if usuario_id:
        db.iniciar()
        dados = json.dumps(filtradas, ensure_ascii=False)
        if db.um("SELECT usuario_id FROM vagas_cache WHERE usuario_id=?",
                 (usuario_id,)):
            db.executar("UPDATE vagas_cache SET dados=? WHERE usuario_id=?",
                        (dados, usuario_id))
        else:
            db.executar("INSERT INTO vagas_cache (usuario_id, dados) "
                        "VALUES (?, ?)", (usuario_id, dados))
    else:
        destino = arquivo_vagas()
        os.makedirs(os.path.dirname(destino), exist_ok=True)
        with open(destino, "w", encoding="utf-8") as f:
            json.dump(filtradas, f, ensure_ascii=False, indent=2)
    return filtradas


def _chave_secreta():
    if os.environ.get("SECRET_KEY"):
        return os.environ["SECRET_KEY"]
    caminho = os.path.join(BASE, "dados", ".secret")
    if os.path.exists(caminho):
        return open(caminho).read().strip()
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    chave = secrets.token_hex(32)
    with open(caminho, "w") as f:
        f.write(chave)
    return chave


def criar_app():
    from flask import (Flask, abort, flash, redirect, render_template_string,
                       request, send_file, session, url_for)
    from werkzeug.security import check_password_hash, generate_password_hash
    from werkzeug.utils import secure_filename

    db.iniciar()
    app = Flask(__name__)
    app.secret_key = _chave_secreta()
    app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024  # 10 MB por currículo

    CSS = """<!doctype html><html lang="pt-BR"><head><meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>VagasOneHub</title><link rel="manifest" href="/static/manifest.webmanifest">
    <meta name="theme-color" content="#0f2027">
    <link rel="icon" href="/static/icone-192.png">
    <link rel="apple-touch-icon" href="/static/icone-192.png">
    <script>if('serviceWorker' in navigator){navigator.serviceWorker.register('/sw.js')}</script><style>
    *{box-sizing:border-box}
    body{font-family:'Segoe UI',system-ui,-apple-system,sans-serif;margin:0;
      background:#eef4f6;color:#1d333d}
    header{background:linear-gradient(135deg,#0f2027 0%,#203a43 45%,#2c5364 100%);
      padding:1rem 1.2rem;box-shadow:0 4px 18px rgba(15,32,39,.35);
      position:sticky;top:0;z-index:10}
    header .dentro{max-width:900px;margin:0 auto;display:flex;align-items:center;
      gap:1.2rem;flex-wrap:wrap}
    .marca{display:flex;align-items:center;gap:.6rem;color:#fff;font-weight:800;
      font-size:1.25rem;text-decoration:none;letter-spacing:-.4px}
    .marca span{color:#2ee6b8}
    .marca .icone{display:inline-flex;align-items:center;justify-content:center;
      width:38px;height:38px;border-radius:11px;font-size:19px;
      background:linear-gradient(135deg,#00c896,#2979ff);
      box-shadow:0 6px 16px rgba(0,200,150,.45)}
    nav{margin-left:auto;display:flex;gap:.4rem;flex-wrap:wrap}
    nav a{color:#d7e6ec;text-decoration:none;font-weight:600;font-size:.95rem;
      padding:.5rem .9rem;border-radius:999px;transition:background .2s,color .2s}
    nav a:hover{background:rgba(255,255,255,.14);color:#fff}
    main{max-width:900px;margin:2rem auto;padding:0 1rem 3rem}
    h1{font-size:1.7rem;letter-spacing:-.5px;color:#14323f;margin:.2rem 0 1.2rem}
    h3{color:#14323f;margin:.2rem 0 .8rem}
    .vaga,.cartao{background:#fff;border-radius:16px;padding:1.2rem 1.3rem;
      margin:.9rem 0;box-shadow:0 4px 18px rgba(20,50,63,.08);
      border:1px solid #e2edf1;transition:transform .15s,box-shadow .15s}
    .vaga:hover{transform:translateY(-2px);box-shadow:0 10px 26px rgba(20,50,63,.14)}
    .score{display:inline-block;background:linear-gradient(135deg,#00c896,#00a67e);
      color:#fff;border-radius:999px;padding:.15rem .65rem;font-weight:800;
      font-size:.85rem;margin-right:.4rem}
    small{color:#6b7c85}
    .vaga a{color:#00a67e;font-weight:700;text-decoration:none}
    .vaga a:hover{text-decoration:underline}
    input,select{padding:.75rem .9rem;margin:.35rem 0;width:100%;
      border:1.5px solid #d7e1e6;border-radius:12px;font-size:.97rem;
      background:#f7fafb;transition:border-color .2s,box-shadow .2s}
    input:focus,select:focus{outline:none;border-color:#00c896;background:#fff;
      box-shadow:0 0 0 4px rgba(0,200,150,.16)}
    button{padding:.8rem 1.2rem;margin:.5rem 0;width:100%;border:0;border-radius:12px;
      font-size:.98rem;font-weight:700;color:#fff;cursor:pointer;
      background:linear-gradient(135deg,#00c896,#00a67e);
      box-shadow:0 8px 20px rgba(0,166,126,.3);transition:transform .15s}
    button:hover{transform:translateY(-1px)}
    .erro{background:#fdecec;color:#b3261e;border:1px solid #f5c6c2;border-radius:12px;
      padding:.75rem 1rem}
    .ok{background:#e6f8f2;color:#047857;border:1px solid #a7e8d3;border-radius:12px;
      padding:.75rem 1rem}
    label{font-size:.95rem}
    @media(max-width:560px){nav{margin-left:0}}
    </style></head><body>"""

    TOPO = """<header><div class="dentro">
    <a class="marca" href="/"><img src="/static/icone.svg" alt=""
      style="width:42px;height:42px;border-radius:11px;object-fit:cover">Vagas<span>OneHub</span></a>
    <nav><a href="/">Vagas</a><a href="/curriculos">Meus currículos</a>
    <a href="/sair">Sair ({{ nome }})</a></nav></div></header><main>"""

    AUTH = """<!doctype html><html lang="pt-BR"><head><meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>{{ titulo }} · VagasOneHub</title><link rel="manifest" href="/static/manifest.webmanifest">
    <meta name="theme-color" content="#0f2027">
    <link rel="icon" href="/static/icone-192.png">
    <link rel="apple-touch-icon" href="/static/icone-192.png">
    <script>if('serviceWorker' in navigator){navigator.serviceWorker.register('/sw.js')}</script><style>
    *{box-sizing:border-box;margin:0;padding:0}
    body{font-family:'Segoe UI',system-ui,-apple-system,sans-serif;min-height:100vh;
      display:flex;align-items:center;justify-content:center;padding:1rem;
      background:linear-gradient(135deg,#0f2027 0%,#203a43 45%,#2c5364 100%)}
    .brilho{position:fixed;border-radius:50%;filter:blur(90px);opacity:.45;pointer-events:none}
    .b1{width:420px;height:420px;background:#00c896;top:-140px;left:-120px}
    .b2{width:360px;height:360px;background:#2979ff;bottom:-140px;right:-100px}
    .cartao{position:relative;width:100%;max-width:400px;background:rgba(255,255,255,.97);
      border-radius:20px;padding:2.4rem 2.2rem 2rem;
      box-shadow:0 24px 60px rgba(0,0,0,.45);animation:subir .5s ease}
    @keyframes subir{from{opacity:0;transform:translateY(18px)}to{opacity:1;transform:none}}
    .logo{text-align:center;margin-bottom:.4rem}
    .logo .icone{display:inline-flex;align-items:center;justify-content:center;
      width:62px;height:62px;border-radius:18px;font-size:30px;color:#fff;
      background:linear-gradient(135deg,#00c896,#2979ff);
      box-shadow:0 10px 24px rgba(0,200,150,.4)}
    .logo h1{font-size:1.65rem;color:#14323f;margin-top:.7rem;letter-spacing:-.5px}
    .logo h1 span{color:#00a67e}
    .logo p{color:#6b7c85;font-size:.92rem;margin-top:.25rem}
    form{margin-top:1.6rem}
    label{display:block;font-size:.82rem;font-weight:600;color:#33505c;margin:.9rem 0 .35rem}
    input{width:100%;padding:.8rem .95rem;border:1.5px solid #d7e1e6;border-radius:12px;
      font-size:.98rem;background:#f7fafb;transition:border-color .2s,box-shadow .2s}
    input:focus{outline:none;border-color:#00c896;background:#fff;
      box-shadow:0 0 0 4px rgba(0,200,150,.16)}
    button{width:100%;margin-top:1.4rem;padding:.85rem;border:0;border-radius:12px;
      font-size:1rem;font-weight:700;color:#fff;cursor:pointer;
      background:linear-gradient(135deg,#00c896,#00a67e);
      box-shadow:0 10px 22px rgba(0,166,126,.35);transition:transform .15s,box-shadow .15s}
    button:hover{transform:translateY(-1px);box-shadow:0 14px 26px rgba(0,166,126,.42)}
    button:active{transform:none}
    .erro{background:#fdecec;color:#b3261e;border:1px solid #f5c6c2;border-radius:12px;
      padding:.7rem .9rem;font-size:.9rem;margin-top:1.2rem;text-align:center}
    .troca{text-align:center;color:#6b7c85;font-size:.92rem;margin-top:1.4rem}
    .troca a{color:#00a67e;font-weight:700;text-decoration:none}
    .troca a:hover{text-decoration:underline}
    .rodape{text-align:center;color:#9db4bd;font-size:.78rem;margin-top:1.6rem}
    </style></head><body><div class="brilho b1"></div><div class="brilho b2"></div>
    <main class="cartao"><div class="logo">
    <img src="/static/logo.svg" alt="VagasOneHub"
         style="width:300px;max-width:100%">
    <p>{{ subtitulo }}</p></div>
    {% if erro %}<p class="erro">{{ erro }}</p>{% endif %}
    <form method="post">{{ campos|safe }}
    <button type="submit">{{ botao }}</button></form>
    <p class="troca">{{ troca|safe }}</p>
    <p class="rodape">Suas vagas, seus currículos, num lugar só.</p>
    </main></body></html>"""

    def pagina_auth(titulo, subtitulo, campos, botao, troca, erro=None):
        return render_template_string(
            AUTH, titulo=titulo, subtitulo=subtitulo, campos=campos,
            botao=botao, troca=troca, erro=erro)


    def login_obrigatorio(f):
        @wraps(f)
        def interno(*a, **kw):
            if "usuario_id" not in session:
                return redirect(url_for("login"))
            return f(*a, **kw)
        return interno

    @app.route("/static/logo.jpg")
    def logo():
        return app.send_static_file("logo.svg")

    @app.route("/static/icone-<int:tamanho>.png")
    def icone(tamanho):
        import base64, logo_dados
        return app.response_class(base64.b64decode(logo_dados.ICONE),
                                  mimetype="image/png")

    @app.route("/sw.js")
    def service_worker():
        resp = app.send_static_file("sw.js")
        resp.headers["Service-Worker-Allowed"] = "/"
        resp.headers["Cache-Control"] = "no-cache"
        return resp

    @app.route("/registrar", methods=["GET", "POST"])
    def registrar():
        erro = None
        if request.method == "POST":
            nome = request.form["nome"].strip()
            email = request.form["email"].strip().lower()
            senha = request.form["senha"]
            if len(senha) < 6:
                erro = "A senha precisa de pelo menos 6 caracteres."
            else:
                try:
                    session["usuario_id"] = db.executar(
                        "INSERT INTO usuarios (nome, email, senha_hash) "
                        "VALUES (?, ?, ?)",
                        (nome, email, generate_password_hash(senha)))
                    session["nome"] = nome
                    return redirect(url_for("curriculos"))
                except Exception:
                    erro = "Esse e-mail já tem conta. Faça login."
        return pagina_auth(
            "Criar conta", "Crie sua conta e cadastre seus currículos",
            """<label for=nome>Nome</label>
            <input id=nome name=nome placeholder="Seu nome" required autofocus>
            <label for=email>E-mail</label>
            <input id=email name=email type=email placeholder="voce@email.com" required>
            <label for=senha>Senha</label>
            <input id=senha name=senha type=password
                   placeholder="Pelo menos 6 caracteres" required>""",
            "Criar conta",
            'Já tem conta? <a href="/login">Entrar</a>', erro)

    @app.route("/login", methods=["GET", "POST"])
    def login():
        erro = None
        if request.method == "POST":
            email = request.form["email"].strip().lower()
            u = db.um("SELECT * FROM usuarios WHERE email=?", (email,))
            if u and check_password_hash(u["senha_hash"], request.form["senha"]):
                session["usuario_id"] = u["id"]
                session["nome"] = u["nome"]
                return redirect(url_for("index"))
            erro = "E-mail ou senha incorretos."
        return pagina_auth(
            "Entrar", "Que bom te ver de novo 👋",
            """<label for=email>E-mail</label>
            <input id=email name=email type=email placeholder="voce@email.com"
                   required autofocus>
            <label for=senha>Senha</label>
            <input id=senha name=senha type=password placeholder="Sua senha" required>""",
            "Entrar",
            'Primeira vez aqui? <a href="/registrar">Criar conta</a>', erro)

    @app.route("/sair")
    def sair():
        session.clear()
        return redirect(url_for("login"))

    @app.route("/curriculos", methods=["GET", "POST"])
    @login_obrigatorio
    def curriculos():
        uid = session["usuario_id"]
        if request.method == "POST":
            if "salvar_local" in request.form:
                modalidades = ",".join(request.form.getlist("modalidades"))
                if not modalidades:
                    flash("Escolha pelo menos uma modalidade.", "erro")
                    return redirect(url_for("curriculos"))
                db.executar(
                    "UPDATE usuarios SET modalidades=?, pais=?, estado=?, "
                    "cidade=?, proximidade=? WHERE id=?",
                    (modalidades, request.form.get("pais", "").strip(),
                     request.form.get("estado", "").strip(),
                     request.form.get("cidade", "").strip(),
                     request.form.get("proximidade", "vizinhas"), uid))
                flash("Localização salva. Rode uma nova busca pra aplicar.", "ok")
                return redirect(url_for("curriculos"))
            if "preferencia" in request.form:
                db.executar("UPDATE usuarios SET preferencia=? WHERE id=?",
                            (request.form["preferencia"], uid))
                flash("Preferência salva. Rode uma nova busca pra aplicar.", "ok")
                return redirect(url_for("curriculos"))
            arq = request.files.get("curriculo")
            nome = request.form.get("nome", "").strip()
            area = request.form.get("area", "auto")
            if not arq or not arq.filename:
                flash("Escolha um arquivo PDF, DOCX ou TXT.", "erro")
                return redirect(url_for("curriculos"))
            conteudo = arq.read()
            try:
                texto = perfil_mod.extrair_texto(arq.filename, conteudo)
            except Exception as e:
                flash(f"Não consegui ler o arquivo: {e}", "erro")
                return redirect(url_for("curriculos"))
            nome = nome or os.path.splitext(arq.filename)[0]
            if area == "auto":
                area = perfil_mod.detectar_area(texto, nome)
            skills = perfil_mod.detectar_skills(texto)
            db.executar(
                "INSERT INTO curriculos (usuario_id, nome, area, arquivo, "
                "conteudo, texto, skills) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (uid, nome, area, secure_filename(arq.filename), conteudo,
                 texto, perfil_mod.skills_json(skills)))
            flash(f"Currículo '{nome}' cadastrado "
                  f"({perfil_mod.ROTULOS_AREA[area]}; "
                  f"{len(skills)} skills detectadas).", "ok")
            return redirect(url_for("curriculos"))

        u = db.um("SELECT * FROM usuarios WHERE id=?", (uid,))
        cvs = curriculos_do_usuario(uid)
        sugestao = ("", "")
        if cvs:
            sugestao = perfil_mod.detectar_local(cvs[0]["texto"])
        opcoes = ["recente", "desenvolvimento", "dados", "suporte",
                  "administrativo"]
        return render_template_string(
            CSS + TOPO + """
            <h1>Meus currículos</h1>
            {% for cat, msg in get_flashed_messages(with_categories=true) %}
            <p class="{{cat}}">{{msg}}</p>{% endfor %}
            {% for c in cvs %}<div class=cartao>
              <strong>{{c.nome}}</strong>
              <small>· {{rotulos[c.area]}} · cadastrado em {{c.criado_em}}</small><br>
              <small>Skills: {{c.skills|join(', ') or 'nenhuma detectada'}}</small><br>
              <details style="margin-top:.6rem">
                <summary style="cursor:pointer;color:#00a67e;font-weight:700">
                  ✏️ Editar informações</summary>
                <form method=post action="/curriculos/{{c.id}}/editar">
                  <label>Nome do currículo</label>
                  <input name=nome value="{{c.nome}}" required>
                  <label>Área</label>
                  <select name=area>
                    {% for a in areas %}
                    <option value="{{a}}"
                      {% if a==c.area %}selected{% endif %}>{{rotulos[a]}}</option>
                    {% endfor %}</select>
                  <button>Salvar alterações</button>
                </form></details>
              <a href="/curriculos/{{c.id}}/baixar">Baixar</a> ·
              <form method=post action="/curriculos/{{c.id}}/excluir"
                    style="display:inline">
                <button style="width:auto;background:#c00">Excluir</button>
              </form></div>
            {% else %}<p>Nenhum currículo ainda. Cadastre o primeiro abaixo.</p>
            {% endfor %}
            <div class=cartao><h3>Cadastrar currículo</h3>
            <form method=post enctype=multipart/form-data>
              <input name=nome placeholder="Nome (ex.: Desenvolvedor, Dados, Suporte)">
              <select name=area>
                <option value=auto>Área: detectar automaticamente</option>
                {% for a in areas %}<option value="{{a}}">{{rotulos[a]}}</option>
                {% endfor %}</select>
              <input name=curriculo type=file accept=".pdf,.docx,.txt" required>
              <button>Cadastrar</button></form></div>
            <div class=cartao><h3>Alertas do LinkedIn</h3>
            <p><small>Crie alertas de vaga no LinkedIn (busca de vagas →
            "Criar alerta") e, quando o e-mail chegar, salve ele como
            arquivo (.eml) e envie aqui. As vagas do LinkedIn entram na
            busca junto com as da Gupy, sem scraping e sem risco pra sua
            conta.</small></p>
            <form method=post action="/alertas-linkedin"
                  enctype=multipart/form-data>
              <input name=alerta type=file accept=".eml,.html,.htm,.txt" required>
              <button>Importar alerta do LinkedIn</button></form></div>
            <div class=cartao><h3>Preferência da busca</h3>
            <form method=post>
              <select name=preferencia>
              {% for o in opcoes %}
                <option value="{{o}}" {% if o==pref %}selected{% endif %}>
                  {% if o=='recente' %}Dar preferência ao currículo mais recente
                  {% else %}Dar preferência à área: {{rotulos[o]}}{% endif %}
                </option>{% endfor %}</select>
              <button>Salvar preferência</button></form></div>
            <div class=cartao><h3>Modalidade e localização</h3>
            <p><small>Marque as modalidades que você aceita. País, estado e
            cidade são opcionais — preencha só o que quiser filtrar, em
            qualquer combinação (só país, só estado, estado + cidade...).
            Campo vazio = sem filtro. No presencial, a proximidade define o
            raio a partir da cidade escolhida.
            {% if sugestao[0] or sugestao[1] %}<br>Detectado no seu currículo
            mais recente: <strong>{{ sugestao[0] }}{% if sugestao[1] %} /
            {{ sugestao[1] }}{% endif %}</strong> — confira e salve se estiver
            certo.{% endif %}</small></p>
            <form method=post>
              <input type=hidden name=salvar_local value=1>
              <label><input type=checkbox name=modalidades value=remoto
                style="width:auto" {% if 'remoto' in mods %}checked{% endif %}>
                Remoto</label>
              <label><input type=checkbox name=modalidades value=hibrido
                style="width:auto" {% if 'hibrido' in mods %}checked{% endif %}>
                Híbrido</label>
              <label><input type=checkbox name=modalidades value=presencial
                style="width:auto" {% if 'presencial' in mods %}checked{% endif %}>
                Presencial</label>
              <input name=pais placeholder="País (opcional)"
                     value="{{ u['pais'] }}">
              <input name=estado placeholder="Estado (opcional, ex.: RS ou Rio Grande do Sul)"
                     value="{{ u['estado'] or sugestao[1] }}">
              <input name=cidade placeholder="Cidade (opcional, ex.: Gravataí)"
                     value="{{ u['cidade'] or sugestao[0] }}">
              <label><small>Proximidade no presencial:</small></label>
              <select name=proximidade>
              {% for chave, rotulo in proximidades.items() %}
                <option value="{{chave}}"
                  {% if chave==u['proximidade'] %}selected{% endif %}>
                  {{rotulo}}</option>{% endfor %}</select>
              <button>Salvar localização</button></form></div></main></body></html>""",
            nome=session["nome"], cvs=cvs,
            rotulos=perfil_mod.ROTULOS_AREA, pref=u["preferencia"],
            opcoes=opcoes, areas=opcoes[1:], u=u, sugestao=sugestao,
            mods=u["modalidades"].split(","),
            proximidades=locais.PROXIMIDADES)

    @app.route("/curriculos/<int:cid>/baixar")
    @login_obrigatorio
    def baixar(cid):
        c = db.um("SELECT arquivo, conteudo FROM curriculos "
                  "WHERE id=? AND usuario_id=?",
                  (cid, session["usuario_id"]))
        if not c or not c["conteudo"]:
            abort(404)
        import io
        return send_file(io.BytesIO(bytes(c["conteudo"])),
                         as_attachment=True, download_name=c["arquivo"])

    @app.route("/curriculos/<int:cid>/editar", methods=["POST"])
    @login_obrigatorio
    def editar_curriculo(cid):
        nome = request.form.get("nome", "").strip()
        area = request.form.get("area", "geral")
        if area not in perfil_mod.ROTULOS_AREA:
            area = "geral"
        if nome:
            db.executar(
                "UPDATE curriculos SET nome=?, area=? "
                "WHERE id=? AND usuario_id=?",
                (nome, area, cid, session["usuario_id"]))
            flash(f"Currículo atualizado para '{nome}' "
                  f"({perfil_mod.ROTULOS_AREA[area]}).", "ok")
        return redirect(url_for("curriculos"))

    @app.route("/curriculos/<int:cid>/excluir", methods=["POST"])
    @login_obrigatorio
    def excluir(cid):
        db.executar("DELETE FROM curriculos WHERE id=? AND usuario_id=?",
                    (cid, session["usuario_id"]))
        return redirect(url_for("curriculos"))

    @app.route("/alertas-linkedin", methods=["POST"])
    @login_obrigatorio
    def alertas_linkedin():
        uid = session["usuario_id"]
        arq = request.files.get("alerta")
        if not arq or not arq.filename:
            flash("Escolha o arquivo do e-mail de alerta (.eml ou .html).",
                  "erro")
            return redirect(url_for("curriculos"))
        # Bytes crus: o .eml do Gmail é MIME codificado (QP/base64) e o
        # extrator decodifica; decodificar como texto aqui quebraria isso
        novas = linkedin_email.extrair(arq.read())
        if not novas:
            flash("Não achei vagas nesse arquivo. Confere se é o e-mail "
                  "de alerta de vagas do LinkedIn.", "erro")
            return redirect(url_for("curriculos"))
        atuais = []
        linha = db.um("SELECT vagas FROM alertas_linkedin WHERE usuario_id=?",
                      (uid,))
        if linha:
            atuais = json.loads(linha["vagas"])
        links = {v["link"] for v in atuais}
        adicionadas = [v for v in novas if v["link"] not in links]
        todas = (atuais + adicionadas)[-300:]
        dados = json.dumps(todas, ensure_ascii=False)
        if linha:
            db.executar("UPDATE alertas_linkedin SET vagas=? "
                        "WHERE usuario_id=?", (dados, uid))
        else:
            db.executar("INSERT INTO alertas_linkedin (usuario_id, vagas) "
                        "VALUES (?, ?)", (uid, dados))
        flash(f"Alerta do LinkedIn importado: {len(adicionadas)} vaga(s) "
              "nova(s). Elas entram na próxima busca.", "ok")
        return redirect(url_for("curriculos"))

    @app.route("/coletar", methods=["POST"])
    @login_obrigatorio
    def coletar_web():
        uid = session["usuario_id"]
        u = db.um("SELECT preferencia FROM usuarios WHERE id=?", (uid,))
        try:
            vagas = coletar(uid, u["preferencia"])
            flash(f"Busca concluída: {len(vagas)} vagas pra ti.", "ok")
        except Exception as e:
            import traceback
            traceback.print_exc()
            flash(f"A busca falhou ({type(e).__name__}). Tenta de novo "
                  "em alguns instantes.", "erro")
        return redirect(url_for("index"))

    @app.route("/")
    @login_obrigatorio
    def index():
        uid = session["usuario_id"]
        cvs = curriculos_do_usuario(uid)
        vagas = []
        cache = db.um("SELECT dados FROM vagas_cache WHERE usuario_id=?",
                      (uid,))
        if cache:
            vagas = json.loads(cache["dados"])
        return render_template_string(
            CSS + TOPO + """
            <h1>Vagas pra ti ({{ vagas|length }})</h1>
            {% for cat, msg in get_flashed_messages(with_categories=true) %}
            <p class="{{cat}}">{{msg}}</p>{% endfor %}
            {% if not cvs %}<p class=erro>Cadastre um currículo em
            <a href="/curriculos">Meus currículos</a> pra busca usar teu perfil.</p>
            {% endif %}
            <form method=post action="/coletar">
              <button>Buscar vagas agora (demora ~1 minuto)</button></form>
            {% for v in vagas %}<div class=vaga>
              <span class=score>{{ v.score }}</span>
              <strong>{{ v.titulo }}</strong> — {{ v.empresa }}<br>
              <small>{{ v.fonte }} · {{ v.modalidade }} {{ v.cidade }}/{{ v.estado }}
              · combina: {{ v.motivos|join(', ') }}</small><br>
              {% if v.curriculo_sugerido %}
              <small>Enviar o currículo: <strong>{{ v.curriculo_sugerido }}
              </strong></small><br>{% endif %}
              <a href="{{ v.link }}" target="_blank">Abrir vaga e candidatar</a>
            </div>{% else %}<p>Nenhuma vaga ainda. Clique em buscar.</p>
            {% endfor %}</main></body></html>""",
            nome=session["nome"], vagas=vagas, cvs=cvs)

    return app


# Instância pro gunicorn (Render): gunicorn app:app
app = criar_app()

if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "coletar":
        coletar()
    else:
        app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)),
                debug=not os.environ.get("PORT"))
