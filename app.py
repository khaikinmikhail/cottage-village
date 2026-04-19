from flask import Flask, render_template, redirect, url_for, flash, request, session
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
import os

app = Flask(__name__)
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'bads-secret-key-change-in-prod')
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///bads.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'
login_manager.login_message = 'Пожалуйста, войдите в систему'


# --- Models ---

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    is_admin = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    orders = db.relationship('Order', backref='user', lazy=True)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class Category(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    slug = db.Column(db.String(100), unique=True, nullable=False)
    description = db.Column(db.Text)
    products = db.relationship('Product', backref='category', lazy=True)


class Product(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    composition = db.Column(db.Text)
    dosage = db.Column(db.String(200))
    price = db.Column(db.Float, nullable=False)
    stock = db.Column(db.Integer, default=0)
    category_id = db.Column(db.Integer, db.ForeignKey('category.id'), nullable=False)
    image_url = db.Column(db.String(300), default='')
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class Order(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    status = db.Column(db.String(50), default='new')
    total = db.Column(db.Float, nullable=False)
    address = db.Column(db.String(300))
    phone = db.Column(db.String(20))
    comment = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    items = db.relationship('OrderItem', backref='order', lazy=True)


class OrderItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey('order.id'), nullable=False)
    product_id = db.Column(db.Integer, db.ForeignKey('product.id'), nullable=False)
    quantity = db.Column(db.Integer, nullable=False)
    price = db.Column(db.Float, nullable=False)
    product = db.relationship('Product')


@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


# --- Helpers ---

def get_cart():
    return session.get('cart', {})

def cart_count():
    return sum(get_cart().values())

def cart_total():
    cart = get_cart()
    total = 0
    for product_id, qty in cart.items():
        product = Product.query.get(int(product_id))
        if product:
            total += product.price * qty
    return total

app.jinja_env.globals.update(cart_count=cart_count, cart_total=cart_total)


# --- Routes: Public ---

@app.route('/')
def index():
    categories = Category.query.all()
    featured = Product.query.filter_by(is_active=True).order_by(Product.created_at.desc()).limit(8).all()
    return render_template('index.html', categories=categories, featured=featured)


@app.route('/catalog')
@app.route('/catalog/<slug>')
def catalog(slug=None):
    categories = Category.query.all()
    query = Product.query.filter_by(is_active=True)
    current_cat = None
    if slug:
        current_cat = Category.query.filter_by(slug=slug).first_or_404()
        query = query.filter_by(category_id=current_cat.id)
    search = request.args.get('q', '').strip()
    if search:
        query = query.filter(Product.name.ilike(f'%{search}%'))
    products = query.order_by(Product.name).all()
    return render_template('catalog.html', products=products, categories=categories,
                           current_cat=current_cat, search=search)


@app.route('/product/<int:product_id>')
def product(product_id):
    p = Product.query.get_or_404(product_id)
    related = Product.query.filter_by(category_id=p.category_id, is_active=True)\
        .filter(Product.id != p.id).limit(4).all()
    return render_template('product.html', product=p, related=related)


# --- Cart ---

@app.route('/cart')
def cart():
    cart = get_cart()
    items = []
    for pid, qty in cart.items():
        p = Product.query.get(int(pid))
        if p:
            items.append({'product': p, 'qty': qty, 'subtotal': p.price * qty})
    return render_template('cart.html', items=items)


@app.route('/cart/add/<int:product_id>', methods=['POST'])
def cart_add(product_id):
    qty = int(request.form.get('qty', 1))
    cart = get_cart()
    key = str(product_id)
    cart[key] = cart.get(key, 0) + qty
    session['cart'] = cart
    flash('Товар добавлен в корзину', 'success')
    return redirect(request.referrer or url_for('catalog'))


@app.route('/cart/remove/<int:product_id>')
def cart_remove(product_id):
    cart = get_cart()
    cart.pop(str(product_id), None)
    session['cart'] = cart
    return redirect(url_for('cart'))


@app.route('/cart/clear')
def cart_clear():
    session['cart'] = {}
    return redirect(url_for('cart'))


# --- Checkout ---

@app.route('/checkout', methods=['GET', 'POST'])
@login_required
def checkout():
    cart = get_cart()
    if not cart:
        flash('Корзина пуста', 'warning')
        return redirect(url_for('catalog'))
    if request.method == 'POST':
        address = request.form.get('address', '').strip()
        phone = request.form.get('phone', '').strip()
        comment = request.form.get('comment', '').strip()
        if not address or not phone:
            flash('Укажите адрес и телефон', 'danger')
            return redirect(url_for('checkout'))
        total = cart_total()
        order = Order(user_id=current_user.id, total=total,
                      address=address, phone=phone, comment=comment)
        db.session.add(order)
        db.session.flush()
        for pid, qty in cart.items():
            p = Product.query.get(int(pid))
            if p:
                db.session.add(OrderItem(order_id=order.id, product_id=p.id,
                                         quantity=qty, price=p.price))
        db.session.commit()
        session['cart'] = {}
        flash(f'Заказ №{order.id} оформлен! Мы свяжемся с вами.', 'success')
        return redirect(url_for('profile'))
    return render_template('checkout.html')


# --- Auth ---

@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    if request.method == 'POST':
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '')
        user = User.query.filter_by(email=email).first()
        if user and user.check_password(password):
            login_user(user)
            return redirect(request.args.get('next') or url_for('index'))
        flash('Неверный email или пароль', 'danger')
    return render_template('login.html')


@app.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '')
        if not name or not email or not password:
            flash('Заполните все поля', 'danger')
            return redirect(url_for('register'))
        if User.query.filter_by(email=email).first():
            flash('Email уже зарегистрирован', 'danger')
            return redirect(url_for('register'))
        user = User(name=name, email=email)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        login_user(user)
        flash('Добро пожаловать!', 'success')
        return redirect(url_for('index'))
    return render_template('register.html')


@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('index'))


@app.route('/profile')
@login_required
def profile():
    orders = Order.query.filter_by(user_id=current_user.id)\
        .order_by(Order.created_at.desc()).all()
    return render_template('profile.html', orders=orders)


# --- Admin ---

def admin_required(f):
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        if not current_user.is_authenticated or not current_user.is_admin:
            flash('Доступ запрещён', 'danger')
            return redirect(url_for('index'))
        return f(*args, **kwargs)
    return decorated


@app.route('/admin')
@login_required
@admin_required
def admin():
    stats = {
        'products': Product.query.count(),
        'orders': Order.query.count(),
        'users': User.query.count(),
        'revenue': db.session.query(db.func.sum(Order.total)).scalar() or 0,
    }
    recent_orders = Order.query.order_by(Order.created_at.desc()).limit(10).all()
    return render_template('admin/dashboard.html', stats=stats, recent_orders=recent_orders)


@app.route('/admin/products')
@login_required
@admin_required
def admin_products():
    products = Product.query.order_by(Product.created_at.desc()).all()
    categories = Category.query.all()
    return render_template('admin/products.html', products=products, categories=categories)


@app.route('/admin/products/add', methods=['GET', 'POST'])
@login_required
@admin_required
def admin_product_add():
    categories = Category.query.all()
    if request.method == 'POST':
        p = Product(
            name=request.form['name'],
            description=request.form.get('description', ''),
            composition=request.form.get('composition', ''),
            dosage=request.form.get('dosage', ''),
            price=float(request.form['price']),
            stock=int(request.form.get('stock', 0)),
            category_id=int(request.form['category_id']),
            image_url=request.form.get('image_url', ''),
        )
        db.session.add(p)
        db.session.commit()
        flash('Товар добавлен', 'success')
        return redirect(url_for('admin_products'))
    return render_template('admin/product_form.html', categories=categories, product=None)


@app.route('/admin/products/edit/<int:pid>', methods=['GET', 'POST'])
@login_required
@admin_required
def admin_product_edit(pid):
    p = Product.query.get_or_404(pid)
    categories = Category.query.all()
    if request.method == 'POST':
        p.name = request.form['name']
        p.description = request.form.get('description', '')
        p.composition = request.form.get('composition', '')
        p.dosage = request.form.get('dosage', '')
        p.price = float(request.form['price'])
        p.stock = int(request.form.get('stock', 0))
        p.category_id = int(request.form['category_id'])
        p.image_url = request.form.get('image_url', '')
        p.is_active = 'is_active' in request.form
        db.session.commit()
        flash('Товар обновлён', 'success')
        return redirect(url_for('admin_products'))
    return render_template('admin/product_form.html', categories=categories, product=p)


@app.route('/admin/orders')
@login_required
@admin_required
def admin_orders():
    orders = Order.query.order_by(Order.created_at.desc()).all()
    return render_template('admin/orders.html', orders=orders)


@app.route('/admin/orders/<int:oid>/status', methods=['POST'])
@login_required
@admin_required
def admin_order_status(oid):
    order = Order.query.get_or_404(oid)
    order.status = request.form.get('status', order.status)
    db.session.commit()
    flash('Статус обновлён', 'success')
    return redirect(url_for('admin_orders'))


@app.route('/admin/categories', methods=['GET', 'POST'])
@login_required
@admin_required
def admin_categories():
    if request.method == 'POST':
        name = request.form['name'].strip()
        slug = request.form['slug'].strip()
        desc = request.form.get('description', '').strip()
        if name and slug:
            db.session.add(Category(name=name, slug=slug, description=desc))
            db.session.commit()
            flash('Категория добавлена', 'success')
    categories = Category.query.all()
    return render_template('admin/categories.html', categories=categories)


# --- Seed data ---

def seed_db():
    if Category.query.count() > 0:
        return
    cats = [
        Category(name='Витамины', slug='vitamins', description='Витамины и минералы для здоровья'),
        Category(name='Омега-3', slug='omega3', description='Рыбий жир и омега-кислоты'),
        Category(name='Спорт и фитнес', slug='sport', description='Спортивное питание и добавки'),
        Category(name='Иммунитет', slug='immunity', description='Поддержка иммунной системы'),
        Category(name='Красота и кожа', slug='beauty', description='Коллаген, биотин, антиоксиданты'),
    ]
    db.session.add_all(cats)
    db.session.flush()

    products = [
        Product(name='Витамин D3 2000 МЕ', price=590, stock=150,
                category_id=cats[0].id,
                description='Витамин D3 в масляной форме для лучшего усвоения. Поддерживает иммунитет, здоровье костей и зубов.',
                composition='Холекальциферол 2000 МЕ, масло MCT', dosage='1 капсула в день во время еды'),
        Product(name='Магний B6', price=720, stock=90,
                category_id=cats[0].id,
                description='Магний с витамином B6 для нервной системы и снятия стресса.',
                composition='Магний цитрат 300 мг, витамин B6 5 мг', dosage='2 таблетки в день'),
        Product(name='Витамин C 1000 мг', price=480, stock=200,
                category_id=cats[0].id,
                description='Высокодозированный витамин C для иммунитета и антиоксидантной защиты.',
                composition='Аскорбиновая кислота 1000 мг', dosage='1 таблетка в день'),
        Product(name='Омега-3 Premium', price=1290, stock=75,
                category_id=cats[1].id,
                description='Высококонцентрированный рыбий жир с EPA и DHA. Сертификат IFOS.',
                composition='EPA 540 мг, DHA 360 мг на капсулу', dosage='2 капсулы в день с едой'),
        Product(name='Омега-3 для детей', price=890, stock=60,
                category_id=cats[1].id,
                description='Жевательные капсулы с рыбьим жиром со вкусом фруктов.',
                composition='EPA 200 мг, DHA 130 мг', dosage='2 жевательные капсулы в день'),
        Product(name='Протеин сывороточный Ваниль', price=2490, stock=40,
                category_id=cats[2].id,
                description='Сывороточный протеин для набора мышечной массы и восстановления.',
                composition='Сывороточный концентрат, ароматизатор ваниль. Белок 24 г на порцию',
                dosage='1 мерная ложка (30 г) в 250 мл молока или воды'),
        Product(name='BCAA 2:1:1', price=1490, stock=55,
                category_id=cats[2].id,
                description='Аминокислоты с разветвлённой цепью для защиты мышц от катаболизма.',
                composition='Лейцин 2500 мг, Изолейцин 1250 мг, Валин 1250 мг',
                dosage='1 порция до и после тренировки'),
        Product(name='Цинк + Витамин C', price=390, stock=120,
                category_id=cats[3].id,
                description='Мощная комбинация для поддержки иммунитета в сезон простуд.',
                composition='Цинк 15 мг, Витамин C 500 мг', dosage='1 таблетка в день'),
        Product(name='Эхинацея экстракт', price=450, stock=85,
                category_id=cats[3].id,
                description='Растительный иммуностимулятор на основе экстракта эхинацеи пурпурной.',
                composition='Экстракт эхинацеи 400 мг (4:1)', dosage='2 капсулы в день, курсами'),
        Product(name='Коллаген морской + Витамин C', price=1590, stock=65,
                category_id=cats[4].id,
                description='Морской коллаген I типа для упругости кожи, волос и ногтей.',
                composition='Морской коллаген 5000 мг, витамин C 60 мг',
                dosage='1 саше растворить в воде, принимать утром натощак'),
        Product(name='Биотин 10000 мкг', price=680, stock=95,
                category_id=cats[4].id,
                description='Высокая доза биотина для роста и укрепления волос и ногтей.',
                composition='Биотин (витамин B7) 10000 мкг', dosage='1 таблетка в день'),
    ]
    db.session.add_all(products)

    admin = User(name='Администратор', email='admin@bads.ru', is_admin=True)
    admin.set_password('admin123')
    db.session.add(admin)

    db.session.commit()


if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        seed_db()
    app.run(debug=True)
