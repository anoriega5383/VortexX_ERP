import os
import uuid
import sys
from datetime import datetime

# INTENTO DE IMPORTAR LIBRERÍAS
try:
    from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
    from flask_sqlalchemy import SQLAlchemy
    from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
    from werkzeug.security import generate_password_hash, check_password_hash
except ImportError:
    print("❌ ERROR: Faltan librerías.")
    print("👉 Ejecuta esto en la terminal: pip install flask flask-sqlalchemy flask-login")
    sys.exit(1)

# ==============================================================================
# CONFIGURACIÓN DEL SISTEMA
# ==============================================================================

# Definir carpetas automáticas
BASE_DIR = os.path.abspath(os.path.dirname(__file__))
TEMPLATE_DIR = os.path.join(BASE_DIR, 'templates')
STATIC_DIR = os.path.join(BASE_DIR, 'static')

if not os.path.exists(TEMPLATE_DIR): os.makedirs(TEMPLATE_DIR)

app = Flask(__name__, template_folder=TEMPLATE_DIR)
app.config['SECRET_KEY'] = 'VORTEX_SECRET_KEY_PRO_2025'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + os.path.join(BASE_DIR, 'vortex.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

# ==============================================================================
# BASE DE DATOS (MODELOS)
# ==============================================================================

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True)
    password_hash = db.Column(db.String(128))
    role = db.Column(db.String(20), default='admin')

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

class Product(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    sku = db.Column(db.String(50), unique=True)
    name = db.Column(db.String(100))
    category = db.Column(db.String(50))
    cost = db.Column(db.Float)
    price = db.Column(db.Float)
    stock = db.Column(db.Integer)
    min_stock = db.Column(db.Integer, default=5)

class Sale(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(20))
    total = db.Column(db.Float)
    date = db.Column(db.DateTime, default=datetime.now)

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# ==============================================================================
# RUTAS Y LÓGICA
# ==============================================================================

@app.route('/')
def index():
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        user = User.query.filter_by(username=username).first()
        
        if user and user.check_password(password):
            login_user(user)
            return redirect(url_for('dashboard'))
        flash('❌ Usuario o contraseña incorrectos.')
    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))

@app.route('/dashboard')
@login_required
def dashboard():
    total_sales = db.session.query(db.func.sum(Sale.total)).scalar() or 0
    total_products = Product.query.count()
    low_stock = Product.query.filter(Product.stock <= Product.min_stock).count()
    return render_template('dashboard.html', sales=total_sales, prods=total_products, low=low_stock)

@app.route('/inventory')
@login_required
def inventory():
    products = Product.query.all()
    return render_template('inventory.html', products=products)

@app.route('/inventory/add', methods=['POST'])
@login_required
def add_product():
    try:
        new_prod = Product(
            sku=request.form['sku'],
            name=request.form['name'],
            category=request.form['category'],
            cost=float(request.form['cost']),
            price=float(request.form['price']),
            stock=int(request.form['stock'])
        )
        db.session.add(new_prod)
        db.session.commit()
    except Exception as e:
        db.session.rollback()
        flash('⚠️ Error: El SKU ya existe o los datos son inválidos.')
    return redirect(url_for('inventory'))

@app.route('/pos')
@login_required
def pos():
    return render_template('pos.html')

@app.route('/api/search')
@login_required
def search_api():
    query = request.args.get('q', '').lower()
    products = Product.query.filter(Product.name.contains(query) | Product.sku.contains(query)).limit(10).all()
    return jsonify([{
        'id': p.id, 'name': p.name, 'price': p.price, 'stock': p.stock
    } for p in products])

@app.route('/api/pay', methods=['POST'])
@login_required
def pay_api():
    data = request.json
    total = 0
    
    # Validar stock y calcular total
    for item in data['items']:
        prod = Product.query.get(item['id'])
        if prod.stock < item['qty']:
            return jsonify({'success': False, 'msg': f'Sin stock para: {prod.name}'})
        prod.stock -= item['qty']
        total += prod.price * item['qty']
    
    # Crear venta
    code = f"V-{str(uuid.uuid4())[:6].upper()}"
    new_sale = Sale(code=code, total=total)
    db.session.add(new_sale)
    db.session.commit()
    
    return jsonify({'success': True, 'code': code})

# ==============================================================================
# GENERADOR DE VISTAS (HTML) AUTOMÁTICO
# ==============================================================================
# Esto asegura que tengas los archivos HTML sin tener que crearlos manualmente uno por uno.

html_templates = {
    'base.html': """
<!DOCTYPE html>
<html lang="es">
<head>
    <meta charset="UTF-8">
    <title>VORTEX | Platform</title>
    <script src="https://cdn.tailwindcss.com"></script>
    <script defer src="https://cdn.jsdelivr.net/npm/alpinejs@3.x.x/dist/cdn.min.js"></script>
    <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css">
    <style>body { font-family: 'Inter', sans-serif; }</style>
</head>
<body class="bg-gray-100 h-screen flex overflow-hidden">
    <aside class="w-64 bg-slate-900 text-white flex flex-col shadow-2xl">
        <div class="h-16 flex items-center px-8 font-black text-2xl tracking-tighter text-indigo-400 border-b border-slate-800">
            <i class="fa-solid fa-meteor mr-2"></i>VORTEX
        </div>
        <nav class="flex-1 py-6 px-3 space-y-2">
            <p class="px-4 text-xs font-bold text-gray-500 uppercase">Gestión</p>
            <a href="{{ url_for('dashboard') }}" class="flex items-center px-4 py-3 rounded hover:bg-slate-800 transition"><i class="fa-solid fa-chart-line w-6"></i> Dashboard</a>
            <a href="{{ url_for('inventory') }}" class="flex items-center px-4 py-3 rounded hover:bg-slate-800 transition"><i class="fa-solid fa-boxes-stacked w-6"></i> Inventario</a>
            <p class="px-4 text-xs font-bold text-gray-500 uppercase mt-4">Ventas</p>
            <a href="{{ url_for('pos') }}" class="flex items-center px-4 py-3 bg-indigo-600 hover:bg-indigo-700 text-white rounded shadow-lg transition"><i class="fa-solid fa-cash-register w-6"></i> Terminal POS</a>
        </nav>
        <div class="p-4 bg-slate-800">
            <a href="{{ url_for('logout') }}" class="text-sm text-red-400 hover:text-white">Cerrar Sesión</a>
        </div>
    </aside>

    <main class="flex-1 flex flex-col h-full overflow-hidden">
        <header class="h-16 bg-white shadow flex items-center justify-between px-8">
            <h2 class="font-bold text-slate-700">Sistema de Gestión Integral</h2>
            <div class="flex items-center gap-2">
                <div class="w-3 h-3 bg-green-500 rounded-full animate-pulse"></div>
                <span class="text-xs font-bold text-gray-500">ONLINE</span>
            </div>
        </header>
        <div class="flex-1 overflow-auto p-8">
            {% with messages = get_flashed_messages() %}
                {% if messages %}
                    <div class="mb-4 p-4 bg-red-100 text-red-700 rounded border-l-4 border-red-500 shadow-sm">
                        {{ messages[0] }}
                    </div>
                {% endif %}
            {% endwith %}
            {% block content %}{% endblock %}
        </div>
    </main>
</body>
</html>
    """,
    'login.html': """
<!DOCTYPE html>
<html>
<head>
    <title>Login VORTEX</title>
    <script src="https://cdn.tailwindcss.com"></script>
</head>
<body class="bg-slate-100 h-screen flex items-center justify-center">
    <div class="bg-white p-10 rounded-2xl shadow-xl w-96">
        <div class="text-center mb-8">
            <h1 class="text-4xl font-black text-slate-900 tracking-tighter">VORTEX</h1>
            <p class="text-indigo-500 font-bold text-sm">ACCESS CONTROL</p>
        </div>
        <form method="POST">
            <div class="mb-4">
                <label class="block text-xs font-bold text-gray-400 uppercase mb-1">Usuario</label>
                <input name="username" class="w-full border-2 border-gray-200 p-3 rounded-lg focus:outline-none focus:border-indigo-500 transition" required>
            </div>
            <div class="mb-6">
                <label class="block text-xs font-bold text-gray-400 uppercase mb-1">Contraseña</label>
                <input type="password" name="password" class="w-full border-2 border-gray-200 p-3 rounded-lg focus:outline-none focus:border-indigo-500 transition" required>
            </div>
            <button class="w-full bg-slate-900 text-white font-bold py-4 rounded-lg hover:bg-black transition shadow-lg">INGRESAR</button>
        </form>
        <p class="mt-6 text-center text-xs text-gray-400">Credenciales: admin / admin123</p>
        
        {% with messages = get_flashed_messages() %}
            {% if messages %}
            <p class="mt-4 text-center text-red-500 text-sm font-bold">{{ messages[0] }}</p>
            {% endif %}
        {% endwith %}
    </div>
</body>
</html>
    """,
    'dashboard.html': """
{% extends "base.html" %}
{% block content %}
<h2 class="text-3xl font-bold text-slate-800 mb-8">Overview</h2>
<div class="grid grid-cols-1 md:grid-cols-3 gap-6">
    <div class="bg-white p-6 rounded-2xl shadow-sm border border-gray-100">
        <p class="text-xs font-bold text-gray-400 uppercase">Ventas Totales</p>
        <h3 class="text-4xl font-black text-slate-800 mt-2">${{ "{:,.2f}".format(sales) }}</h3>
    </div>
    <div class="bg-white p-6 rounded-2xl shadow-sm border border-gray-100">
        <p class="text-xs font-bold text-gray-400 uppercase">Productos Activos</p>
        <h3 class="text-4xl font-black text-indigo-600 mt-2">{{ prods }}</h3>
    </div>
    <div class="bg-white p-6 rounded-2xl shadow-sm border border-gray-100">
        <p class="text-xs font-bold text-gray-400 uppercase">Alertas Stock</p>
        <h3 class="text-4xl font-black text-red-500 mt-2">{{ low }}</h3>
    </div>
</div>
{% endblock %}
    """,
    'inventory.html': """
{% extends "base.html" %}
{% block content %}
<div class="flex justify-between items-center mb-6">
    <h2 class="text-3xl font-bold text-slate-800">Inventario</h2>
    <button onclick="document.getElementById('modal').showModal()" class="bg-indigo-600 hover:bg-indigo-700 text-white px-6 py-3 rounded-lg shadow-lg font-bold transition">
        + Nuevo Producto
    </button>
</div>

<div class="bg-white rounded-xl shadow-sm border border-gray-100 overflow-hidden">
    <table class="w-full text-left">
        <thead class="bg-gray-50 text-gray-500 font-bold uppercase text-xs">
            <tr>
                <th class="p-4">SKU</th>
                <th class="p-4">Producto</th>
                <th class="p-4">Categoría</th>
                <th class="p-4 text-right">Precio</th>
                <th class="p-4 text-center">Stock</th>
            </tr>
        </thead>
        <tbody class="divide-y divide-gray-100">
            {% for p in products %}
            <tr class="hover:bg-gray-50 transition">
                <td class="p-4 font-mono text-indigo-600 font-bold">{{ p.sku }}</td>
                <td class="p-4 font-bold text-slate-700">{{ p.name }}</td>
                <td class="p-4 text-sm text-gray-500">{{ p.category }}</td>
                <td class="p-4 text-right font-bold">${{ p.price }}</td>
                <td class="p-4 text-center">
                    <span class="px-3 py-1 rounded-full text-xs font-bold text-white {{ 'bg-red-500' if p.stock <= p.min_stock else 'bg-green-500' }}">
                        {{ p.stock }}
                    </span>
                </td>
            </tr>
            {% else %}
            <tr><td colspan="5" class="p-8 text-center text-gray-400">Inventario vacío. Agrega productos.</td></tr>
            {% endfor %}
        </tbody>
    </table>
</div>

<dialog id="modal" class="p-0 rounded-2xl shadow-2xl w-full max-w-md backdrop:bg-slate-900/50">
    <div class="p-6">
        <div class="flex justify-between items-center mb-6">
            <h3 class="text-xl font-bold text-slate-800">Nuevo Item</h3>
            <form method="dialog"><button class="text-gray-400 hover:text-red-500 font-bold">X</button></form>
        </div>
        <form action="{{ url_for('add_product') }}" method="POST" class="space-y-4">
            <input name="sku" placeholder="Código SKU" class="w-full border p-3 rounded-lg" required>
            <input name="name" placeholder="Nombre del Producto" class="w-full border p-3 rounded-lg" required>
            <input name="category" placeholder="Categoría" class="w-full border p-3 rounded-lg">
            <div class="grid grid-cols-2 gap-4">
                <input name="cost" type="number" step="0.01" placeholder="Costo" class="w-full border p-3 rounded-lg" required>
                <input name="price" type="number" step="0.01" placeholder="Precio" class="w-full border p-3 rounded-lg" required>
            </div>
            <input name="stock" type="number" placeholder="Stock Inicial" class="w-full border p-3 rounded-lg" required>
            <button class="w-full bg-slate-900 text-white font-bold py-4 rounded-lg hover:bg-black">GUARDAR</button>
        </form>
    </div>
</dialog>
{% endblock %}
    """,
    'pos.html': """
{% extends "base.html" %}
{% block content %}
<div class="flex h-[80vh] gap-6" x-data="posSystem()">
    <div class="w-2/3 flex flex-col">
        <input x-model="search" @input.debounce="fetchProds()" placeholder="Buscar producto..." 
               class="w-full p-4 text-lg border-2 border-indigo-100 rounded-xl shadow-sm mb-4 focus:border-indigo-500 focus:outline-none transition">
        
        <div class="flex-1 overflow-auto grid grid-cols-3 gap-4 content-start">
            <template x-for="p in results">
                <button @click="addToCart(p)" class="bg-white p-4 rounded-xl shadow-sm border border-gray-100 hover:border-indigo-500 hover:shadow-md transition text-left group">
                    <div class="font-bold text-slate-700 group-hover:text-indigo-600" x-text="p.name"></div>
                    <div class="flex justify-between mt-2 text-sm">
                        <span class="bg-gray-100 px-2 rounded text-gray-500" x-text="'Stock: '+p.stock"></span>
                        <span class="font-bold text-slate-800" x-text="'$'+p.price"></span>
                    </div>
                </button>
            </template>
        </div>
    </div>

    <div class="w-1/3 bg-white rounded-2xl shadow-xl flex flex-col overflow-hidden border border-gray-100">
        <div class="p-4 bg-slate-900 text-white font-bold text-center tracking-wider">TICKET DE VENTA</div>
        <div class="flex-1 overflow-auto p-4 space-y-2">
            <template x-for="(item, idx) in cart">
                <div class="flex justify-between items-center border-b border-gray-50 pb-2">
                    <div>
                        <div class="font-bold text-sm text-slate-700" x-text="item.name"></div>
                        <div class="text-xs text-gray-400" x-text="item.qty + ' x $' + item.price"></div>
                    </div>
                    <div class="text-right">
                        <div class="font-bold text-slate-800" x-text="'$' + (item.qty * item.price).toFixed(2)"></div>
                        <button @click="cart.splice(idx, 1)" class="text-red-500 text-xs font-bold hover:underline">QUITAR</button>
                    </div>
                </div>
            </template>
            <div x-show="cart.length === 0" class="text-center text-gray-300 mt-10 font-bold">CARRITO VACÍO</div>
        </div>
        <div class="p-6 bg-gray-50 border-t border-gray-200">
            <div class="flex justify-between text-2xl font-black text-slate-800 mb-4">
                <span>TOTAL</span>
                <span x-text="'$' + total.toFixed(2)"></span>
            </div>
            <button @click="checkout()" :disabled="cart.length===0" class="w-full bg-indigo-600 text-white font-bold py-4 rounded-xl shadow-lg hover:bg-indigo-700 disabled:opacity-50 disabled:cursor-not-allowed transition">
                CONFIRMAR COBRO
            </button>
        </div>
    </div>
</div>

<script>
function posSystem() {
    return {
        search: '',
        results: [],
        cart: [],
        get total() { return this.cart.reduce((sum, i) => sum + (i.price * i.qty), 0) },
        
        init() { this.fetchProds() },
        
        fetchProds() {
            fetch('/api/search?q=' + this.search)
                .then(r => r.json())
                .then(data => this.results = data)
        },
        
        addToCart(p) {
            let item = this.cart.find(i => i.id === p.id);
            if (item) {
                if (item.qty < p.stock) item.qty++;
                else alert('Stock máximo alcanzado');
            } else {
                this.cart.push({ ...p, qty: 1 });
            }
        },
        
        checkout() {
            if (!confirm('¿Procesar venta?')) return;
            fetch('/api/pay', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({ items: this.cart })
            })
            .then(r => r.json())
            .then(data => {
                if (data.success) {
                    alert('✅ Venta Exitosa. Ticket: ' + data.code);
                    this.cart = [];
                    this.fetchProds();
                } else {
                    alert('❌ ' + data.msg);
                }
            })
        }
    }
}
</script>
{% endblock %}
    """
}

def setup_files():
    # Escribir los templates
    for filename, content in html_templates.items():
        path = os.path.join(TEMPLATE_DIR, filename)
        with open(path, 'w', encoding='utf-8') as f:
            f.write(content.strip())
            
    # Iniciar Base de datos y Admin
    with app.app_context():
        db.create_all()
        if not User.query.filter_by(username='admin').first():
            try:
                admin = User(username='admin', role='admin')
                admin.set_password('admin123')
                db.session.add(admin)
                db.session.commit()
                print("✅ [INFO] Usuario Admin creado: admin / admin123")
            except:
                pass

if __name__ == '__main__':
    setup_files()
    print("==================================================")
    print("🚀 VORTEX PLATFORM INICIADA")
    print("👉 Entra aquí: http://127.0.0.1:8080")
    print("⚠️  NO CIERRES ESTA VENTANA")
    print("==================================================")
    # IMPORTANTE: host 0.0.0.0 y puerto 8080 para máxima compatibilidad
    app.run(debug=True, host='0.0.0.0', port=8080)