from flask import Flask, render_template_string, request, redirect, url_for, session, flash, Response
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
import os, sys, urllib.parse, threading, webbrowser

# --- CONFIGURAÇÃO DE DIRETÓRIO ---
if getattr(sys, 'frozen', False):
    base_dir = os.path.dirname(sys.executable)
else:
    base_dir = os.path.abspath(os.path.dirname(__file__))

app = Flask(__name__)
app.secret_key = 'trt_v4_ultimate_pro'

# Banco de Dados
db_path = os.path.join(base_dir, 'crm.db')
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + db_path
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)

# --- MODELOS ---
class Customer(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(100), nullable=False)
    empresa = db.Column(db.String(100))
    doc = db.Column(db.String(20))
    email = db.Column(db.String(100))
    telefone = db.Column(db.String(20))
    status = db.Column(db.String(50))
    valor = db.Column(db.Float, default=0.0)
    end = db.Column(db.String(200))
    obs = db.Column(db.Text)
    historico = db.Column(db.Text)
    prioridade = db.Column(db.String(20), default='Média')
    prox_contato = db.Column(db.String(20))
    data_cadastro = db.Column(db.String(20))

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True)
    password = db.Column(db.String(50))

with app.app_context():
    db.create_all()

# --- FILTROS PERSONALIZADOS PARA O WHATSAPP ---
@app.template_filter('urlencode')
def urlencode_filter(s):
    if type(s) == 'Markup': s = s.unescape()
    return urllib.parse.quote(s.encode('utf8')) if s else ''

# --- HTML ESTRUTURAL BLINDADO ---
HTML_HEAD = """
<!DOCTYPE html>
<html lang="pt-br">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>TRT CRM PRO - Versão 4.0 Ultimate</title>
    <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet">
    <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css">
    <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
    <style>
        :root { --main: #1a237e; --neon: #00ff00; }
        body { background: #f4f7f6; font-family: 'Segoe UI', sans-serif; padding-bottom: 80px; }
        .navbar { background: var(--main); border-bottom: 3px solid var(--neon); }
        .card-dash { border: none; border-radius: 12px; color: white; box-shadow: 0 4px 10px rgba(0,0,0,0.1); }
        .bg-faturamento { background: linear-gradient(45deg, #2e7d32, #66bb6a); }
        .bg-negociacao { background: linear-gradient(45deg, #f57c00, #ffb74d); }
        .bg-clientes { background: linear-gradient(45deg, #1565c0, #42a5f5); }
        .trt-footer { position: fixed; bottom: 0; width: 100%; background: #000; color: var(--neon); padding: 8px 0; border-top: 1px solid var(--neon); z-index: 1050; overflow: hidden; }
        .marquee { display: inline-block; animation: scroll 30s linear infinite; font-weight: 500; font-size: 0.85rem; }
        @keyframes scroll { from { transform: translateX(100%); } to { transform: translateX(-100%); } }
        .table-box { background: white; border-radius: 12px; box-shadow: 0 5px 20px rgba(0,0,0,0.05); }
        .alerta-retorno { animation: piscar 2s infinite; }
        @keyframes piscar { 0% { opacity: 1; } 50% { opacity: 0.5; } 100% { opacity: 1; } }
        @media print { .no-print, .trt-footer, .navbar { display: none !important; } }
    </style>
</head>
"""

LOGIN_HTML = HTML_HEAD + """
<body class="d-flex align-items-center justify-content-center" style="height: 100vh; background: var(--main);">
    <div class="card p-5 text-center shadow-lg" style="width: 400px; border-radius: 20px;">
        <h3 class="fw-bold text-primary mb-2">TRT INFORMÁTICA</h3>
        <span class="badge bg-dark mb-4">VERSÃO 4.0 ULTIMATE</span>
        {% with msgs = get_flashed_messages() %}{% for m in msgs %}<div class="alert alert-info p-2 small">{{m}}</div>{% endfor %}{% endwith %}
        <form method="POST" action="/login">
            <input type="text" name="username" class="form-control mb-3" placeholder="Usuário" value="{{ultimo}}" required>
            <input type="password" name="password" class="form-control mb-4" placeholder="Senha" required>
            <button type="submit" class="btn btn-primary w-100 fw-bold py-2">ACESSAR PAINEL</button>
        </form>
        <hr><a href="/registrar" class="btn btn-outline-success btn-sm w-100 fw-bold">NOVO ACESSO</a>
    </div>
</body></html>
"""

REG_HTML = HTML_HEAD + """
<body class="d-flex align-items-center justify-content-center" style="height: 100vh; background: var(--main);">
    <div class="card p-5 text-center shadow-lg" style="width: 400px; border-radius: 20px;">
        <h4 class="fw-bold mb-4 text-primary">CADASTRAR EQUIPE</h4>
        <form method="POST" action="/registrar">
            <input type="text" name="username" class="form-control mb-3" placeholder="Usuário" required>
            <input type="password" name="password" class="form-control mb-4" placeholder="Senha" required>
            <button type="submit" class="btn btn-success w-100 fw-bold py-2">CADASTRAR</button>
        </form>
        <a href="/login" class="small mt-4 d-block text-muted text-decoration-none">Voltar ao Login</a>
    </div>
</body></html>
"""

INDEX_HTML = HTML_HEAD + """
<body>
<nav class="navbar navbar-dark py-2 shadow-sm no-print">
    <div class="container d-flex justify-content-between align-items-center">
        <span class="navbar-brand fw-bold"><i class="fas fa-microchip text-info"></i> TRT CRM PRO <small class="ms-2 opacity-50" style="font-size: 0.7rem;">Versão 4.0 Ultimate</small></span>
        <div class="text-white small d-flex align-items-center">
            <span class="me-3"><i class="fas fa-clock text-warning"></i> Sessão: {{ tempo }}</span>
            <span class="me-3"><i class="fas fa-user-circle text-neon"></i> {{ session['uname'] }}</span>
            <a href="/logout" class="btn btn-danger btn-sm fw-bold shadow-sm">SAIR & BACKUP</a>
        </div>
    </div>
</nav>

<div class="container mt-4">
    {% if alertas > 0 %}
    <div class="alert alert-danger shadow-sm alerta-retorno fw-bold no-print">
        <i class="fas fa-exclamation-triangle"></i> ATENÇÃO: Você tem {{ alertas }} cliente(s) agendado(s) para contato HOJE! Verifique a coluna "AGENDA".
    </div>
    {% endif %}

    <div class="row g-3 mb-4 no-print align-items-stretch">
        <div class="col-md-8">
            <div class="row g-3">
                <div class="col-md-6">
                    <div class="card card-dash bg-clientes p-3 h-100">
                        <div class="small fw-bold opacity-75">CLIENTES TOTAIS</div>
                        <div class="h2 mb-0 fw-bold">{{ total }}</div>
                    </div>
                </div>
                <div class="col-md-6"></div>
                <div class="col-md-6">
                    <div class="card card-dash bg-faturamento p-3 h-100">
                        <div class="small fw-bold opacity-75">FATURAMENTO FECHADO</div>
                        <div class="h2 mb-0 fw-bold">R$ {{ "{:,.2f}".format(faturado).replace(',','X').replace('.',',').replace('X','.') }}</div>
                    </div>
                </div>
                <div class="col-md-6">
                    <div class="card card-dash bg-negociacao p-3 h-100">
                        <div class="small fw-bold opacity-75">EM NEGOCIAÇÃO</div>
                        <div class="h2 mb-0 fw-bold">R$ {{ "{:,.2f}".format(negociado).replace(',','X').replace('.',',').replace('X','.') }}</div>
                    </div>
                </div>
            </div>
        </div>
        
        <div class="col-md-4">
            <div class="card p-3 shadow-sm h-100 border-0 d-flex flex-column justify-content-center align-items-center">
                <h6 class="fw-bold text-muted w-100 text-center border-bottom pb-2">Funil de Vendas</h6>
                <canvas id="graficoFunil" style="max-height: 180px;"></canvas>
            </div>
        </div>
    </div>

    <div class="d-flex justify-content-between align-items-center mb-3 no-print">
        <div class="flex-grow-1 me-3">
            <div class="input-group shadow-sm">
                <span class="input-group-text bg-white border-0"><i class="fas fa-search text-muted"></i></span>
                <input type="text" id="searchInput" class="form-control border-0" placeholder="Buscar por nome, empresa ou CPF..." oninput="filtrarTabela()">
            </div>
        </div>
        <div class="d-flex gap-2">
            <button onclick="window.print()" class="btn btn-outline-dark fw-bold shadow-sm"><i class="fas fa-print"></i> IMPRIMIR</button>
            <a href="/exportar" class="btn btn-outline-success fw-bold shadow-sm"><i class="fas fa-file-excel"></i> EXCEL</a>
            <button class="btn btn-success fw-bold px-4 shadow-sm" data-bs-toggle="modal" data-bs-target="#addModal"><i class="fas fa-plus"></i> NOVO CLIENTE</button>
        </div>
    </div>

    <div class="table-box overflow-hidden">
        <table class="table table-hover align-middle mb-0" id="mainTable">
            <thead class="table-dark">
                <tr><th>CLIENTE</th><th>CONTATO E WHATSAPP</th><th>VALOR (R$)</th><th>STATUS</th><th>AGENDA</th><th class="no-print text-center">AÇÕES</th></tr>
            </thead>
            <tbody>
                {% for c in clientes %}
                <tr class="linha-cliente">
                    <td>
                        <strong>{{ c.nome }}</strong> <i class="fas fa-circle ms-1 small text-{% if c.prioridade=='Alta' %}danger{% elif c.prioridade=='Média' %}warning{% else %}secondary{% endif %}"></i><br>
                        <small class="text-muted">{{ c.empresa }} | {{ c.doc }}</small>
                    </td>
                    <td>
                        <small>
                            <span class="text-muted"><i class="fas fa-envelope"></i> {{ c.email }}</span><br>
                            {% if c.telefone %}
                            <a href="https://wa.me/55{{ c.telefone|replace('(', '')|replace(')', '')|replace('-', '')|replace(' ', '') }}?text=Ol%C3%A1%20{{ c.nome|urlencode }},%20tudo%20bem%3F%20Aqui%20%C3%A9%20da%20TRT%20Inform%C3%A1tica!" target="_blank" class="btn btn-sm btn-success mt-1 fw-bold">
                                <i class="fab fa-whatsapp"></i> Chamar Cliente
                            </a>
                            <span class="ms-1 text-muted">{{ c.telefone }}</span>
                            {% else %}
                            <span class="text-muted">Sem telefone</span>
                            {% endif %}
                        </small>
                    </td>
                    <td class="fw-bold text-dark">R$ {{ "{:,.2f}".format(c.valor).replace(',','X').replace('.',',').replace('X','.') }}</td>
                    <td><span class="badge bg-{% if c.status == 'Fechado' %}success{% elif c.status == 'Em Negociação' %}warning text-dark{% else %}info{% endif %} px-3 py-1 rounded-pill">{{ c.status }}</span></td>
                    <td>
                        <small class="text-muted d-block"><i class="fas fa-calendar-plus"></i> Inclusão: {{ c.data_cadastro }}</small>
                        <small class="{% if c.prox_contato == data_hoje %}text-danger fw-bold alerta-retorno{% else %}text-primary fw-bold{% endif %}">
                            <i class="fas fa-calendar-check"></i> Retorno: {% if c.prox_contato %}{{ c.prox_contato[8:10] }}/{{ c.prox_contato[5:7] }}/{{ c.prox_contato[0:4] }}{% else %}Não agendado{% endif %}
                        </small>
                    </td>
                    <td class="no-print text-center">
                        <button class="btn btn-sm btn-outline-primary" data-bs-toggle="modal" data-bs-target="#edit{{c.id}}"><i class="fas fa-edit"></i> Editar</button>
                        <a href="/del/{{ c.id }}" class="btn btn-sm btn-outline-danger" onclick="return confirm('Excluir este cliente?')"><i class="fas fa-trash"></i></a>
                    </td>
                </tr>

                <div class="modal fade" id="edit{{c.id}}" tabindex="-1" aria-hidden="true">
                    <div class="modal-dialog modal-lg">
                        <div class="modal-content border-0 shadow">
                            <form action="/edit/{{c.id}}" method="POST">
                                <div class="modal-header bg-primary text-white">
                                    <h5 class="modal-title fw-bold">FICHA DO CLIENTE: {{c.nome}}</h5>
                                    <button type="button" class="btn-close btn-close-white" data-bs-dismiss="modal"></button>
                                </div>
                                <div class="modal-body text-start p-4">
                                    <div class="row g-3">
                                        <div class="col-12"><h6 class="fw-bold text-primary border-bottom pb-2">Identificação</h6></div>
                                        <div class="col-md-5"><label class="small fw-bold">Nome</label><input type="text" name="nome" class="form-control" value="{{c.nome}}" required></div>
                                        <div class="col-md-4"><label class="small fw-bold">Empresa</label><input type="text" name="empresa" class="form-control" value="{{c.empresa}}"></div>
                                        <div class="col-md-3"><label class="small fw-bold">Prioridade</label>
                                            <select name="prioridade" class="form-select">
                                                <option {% if c.prioridade == 'Alta' %}selected{% endif %}>Alta</option>
                                                <option {% if c.prioridade == 'Média' %}selected{% endif %}>Média</option>
                                                <option {% if c.prioridade == 'Baixa' %}selected{% endif %}>Baixa</option>
                                            </select>
                                        </div>

                                        <div class="col-12 mt-4"><h6 class="fw-bold text-primary border-bottom pb-2">Negociação e Agenda</h6></div>
                                        <div class="col-md-3"><label class="small fw-bold">Valor (R$)</label><input type="text" name="valor" class="form-control fw-bold text-success" value="{{c.valor}}"></div>
                                        <div class="col-md-3"><label class="small fw-bold">Status Atual</label>
                                            <select name="status" class="form-select">
                                                <option {% if c.status == 'Prospecção' %}selected{% endif %}>Prospecção</option>
                                                <option {% if c.status == 'Em Negociação' %}selected{% endif %}>Em Negociação</option>
                                                <option {% if c.status == 'Fechado' %}selected{% endif %}>Fechado</option>
                                            </select>
                                        </div>
                                        <div class="col-md-3"><label class="small fw-bold">Próximo Contato</label><input type="date" name="prox_contato" class="form-control" value="{{c.prox_contato}}"></div>
                                        <div class="col-md-3"><label class="small fw-bold text-muted">Data Cadastro</label><input type="text" class="form-control bg-light text-muted" value="{{c.data_cadastro}}" readonly></div>

                                        <div class="col-12 mt-4"><h6 class="fw-bold text-primary border-bottom pb-2">Contato e Dados Técnicos</h6></div>
                                        <div class="col-md-4"><label class="small fw-bold">CPF / CNPJ</label><input type="text" name="doc" class="form-control" value="{{c.doc}}"></div>
                                        <div class="col-md-4"><label class="small fw-bold">Telefone/Zap</label><input type="text" name="telefone" class="form-control" value="{{c.telefone}}"></div>
                                        <div class="col-md-4"><label class="small fw-bold">E-mail</label><input type="email" name="email" class="form-control" value="{{c.email}}"></div>
                                        
                                        <div class="col-12"><label class="small fw-bold">Histórico de Atendimento</label><textarea name="historico" class="form-control" rows="2">{{c.historico}}</textarea></div>
                                        <div class="col-12"><label class="small fw-bold">Endereço Completo</label><input type="text" name="end" class="form-control" value="{{c.end}}"></div>
                                        <div class="col-12"><label class="small fw-bold">Observações Técnicas</label><textarea name="obs" class="form-control" rows="2">{{c.obs}}</textarea></div>
                                    </div>
                                </div>
                                <div class="modal-footer bg-light">
                                    <button type="submit" class="btn btn-success fw-bold px-5">SALVAR ATUALIZAÇÃO</button>
                                </div>
                            </form>
                        </div>
                    </div>
                </div>
                {% endfor %}
            </tbody>
        </table>
    </div>
</div>

<div class="modal fade" id="addModal" tabindex="-1" aria-hidden="true">
    <div class="modal-dialog modal-lg">
        <form action="/add" method="POST" class="modal-content border-0 shadow">
            <div class="modal-header bg-success text-white"><h5 class="fw-bold">NOVO CLIENTE TRT</h5></div>
            <div class="modal-body p-4 text-start">
                <div class="row g-3">
                    <div class="col-12"><h6 class="fw-bold text-success border-bottom pb-2">Identificação</h6></div>
                    <div class="col-md-5"><label class="small fw-bold">Nome</label><input type="text" name="nome" class="form-control" required></div>
                    <div class="col-md-4"><label class="small fw-bold">Empresa</label><input type="text" name="empresa" class="form-control"></div>
                    <div class="col-md-3"><label class="small fw-bold">Prioridade</label>
                        <select name="prioridade" class="form-select"><option>Alta</option><option selected>Média</option><option>Baixa</option></select>
                    </div>
                    
                    <div class="col-12 mt-4"><h6 class="fw-bold text-success border-bottom pb-2">Negociação e Agenda</h6></div>
                    <div class="col-md-4"><label class="small fw-bold">Valor R$</label><input type="text" name="valor" class="form-control" placeholder="Ex: 1500.50"></div>
                    <div class="col-md-4"><label class="small fw-bold">Status</label><select name="status" class="form-select"><option>Prospecção</option><option>Em Negociação</option><option>Fechado</option></select></div>
                    <div class="col-md-4"><label class="small fw-bold">Agendar Retorno</label><input type="date" name="prox_contato" class="form-control"></div>
                    
                    <div class="col-12 mt-4"><h6 class="fw-bold text-success border-bottom pb-2">Contato e Dados Técnicos</h6></div>
                    <div class="col-md-4"><label class="small fw-bold">CPF/CNPJ</label><input type="text" name="doc" class="form-control"></div>
                    <div class="col-md-4"><label class="small fw-bold">WhatsApp</label><input type="text" name="telefone" class="form-control" placeholder="(DD) 99999-9999"></div>
                    <div class="col-md-4"><label class="small fw-bold">E-mail</label><input type="email" name="email" class="form-control"></div>

                    <div class="col-12"><label class="small fw-bold">Histórico do 1º Contato</label><textarea name="historico" class="form-control" rows="2"></textarea></div>
                    <div class="col-12"><label class="small fw-bold">Endereço</label><input type="text" name="end" class="form-control"></div>
                    <div class="col-12"><label class="small fw-bold">Observações Técnicas</label><textarea name="obs" class="form-control" rows="2"></textarea></div>
                </div>
            </div>
            <div class="modal-footer bg-light"><button type="submit" class="btn btn-success w-100 fw-bold">CADASTRAR NO BANCO</button></div>
        </form>
    </div>
</div>

<div class="trt-footer no-print">
    <div class="marquee">TRT - INFORMÁTICA 2026 ® | SEGURANÇA E TECNOLOGIA | BACKUP AUTOMÁTICO ATIVO | DESENVOLVIDO POR THALES TERACIN ® | <span style="color:white">Versão 4.0 Ultimate</span></div>
</div>

<script src="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/js/bootstrap.bundle.min.js"></script>
<script>
    // BUSCA BLINDADA E FUNCIONAL
    function filtrarTabela() {
        let input = document.getElementById("searchInput").value.toUpperCase();
        let table = document.getElementById("mainTable");
        let trs = table.getElementsByClassName("linha-cliente");

        for (let i = 0; i < trs.length; i++) {
            let rowText = trs[i].textContent || trs[i].innerText;
            if (rowText.toUpperCase().indexOf(input) > -1) {
                trs[i].style.display = "";
            } else {
                trs[i].style.display = "none";
            }
        }
    }

    // INICIAR GRÁFICO CHART.JS
    document.addEventListener("DOMContentLoaded", function() {
        const ctx = document.getElementById('graficoFunil').getContext('2d');
        new Chart(ctx, {
            type: 'doughnut',
            data: {
                labels: ['Fechados', 'Negociando', 'Prospecção'],
                datasets: [{
                    data: [{{ qtd_fechado }}, {{ qtd_negociacao }}, {{ qtd_prospeccao }}],
                    backgroundColor: ['#4caf50', '#ff9800', '#2196f3'],
                    borderWidth: 2
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: { position: 'right', labels: { boxWidth: 12, font: {size: 11} } }
                }
            }
        });
    });
</script>
</body></html>
"""

# --- ROTAS DE AÇÃO ---
@app.route('/')
def home():
    if 'uid' not in session: return redirect(url_for('login'))
    return redirect(url_for('dashboard'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    path_last = os.path.join(base_dir, 'last_user.txt')
    ultimo = open(path_last).read() if os.path.exists(path_last) else ""
    if request.method == 'POST':
        u = User.query.filter_by(username=request.form.get('username'), password=request.form.get('password')).first()
        if u:
            session['uid'] = u.id
            session['uname'] = u.username
            session['t'] = datetime.now().isoformat()
            with open(path_last, 'w') as f: f.write(u.username)
            return redirect(url_for('dashboard'))
        flash('Usuário ou senha incorretos!')
    return render_template_string(LOGIN_HTML, ultimo=ultimo)

@app.route('/registrar', methods=['GET', 'POST'])
def registrar():
    if request.method == 'POST':
        u, p = request.form.get('username'), request.form.get('password')
        if not User.query.filter_by(username=u).first():
            db.session.add(User(username=u, password=p)); db.session.commit()
            flash('Conta Criada! Pode acessar.'); return redirect(url_for('login'))
    return render_template_string(REG_HTML)

@app.route('/dashboard')
def dashboard():
    if 'uid' not in session: return redirect(url_for('login'))
    clientes = Customer.query.order_by(Customer.id.desc()).all()
    
    # Lógica de Faturamento
    faturado = sum(c.valor for c in clientes if c.status == 'Fechado')
    negociado = sum(c.valor for c in clientes if c.status == 'Em Negociação')
    
    # Lógica para o Gráfico
    q_fechado = sum(1 for c in clientes if c.status == 'Fechado')
    q_negociacao = sum(1 for c in clientes if c.status == 'Em Negociação')
    q_prospeccao = sum(1 for c in clientes if c.status == 'Prospecção')
    
    # Lógica do Alerta de Follow-up (Retorno Hoje)
    data_hoje_formato_db = datetime.now().strftime("%Y-%m-%d")
    alertas_hoje = sum(1 for c in clientes if c.prox_contato == data_hoje_formato_db)
    
    delta = datetime.now() - datetime.fromisoformat(session['t'])
    
    return render_template_string(
        INDEX_HTML, clientes=clientes, total=len(clientes), 
        faturado=faturado, negociado=negociado, tempo=str(delta).split('.')[0],
        qtd_fechado=q_fechado, qtd_negociacao=q_negociacao, qtd_prospeccao=q_prospeccao,
        alertas=alertas_hoje, data_hoje=data_hoje_formato_db
    )

@app.route('/exportar')
def exportar():
    if 'uid' not in session: return redirect(url_for('login'))
    clientes = Customer.query.all()
    def generate():
        yield 'Nome,Empresa,CPF/CNPJ,Email,Telefone,Status,Valor,Prioridade,DataCadastro,ProxContato,Endereco,Historico,Observacoes\n'
        for c in clientes:
            v = str(c.valor).replace('.', ',')
            yield f'"{c.nome}","{c.empresa}","{c.doc}","{c.email}","{c.telefone}","{c.status}","{v}","{c.prioridade}","{c.data_cadastro}","{c.prox_contato}","{c.end}","{c.historico}","{c.obs}"\n'
    return Response(generate(), mimetype='text/csv', headers={'Content-Disposition': 'attachment; filename=TRT_Clientes_Ultimate.csv'})

def processa_valor(v_str):
    try:
        return float(v_str.replace('.', '').replace(',', '.')) if v_str else 0.0
    except:
        return 0.0

@app.route('/edit/<int:id>', methods=['POST'])
def edit(id):
    c = Customer.query.get(id)
    if c:
        c.nome, c.empresa, c.doc = request.form.get('nome'), request.form.get('empresa'), request.form.get('doc')
        c.email, c.telefone, c.status = request.form.get('email'), request.form.get('telefone'), request.form.get('status')
        c.valor = processa_valor(request.form.get('valor'))
        c.end, c.obs, c.historico = request.form.get('end'), request.form.get('obs'), request.form.get('historico')
        c.prioridade, c.prox_contato = request.form.get('prioridade'), request.form.get('prox_contato')
        db.session.commit()
    return redirect(url_for('dashboard'))

@app.route('/add', methods=['POST'])
def add():
    data_hoje = datetime.now().strftime("%d/%m/%Y")
    novo = Customer(
        nome=request.form.get('nome'), empresa=request.form.get('empresa'),
        doc=request.form.get('doc'), email=request.form.get('email'),
        telefone=request.form.get('telefone'), status=request.form.get('status'),
        valor=processa_valor(request.form.get('valor')),
        end=request.form.get('end'), obs=request.form.get('obs'), historico=request.form.get('historico'),
        prioridade=request.form.get('prioridade', 'Média'), prox_contato=request.form.get('prox_contato'), data_cadastro=data_hoje
    )
    db.session.add(novo); db.session.commit()
    return redirect(url_for('dashboard'))

@app.route('/del/<int:id>')
def delete(id):
    c = Customer.query.get(id); db.session.delete(c); db.session.commit(); return redirect(url_for('dashboard'))

@app.route('/logout')
def logout():
    session.clear(); return redirect(url_for('login'))

def start(): webbrowser.open_new("http://127.0.0.1:5000/")

if __name__ == '__main__':
    threading.Timer(1.2, start).start()
    app.run(host='0.0.0.0', port=5000)