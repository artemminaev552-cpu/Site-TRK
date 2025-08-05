from flask import Flask, render_template, request, redirect, url_for, session, flash
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps
import os

app = Flask(__name__)
app.config['SECRET_KEY'] = 'your_secret_key'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///site.db'
db = SQLAlchemy(app)

# Роли пользователей
ROLES = [
    'Пилот пасс. цель', 
    'Пилот груз. цель', 
    'Диспетчер', 
    'Младшая модерация', 
    'Средняя модерация', 
    'Главная модерация'
]

# Модель пользователя
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password = db.Column(db.String(100), nullable=False)
    role = db.Column(db.String(50), default='Пилот пасс. цель')
    balance = db.Column(db.Float, default=0.0)

# Модель для контента страниц
class PageContent(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    page_name = db.Column(db.String(50), unique=True, nullable=False)
    content = db.Column(db.Text, nullable=False)

# Декоратор для проверки авторизации
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('Требуется авторизация', 'danger')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

# Декоратор для проверки прав администратора
def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('Требуется авторизация', 'danger')
            return redirect(url_for('login'))
            
        user = User.query.get(session['user_id'])
        if user.role not in ['Средняя модерация', 'Главная модерация']:
            flash('Недостаточно прав', 'danger')
            return redirect(url_for('index'))
            
        return f(*args, **kwargs)
    return decorated_function

# Создаем начальные данные
def create_initial_data():
    # Создаем страницы, если их нет
    pages = {
        'about': 'Здравствуйте! Мы-сообщество "Turkish Airlines", созданное группой энтузиастов. В нём мы выполняем различные перелёты, летаем на ивентах и многое другое! Вы можете присоединится к нам по ссылке на странице "Контакты".',
        'contacts': 'Если вы хотите присоединится к нам, то пишите в телеграмм @lopati или @Benecyela.',
        'software': 'https://drive.google.com/file/d/1sa1BD_6AtD-yXG95UWBYNfDPsshuiewx/view?usp=drive_link'
    }
    
    for page_name, content in pages.items():
        if not PageContent.query.filter_by(page_name=page_name).first():
            page = PageContent(page_name=page_name, content=content)
            db.session.add(page)
    
    # Создаем админа, если его нет
    if not User.query.filter_by(username='admin').first():
        admin = User(
            username='admin',
            password=generate_password_hash('admin'),
            role='Главная модерация',
            balance=0.0
        )
        db.session.add(admin)
    
    db.session.commit()

# Главная страница
@app.route('/')
def index():
    return render_template('index.html')

# Страница "О нас"
@app.route('/about')
def about():
    content = PageContent.query.filter_by(page_name='about').first()
    return render_template('page.html', title='О нас', content=content.content)

# Страница "Контакты"
@app.route('/contacts')
def contacts():
    content = PageContent.query.filter_by(page_name='contacts').first()
    return render_template('page.html', title='Контакты', content=content.content)

# Страница "ПО"
@app.route('/software')
def software():
    content = PageContent.query.filter_by(page_name='software').first()
    return render_template('software.html', title='ПО', link=content.content)

# Страница "Профиль"
@app.route('/profile')
@login_required
def profile():
    user = User.query.get(session['user_id'])
    return render_template('profile.html', user=user)

# Регистрация
@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        if User.query.filter_by(username=username).first():
            flash('Имя пользователя уже занято', 'danger')
            return redirect(url_for('register'))
        
        new_user = User(
            username=username,
            password=generate_password_hash(password)
        )
        
        db.session.add(new_user)
        db.session.commit()
        
        flash('Регистрация прошла успешно! Теперь войдите в систему', 'success')
        return redirect(url_for('login'))
    
    return render_template('register.html')

# Авторизация
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        user = User.query.filter_by(username=username).first()
        
        if user and check_password_hash(user.password, password):
            session['user_id'] = user.id
            flash('Вы успешно вошли!', 'success')
            return redirect(url_for('profile'))
        else:
            flash('Неверное имя пользователя или пароль', 'danger')
    
    return render_template('login.html')

# Выход
@app.route('/logout')
def logout():
    session.pop('user_id', None)
    flash('Вы вышли из системы', 'info')
    return redirect(url_for('index'))

# Админ-панель - управление пользователями
@app.route('/admin/users')
@admin_required
def admin_users():
    users = User.query.all()
    return render_template('admin_users.html', users=users, roles=ROLES)

# Обновление пользователя
@app.route('/admin/update_user', methods=['POST'])
@admin_required
def update_user():
    user_id = request.form['user_id']
    new_role = request.form['role']
    new_balance = float(request.form['balance'])
    
    user = User.query.get(user_id)
    if user:
        user.role = new_role
        user.balance = new_balance
        db.session.commit()
        flash('Данные пользователя обновлены', 'success')
    else:
        flash('Пользователь не найден', 'danger')
    
    return redirect(url_for('admin_users'))

# Админ-панель - управление контентом
@app.route('/admin/content')
@admin_required
def admin_content():
    pages = PageContent.query.all()
    return render_template('admin_content.html', pages=pages)

# Обновление контента
@app.route('/admin/update_content', methods=['POST'])
@admin_required
def update_content():
    page_id = request.form['page_id']
    new_content = request.form['content']
    
    page = PageContent.query.get(page_id)
    if page:
        page.content = new_content
        db.session.commit()
        flash('Контент страницы обновлен', 'success')
    else:
        flash('Страница не найдена', 'danger')
    
    return redirect(url_for('admin_content'))

# Шаблоны
# base.html
base_template = """
<!DOCTYPE html>
<html lang="ru">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{{ title }} | Turkish Airlines Community</title>
    <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet">
    <style>
        body {
            background-color: #f8f9fa;
            background-image: url('https://images.unsplash.com/photo-1436491865332-7a61a109cc05?ixlib=rb-4.0.3&ixid=M3wxMjA3fDB8MHxwaG90by1wYWdlfHx8fGVufDB8fHx8fA%3D%3D&auto=format&fit=crop&w=1200&q=80');
            background-size: cover;
            background-attachment: fixed;
            background-position: center;
        }
        .navbar {
            background-color: rgba(0, 30, 60, 0.9);
        }
        .card {
            background-color: rgba(255, 255, 255, 0.95);
            border-radius: 15px;
            box-shadow: 0 4px 8px rgba(0,0,0,0.1);
        }
        .container {
            padding-top: 20px;
            padding-bottom: 50px;
        }
        .footer {
            background-color: rgba(0, 30, 60, 0.9);
            color: white;
            padding: 20px 0;
            margin-top: 30px;
        }
        .nav-link {
            color: white !important;
            font-weight: 500;
        }
        .nav-link:hover {
            color: #ffc107 !important;
        }
        .btn-primary {
            background-color: #e30a17;
            border-color: #d00a16;
        }
        .btn-primary:hover {
            background-color: #c00913;
            border-color: #b00812;
        }
    </style>
</head>
<body>
    <nav class="navbar navbar-expand-lg navbar-dark">
        <div class="container">
            <a class="navbar-brand" href="/">
                <img src="https://upload.wikimedia.org/wikipedia/commons/thumb/2/22/Turkish_Airlines_logo_2019_compact.svg/300px-Turkish_Airlines_logo_2019_compact.svg.png" 
                     height="40" alt="Turkish Airlines">
            </a>
            <button class="navbar-toggler" type="button" data-bs-toggle="collapse" data-bs-target="#navbarNav">
                <span class="navbar-toggler-icon"></span>
            </button>
            <div class="collapse navbar-collapse" id="navbarNav">
                <ul class="navbar-nav me-auto">
                    <li class="nav-item">
                        <a class="nav-link" href="/about">О нас</a>
                    </li>
                    <li class="nav-item">
                        <a class="nav-link" href="/contacts">Контакты</a>
                    </li>
                    <li class="nav-item">
                        <a class="nav-link" href="/software">ПО</a>
                    </li>
                    {% if 'user_id' in session %}
                    <li class="nav-item">
                        <a class="nav-link" href="/profile">Профиль</a>
                    </li>
                    {% endif %}
                </ul>
                <ul class="navbar-nav">
                    {% if 'user_id' in session %}
                        {% if user_role in ['Средняя модерация', 'Главная модерация'] %}
                        <li class="nav-item">
                            <a class="nav-link" href="/admin/users">Админ-панель</a>
                        </li>
                        {% endif %}
                        <li class="nav-item">
                            <a class="nav-link" href="/logout">Выйти</a>
                        </li>
                    {% else %}
                        <li class="nav-item">
                            <a class="nav-link" href="/login">Войти</a>
                        </li>
                        <li class="nav-item">
                            <a class="nav-link" href="/register">Регистрация</a>
                        </li>
                    {% endif %}
                </ul>
            </div>
        </div>
    </nav>

    <div class="container">
        {% with messages = get_flashed_messages(with_categories=true) %}
            {% if messages %}
                {% for category, message in messages %}
                    <div class="alert alert-{{ category }} alert-dismissible fade show" role="alert">
                        {{ message }}
                        <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
                    </div>
                {% endfor %}
            {% endif %}
        {% endwith %}
        
        {% block content %}{% endblock %}
    </div>

    <footer class="footer">
        <div class="container text-center">
            <p>&copy; 2023 Turkish Airlines Community. Все права защищены.</p>
        </div>
    </footer>

    <script src="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/js/bootstrap.bundle.min.js"></script>
</body>
</html>
"""

# index.html
index_template = """
{% extends "base.html" %}
{% set title = "Главная" %}
{% set user_role = session.get('role', '') %}

{% block content %}
<div class="row justify-content-center">
    <div class="col-md-8">
        <div class="card">
            <div class="card-body text-center">
                <h1 class="card-title">Добро пожаловать в Turkish Airlines Community!</h1>
                <p class="card-text">
                    Присоединяйтесь к нашему сообществу авиаэнтузиастов и участвуйте в захватывающих перелётах
                </p>
                <div class="mt-4">
                    <img src="https://images.unsplash.com/photo-1556388158-158ea5ccacbd?ixlib=rb-4.0.3&auto=format&fit=crop&w=800&q=80" 
                         class="img-fluid rounded" alt="Turkish Airlines">
                </div>
            </div>
        </div>
    </div>
</div>
{% endblock %}
"""

# page.html
page_template = """
{% extends "base.html" %}
{% set user_role = session.get('role', '') %}

{% block content %}
<div class="row justify-content-center">
    <div class="col-md-8">
        <div class="card">
            <div class="card-header">
                <h2>{{ title }}</h2>
            </div>
            <div class="card-body">
                {{ content|safe }}
            </div>
        </div>
    </div>
</div>
{% endblock %}
"""

# software.html
software_template = """
{% extends "base.html" %}
{% set user_role = session.get('role', '') %}

{% block content %}
<div class="row justify-content-center">
    <div class="col-md-8">
        <div class="card">
            <div class="card-header">
                <h2>Пилотское ПО</h2>
            </div>
            <div class="card-body text-center">
                <p>Скачайте наш пилотский клиент для участия в полётах:</p>
                <a href="{{ link }}" class="btn btn-primary btn-lg" target="_blank">
                    Скачать пилотский клиент
                </a>
                <div class="mt-4">
                    <img src="https://images.unsplash.com/photo-1573449595341-f5ed4359d7cc?ixlib=rb-4.0.3&auto=format&fit=crop&w=800&q=80" 
                         class="img-fluid rounded" alt="Flight Software">
                </div>
            </div>
        </div>
    </div>
</div>
{% endblock %}
"""

# profile.html
profile_template = """
{% extends "base.html" %}
{% set title = "Профиль" %}
{% set user_role = session.get('role', '') %}

{% block content %}
<div class="row justify-content-center">
    <div class="col-md-8">
        <div class="card">
            <div class="card-header">
                <h2>Ваш профиль</h2>
            </div>
            <div class="card-body">
                <div class="row mb-4">
                    <div class="col-md-4 text-center">
                        <img src="https://via.placeholder.com/150" class="img-fluid rounded-circle" alt="Avatar">
                    </div>
                    <div class="col-md-8">
                        <h3>{{ user.username }}</h3>
                        <p><strong>Роль:</strong> {{ user.role }}</p>
                        <p><strong>Баланс:</strong> {{ user.balance }} ₽</p>
                    </div>
                </div>
                
                <div class="card">
                    <div class="card-header">
                        <h4>Статистика полетов</h4>
                    </div>
                    <div class="card-body">
                        <div class="row text-center">
                            <div class="col-md-4">
                                <h5>Всего полетов</h5>
                                <p class="display-6">12</p>
                            </div>
                            <div class="col-md-4">
                                <h5>Часов налета</h5>
                                <p class="display-6">45:22</p>
                            </div>
                            <div class="col-md-4">
                                <h5>Рейтинг</h5>
                                <p class="display-6">4.8/5</p>
                            </div>
                        </div>
                    </div>
                </div>
            </div>
        </div>
    </div>
</div>
{% endblock %}
"""

# register.html
register_template = """
{% extends "base.html" %}
{% set title = "Регистрация" %}
{% set user_role = session.get('role', '') %}

{% block content %}
<div class="row justify-content-center">
    <div class="col-md-6">
        <div class="card">
            <div class="card-header">
                <h2>Регистрация</h2>
            </div>
            <div class="card-body">
                <form method="POST">
                    <div class="mb-3">
                        <label for="username" class="form-label">Имя пользователя</label>
                        <input type="text" class="form-control" id="username" name="username" required>
                    </div>
                    <div class="mb-3">
                        <label for="password" class="form-label">Пароль</label>
                        <input type="password" class="form-control" id="password" name="password" required>
                    </div>
                    <button type="submit" class="btn btn-primary w-100">Зарегистрироваться</button>
                </form>
                <div class="mt-3 text-center">
                    Уже есть аккаунт? <a href="/login">Войти</a>
                </div>
            </div>
        </div>
    </div>
</div>
{% endblock %}
"""

# login.html
login_template = """
{% extends "base.html" %}
{% set title = "Авторизация" %}
{% set user_role = session.get('role', '') %}

{% block content %}
<div class="row justify-content-center">
    <div class="col-md-6">
        <div class="card">
            <div class="card-header">
                <h2>Вход в систему</h2>
            </div>
            <div class="card-body">
                <form method="POST">
                    <div class="mb-3">
                        <label for="username" class="form-label">Имя пользователя</label>
                        <input type="text" class="form-control" id="username" name="username" required>
                    </div>
                    <div class="mb-3">
                        <label for="password" class="form-label">Пароль</label>
                        <input type="password" class="form-control" id="password" name="password" required>
                    </div>
                    <button type="submit" class="btn btn-primary w-100">Войти</button>
                </form>
                <div class="mt-3 text-center">
                    Нет аккаунта? <a href="/register">Зарегистрироваться</a>
                </div>
            </div>
        </div>
    </div>
</div>
{% endblock %}
"""

# admin_users.html
admin_users_template = """
{% extends "base.html" %}
{% set title = "Управление пользователями" %}
{% set user_role = session.get('role', '') %}

{% block content %}
<div class="container">
    <h1 class="mb-4">Управление пользователями</h1>
    
    <div class="card mb-4">
        <div class="card-header">
            <h3>Список пользователей</h3>
        </div>
        <div class="card-body">
            <div class="table-responsive">
                <table class="table table-striped">
                    <thead>
                        <tr>
                            <th>ID</th>
                            <th>Имя пользователя</th>
                            <th>Роль</th>
                            <th>Баланс</th>
                            <th>Действия</th>
                        </tr>
                    </thead>
                    <tbody>
                        {% for user in users %}
                        <tr>
                            <td>{{ user.id }}</td>
                            <td>{{ user.username }}</td>
                            <td>
                                <form method="POST" action="/admin/update_user" class="d-inline">
                                    <input type="hidden" name="user_id" value="{{ user.id }}">
                                    <select name="role" class="form-select form-select-sm">
                                        {% for role in roles %}
                                        <option value="{{ role }}" {% if user.role == role %}selected{% endif %}>
                                            {{ role }}
                                        </option>
                                        {% endfor %}
                                    </select>
                            </td>
                            <td>
                                    <input type="number" step="0.01" name="balance" 
                                           value="{{ user.balance }}" class="form-control form-control-sm">
                            </td>
                            <td>
                                    <button type="submit" class="btn btn-sm btn-primary">Обновить</button>
                                </form>
                            </td>
                        </tr>
                        {% endfor %}
                    </tbody>
                </table>
            </div>
        </div>
    </div>
</div>
{% endblock %}
"""

# admin_content.html
admin_content_template = """
{% extends "base.html" %}
{% set title = "Управление контентом" %}
{% set user_role = session.get('role', '') %}

{% block content %}
<div class="container">
    <h1 class="mb-4">Управление контентом страниц</h1>
    
    <div class="card">
        <div class="card-header">
            <h3>Редактирование страниц</h3>
        </div>
        <div class="card-body">
            {% for page in pages %}
            <div class="mb-4">
                <h4>{{ page.page_name|capitalize }}</h4>
                <form method="POST" action="/admin/update_content">
                    <input type="hidden" name="page_id" value="{{ page.id }}">
                    <div class="mb-3">
                        <textarea name="content" class="form-control" rows="5">{{ page.content }}</textarea>
                    </div>
                    <button type="submit" class="btn btn-primary">Обновить контент</button>
                </form>
            </div>
            <hr>
            {% endfor %}
        </div>
    </div>
</div>
{% endblock %}
"""

# Создаем шаблоны
app.jinja_env.cache = {}
app.jinja_env.template_cache = {}

@app.context_processor
def inject_user_role():
    if 'user_id' in session:
        user = User.query.get(session['user_id'])
        return {'user_role': user.role}
    return {'user_role': ''}

# Регистрируем шаблоны
app.add_template_global('render_template', name='render_template')
app.add_template('base.html', base_template)
app.add_template('index.html', index_template)
app.add_template('page.html', page_template)
app.add_template('software.html', software_template)
app.add_template('profile.html', profile_template)
app.add_template('register.html', register_template)
app.add_template('login.html', login_template)
app.add_template('admin_users.html', admin_users_template)
app.add_template('admin_content.html', admin_content_template)

# Инициализация базы данных
with app.app_context():
    db.create_all()
    create_initial_data()

if __name__ == '__main__':
    app.run(debug=True)