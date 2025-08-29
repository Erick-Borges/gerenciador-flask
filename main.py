from flask import Flask, render_template, redirect, url_for, request, flash, abort
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, login_user, logout_user, login_required, current_user, UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
from forms import RegisterForm, LoginForm, EventForm

app = Flask(__name__)
app.config['SECRET_KEY'] = 'troque-esta-chave'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///app.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

# --------- MODELOS ---------
class User(db.Model, UserMixin):
    id       = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(120), nullable=False)
    email    = db.Column(db.String(120), unique=True, nullable=False)
    password = db.Column(db.String(255), nullable=False)
    events   = db.relationship('Event', backref='owner', lazy=True)

class Event(db.Model):
    id          = db.Column(db.Integer, primary_key=True)
    title       = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    start_at    = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    end_at      = db.Column(db.DateTime)
    created_at  = db.Column(db.DateTime, default=datetime.utcnow)
    user_id     = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)

# --------- LOGIN MANAGER ---------
login_manager = LoginManager(app)
login_manager.login_view = 'login'
login_manager.login_message = 'Faça login para acessar esta página.'

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# --------- ROTAS ---------
@app.route('/')
def index():
    return redirect(url_for('dashboard'))

@app.route('/register', methods=['GET', 'POST'])
def register():
    form = RegisterForm()
    if request.method == 'POST' and form.validate_on_submit():
        username = form.username.data
        email = request.form.get('email') or f'{username}@exemplo.com'
        password = form.password.data

        if User.query.filter_by(email=email).first():
            flash('E-mail já cadastrado.', 'warning')
            return redirect(url_for('register'))

        user = User(username=username, email=email, password=generate_password_hash(password))
        db.session.add(user)
        db.session.commit()
        flash('Conta criada! Faça login.', 'success')
        return redirect(url_for('login'))
    return render_template('register.html', form=form)

@app.route('/login', methods=['GET', 'POST'])
def login():
    form = LoginForm()
    if request.method == 'POST' and form.validate_on_submit():
        user = User.query.filter_by(email=form.email.data).first()
        if user and check_password_hash(user.password, form.password.data):
            login_user(user)
            flash('Login realizado!', 'success')
            next_page = request.args.get('next')
            return redirect(next_page or url_for('dashboard'))
        flash('E-mail ou senha inválidos.', 'danger')
    return render_template('login.html', form=form)

@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('Você saiu.', 'info')
    return redirect(url_for('login'))

@app.route('/dashboard')
@login_required
def dashboard():
    events = Event.query.order_by(Event.start_at.desc()).all()
    return render_template('dashboard.html', events=events)

@app.route('/profile')
@login_required
def profile():
    my_events = Event.query.filter_by(user_id=current_user.id).order_by(Event.start_at.desc()).all()
    return render_template('profile.html', events=my_events)

@app.route('/events/new', methods=['GET', 'POST'])
@login_required
def create_event():
    form = EventForm()
    if request.method == 'POST' and form.validate_on_submit():
        event = Event(
            title=form.title.data,
            description=form.description.data,
            start_at=form.start_at.data,
            end_at=form.end_at.data,
            user_id=current_user.id
        )
        db.session.add(event)
        db.session.commit()
        flash('Evento criado!', 'success')
        return redirect(url_for('profile'))
    return render_template('event_form.html', form=form, title='Novo Evento')

def ensure_owner(event: Event):
    if event.user_id != current_user.id:
        abort(403)

@app.route('/events/<int:event_id>/edit', methods=['GET', 'POST'])
@login_required
def edit_event(event_id):
    event = Event.query.get_or_404(event_id)
    ensure_owner(event)
    form = EventForm(obj=event)
    if request.method == 'POST' and form.validate_on_submit():
        event.title = form.title.data
        event.description = form.description.data
        event.start_at = form.start_at.data
        event.end_at = form.end_at.data
        db.session.commit()
        flash('Evento atualizado!', 'success')
        return redirect(url_for('profile'))
    return render_template('event_form.html', form=form, title='Editar Evento')

@app.route('/events/<int:event_id>/delete', methods=['POST'])
@login_required
def delete_event(event_id):
    event = Event.query.get_or_404(event_id)
    ensure_owner(event)
    db.session.delete(event)
    db.session.commit()
    flash('Evento apagado.', 'info')
    return redirect(url_for('profile'))

# --------- INICIALIZAÇÃO ---------
with app.app_context():
    db.create_all()

if __name__ == '__main__':
    app.run(debug=True)
