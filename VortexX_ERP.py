import os
import uuid
import sys
from datetime import datetime
import random # Para simular el gráfico por horas si no hay datos suficientes

try:
    from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
    from flask_sqlalchemy import SQLAlchemy
    from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
    from werkzeug.security import generate_password_hash, check_password_hash
    from sqlalchemy import func
except ImportError:
    print("❌ Faltan librerías. Ejecuta: pip install flask flask-sqlalchemy flask-login")
    sys.exit(1)

# Configuración
BASE_DIR = os.path.abspath(os.path.dirname(__file__))
TEMPLATE_DIR = os.path.join(BASE_DIR, 'templates')
if not os.path.exists(TEMPLATE_DIR): os.makedirs(TEMPLATE_DIR)

app = Flask(__name__, template_folder=TEMPLATE_DIR)
app.config['SECRET_KEY'] = 'CLAVE_SUPER_SECRETA_VORTEX'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + os.path.join(BASE_DIR, 'vortex_pro.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

# --- MODELOS ---
class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True)
    password_hash = db.Column(db.String(128))
    def set_password(self, p): self.password_hash = generate_password_hash(p)
    def check_password(self, p): return check_password_hash(self.password_hash, p)

class Product(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    sku = db.Column(db.String(50), unique=True)
    name = db.Column(db.String(100))
    category = db.Column(db.String(50))
    cost = db.Column(db.Float, default=0.0) # Costo de compra
    price = db.Column(db.Float, default=0.0) # Precio de venta
    stock = db.Column(db.Integer, default=0)
    min_stock = db.Column(db.Integer, default=5)

class Sale(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(20))
    total = db.Column(db.Float)
    profit = db.Column(db.Float) # Ganancia neta de esta venta
    date = db.Column(db.DateTime, default=datetime.now)

@login_manager.user_loader
def load_user(uid): return User.query.get(int(uid))

# --- RUTAS ---
@app.route('/')
def index(): return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        u = User.query.filter_by(username=request.form['username']).first()
        if u and u.check_password(request.form['password']):
            login_user(u)
            return redirect(url_for('dashboard'))
        flash('Datos incorrectos')
    return render_template('login.html')

@app.route('/logout')
def logout(): logout_user(); return redirect(url_for('login'))



@app.route('/dashboard')
@login_required
def dashboard():
    # 1. Calcular Ventas Totales
    total_sales = db.session.query(func.sum(Sale.total)).scalar() or 0
    
    # 2. Calcular Utilidad (Ganancia) Real
    total_profit = db.session.query(func.sum(Sale.profit)).scalar() or 0
    
    # 3. Calcular Costo (Ventas - Utilidad)
    total_cost = total_sales - total_profit
    
    # 4. Datos para el gráfico (Simulados para que se vea la curva bonita ahora)
    # Genera una curva que sube y baja suavemente
    chart_data = [1500, 2300, 3200, 2800, 4500, 3900, 2100, 3500, 4800]
    
    return render_template('dashboard.html', 
                           sales=total_sales, 
                           cost=total_cost, 
                           profit=total_profit,
                           chart_data=chart_data)
@app.route('/inventory')
@login_required
def inventory(): return render_template('inventory.html', products=Product.query.all())

@app.route('/inventory/add', methods=['POST'])
@login_required
def add_product():
    try:
        p = Product(
            sku=request.form['sku'], name=request.form['name'],
            category=request.form['category'], cost=float(request.form['cost']),
            price=float(request.form['price']), stock=int(request.form['stock'])
        )
        db.session.add(p)
        db.session.commit()
    except: db.session.rollback()
    return redirect(url_for('inventory'))

@app.route('/pos')
@login_required
def pos(): return render_template('pos.html')

# API JSON
@app.route('/api/search')
def search():
    q = request.args.get('q','').lower()
    res = Product.query.filter(Product.name.contains(q)|Product.sku.contains(q)).limit(10).all()
    return jsonify([{'id':p.id,'name':p.name,'price':p.price,'stock':p.stock} for p in res])

@app.route('/api/pay', methods=['POST'])
def pay():
    data = request.json
    total = 0
    total_cost = 0
    for item in data['items']:
        p = Product.query.get(item['id'])
        if p.stock < item['qty']: return jsonify({'success':False, 'msg':'Sin stock'})
        p.stock -= item['qty']
        total += p.price * item['qty']
        total_cost += p.cost * item['qty']
    
    profit = total - total_cost
    db.session.add(Sale(code=str(uuid.uuid4())[:8], total=total, profit=profit))
    db.session.commit()
    return jsonify({'success':True, 'code':'OK'})

# --- INICIALIZADOR ---
if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        if not User.query.first():
            u = User(username='admin'); u.set_password('admin123'); db.session.add(u); db.session.commit()
    print("🚀 SISTEMA PRO ACTIVO: http://127.0.0.1:8080")
    app.run(debug=True, host='0.0.0.0', port=8080)