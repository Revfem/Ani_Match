import os
import uuid
from datetime import datetime
from io import BytesIO

from flask import (Flask, render_template, redirect, url_for, request, flash,abort)
from flask_sqlalchemy import SQLAlchemy
from flask_login import (LoginManager, UserMixin, login_user, login_required,
                         logout_user, current_user)
from flask_wtf import CSRFProtect
from werkzeug.security import generate_password_hash, check_password_hash
from PIL import Image

# --------------------------------------------------------------------------
# CONFIG
# --------------------------------------------------------------------------
BASE_DIR = os.path.abspath(os.path.dirname(__file__))
UPLOAD_FOLDER = os.path.join(BASE_DIR, 'static', 'uploads')
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp'}
MAX_IMAGE_BYTES = 500 * 1024          # 500KB - cerinta non-functionala
MAX_IMAGE_DIMENSION = 1200            # px - latura maxima dupa redimensionare

app = Flask(__name__)
app.config['SECRET_KEY'] = 'secure-key-for-csrf-protection'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///animatch.db'
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 8 * 1024 * 1024  # 8MB upload brut acceptat

# --- Email (F6). Trimiterea reala e optionala: daca nu e configurat,
# notificarile se salveaza doar in baza de date (modul "consola"). ---
app.config['MAIL_ENABLED'] = False     # pune True + completeaza datele de mai jos
app.config['MAIL_SERVER'] = 'smtp.gmail.com'
app.config['MAIL_PORT'] = 587
app.config['MAIL_USERNAME'] = ''
app.config['MAIL_PASSWORD'] = ''
app.config['MAIL_SENDER'] = 'noreply@animatch.ro'

os.makedirs(UPLOAD_FOLDER, exist_ok=True)

db = SQLAlchemy(app)
csrf = CSRFProtect(app)

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'
login_manager.login_message = 'Trebuie sa fii autentificat pentru a accesa aceasta pagina.'


# --------------------------------------------------------------------------
# DATABASE MODELS
# --------------------------------------------------------------------------
class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(100), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    role = db.Column(db.String(20), nullable=False)  # Adopter, Provider, Admin
    is_verified = db.Column(db.Boolean, default=True)  # adapost verificat de admin
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    animals = db.relationship('Animal', backref='provider', lazy=True)


class Animal(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    species = db.Column(db.String(50), nullable=False)
    sex = db.Column(db.String(10))                  # Mascul / Femela
    age = db.Column(db.String(50))                  # ex: "2 ani"
    size = db.Column(db.String(50), nullable=False)
    energy = db.Column(db.String(50), nullable=False)
    city = db.Column(db.String(80))
    good_with_kids = db.Column(db.Boolean, default=False)
    is_vaccinated = db.Column(db.Boolean, default=False)
    is_sterilized = db.Column(db.Boolean, default=False)
    microchip = db.Column(db.String(50))
    story = db.Column(db.Text)
    image = db.Column(db.String(200))               # nume fisier in static/uploads
    status = db.Column(db.String(20), default='Available')  # Available / Adopted
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    provider_id = db.Column(db.Integer, db.ForeignKey('user.id'))

    requests = db.relationship('AdoptionRequest', backref='animal',
                               lazy=True, cascade='all, delete-orphan')


class AdoptionRequest(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    animal_id = db.Column(db.Integer, db.ForeignKey('animal.id'))
    adopter_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    experience = db.Column(db.Text, nullable=False)
    housing = db.Column(db.String(100))             # tip locuinta
    free_time = db.Column(db.String(100))           # timp liber
    status = db.Column(db.String(20), default='Pending')  # Pending/Approved/Rejected
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    adopter = db.relationship('User', foreign_keys=[adopter_id])


class Favorite(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    animal_id = db.Column(db.Integer, db.ForeignKey('animal.id'))

    animal = db.relationship('Animal')


class SavedAlert(db.Model):
    """F6: criterii de cautare salvate pentru notificari email."""
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    species = db.Column(db.String(50))
    size = db.Column(db.String(50))
    city = db.Column(db.String(80))

    user = db.relationship('User')


class Notification(db.Model):
    """Jurnal de notificari (F5 status, F6 animale noi)."""
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    message = db.Column(db.Text, nullable=False)
    is_read = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class Message(db.Model):
    """Chat simplu intre adoptator si furnizor, legat de un animal."""
    id = db.Column(db.Integer, primary_key=True)
    animal_id = db.Column(db.Integer, db.ForeignKey('animal.id'))
    sender_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    receiver_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    body = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    sender = db.relationship('User', foreign_keys=[sender_id])
    animal = db.relationship('Animal')


@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


# Context processor: numarul de notificari necitite, disponibil in toate template-urile
@app.context_processor
def inject_globals():
    unread = 0
    if current_user.is_authenticated:
        unread = Notification.query.filter_by(
            user_id=current_user.id, is_read=False).count()
    return dict(unread_notifications=unread)


# --------------------------------------------------------------------------
# HELPERS
# --------------------------------------------------------------------------
def _norm(text):
    """Normalizeaza text: minuscule + fara diacritice, pentru cautare."""
    import unicodedata
    text = unicodedata.normalize('NFKD', text or '')
    text = ''.join(c for c in text if not unicodedata.combining(c))
    return text.lower().strip()


def allowed_file(filename):
    return ('.' in filename and
            filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS)


def process_and_save_image(file_storage):
    """Redimensioneaza si comprima imaginea sub 500KB. Returneaza numele fisierului."""
    if not file_storage or file_storage.filename == '':
        return None
    if not allowed_file(file_storage.filename):
        raise ValueError('Format de imagine neacceptat.')

    img = Image.open(file_storage.stream)
    if img.mode in ('RGBA', 'P'):
        img = img.convert('RGB')

    # redimensionare pastrand proportiile
    img.thumbnail((MAX_IMAGE_DIMENSION, MAX_IMAGE_DIMENSION))

    # comprimare iterativa pana sub 500KB
    quality = 85
    buffer = BytesIO()
    img.save(buffer, format='JPEG', quality=quality, optimize=True)
    while buffer.tell() > MAX_IMAGE_BYTES and quality > 25:
        quality -= 10
        buffer = BytesIO()
        img.save(buffer, format='JPEG', quality=quality, optimize=True)

    filename = f"{uuid.uuid4().hex}.jpg"
    path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
    with open(path, 'wb') as f:
        f.write(buffer.getvalue())
    return filename


def notify(user_id, message):
    """Creeaza o notificare interna si (optional) trimite email."""
    n = Notification(user_id=user_id, message=message)
    db.session.add(n)
    db.session.commit()
    if app.config['MAIL_ENABLED']:
        user = User.query.get(user_id)
        if user:
            _send_email(user.email, 'Notificare AniMatch', message)


def _send_email(to, subject, body):
    """Trimitere email reala via SMTP. Esecul nu blocheaza aplicatia."""
    try:
        import smtplib
        from email.mime.text import MIMEText
        msg = MIMEText(body, 'plain', 'utf-8')
        msg['Subject'] = subject
        msg['From'] = app.config['MAIL_SENDER']
        msg['To'] = to
        with smtplib.SMTP(app.config['MAIL_SERVER'], app.config['MAIL_PORT']) as s:
            s.starttls()
            s.login(app.config['MAIL_USERNAME'], app.config['MAIL_PASSWORD'])
            s.send_message(msg)
    except Exception as e:
        print(f"[EMAIL EROARE] {e}")


def check_alerts_for_new_animal(animal):
    """F6: la adaugarea unui animal, cauta alertele care se potrivesc si notifica."""
    alerts = SavedAlert.query.all()
    for alert in alerts:
        if alert.species and alert.species.lower() != animal.species.lower():
            continue
        if alert.size and alert.size != animal.size:
            continue
        if alert.city and alert.city.lower() not in (animal.city or '').lower():
            continue
        notify(alert.user_id,
               f"Un animal nou care iti poate placea a fost adaugat: {animal.name} "
               f"({animal.species}, {animal.city or 'oras nespecificat'}). "
               f"Vezi profilul: /animal/{animal.id}")


# --------------------------------------------------------------------------
# ROUTES - PUBLIC / F2 FILTERING
# --------------------------------------------------------------------------
@app.route('/')
def index():
    species = request.args.get('species', '').strip()
    size = request.args.get('size', '').strip()
    energy = request.args.get('energy', '').strip()
    city = request.args.get('city', '').strip()
    kids = request.args.get('kids', '').strip()

    query = Animal.query.filter_by(status='Available')
    if size:
        query = query.filter_by(size=size)
    if energy:
        query = query.filter_by(energy=energy)
    if kids == 'yes':
        query = query.filter_by(good_with_kids=True)

    animals = query.order_by(Animal.created_at.desc()).all()

    # Filtrare text insensibila la diacritice (SQLite ilike nu le trateaza)
    if species:
        animals = [a for a in animals
                   if _norm(species) in _norm(a.species)]
    if city:
        animals = [a for a in animals
                   if a.city and _norm(city) in _norm(a.city)]

    fav_ids = set()
    if current_user.is_authenticated:
        fav_ids = {f.animal_id for f in
                   Favorite.query.filter_by(user_id=current_user.id).all()}

    return render_template('index.html', animals=animals, fav_ids=fav_ids,
                           filters=request.args)


@app.route('/animal/<int:animal_id>')
def animal_detail(animal_id):
    """UC1.6: pagina publica unica pentru fiecare animal."""
    animal = Animal.query.get_or_404(animal_id)
    is_fav = False
    if current_user.is_authenticated:
        is_fav = Favorite.query.filter_by(
            user_id=current_user.id, animal_id=animal_id).first() is not None
    return render_template('animal_detail.html', animal=animal, is_fav=is_fav)


# --------------------------------------------------------------------------
# ROUTES - F3 AUTH
# --------------------------------------------------------------------------
@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        name = request.form['name']
        email = request.form['email']
        password = request.form['password']
        confirm = request.form.get('confirm', '')
        role = request.form['role']

        if 'gdpr' not in request.form:
            flash('Trebuie sa accepti termenii GDPR pentru a continua.', 'danger')
            return redirect(url_for('register'))
        if password != confirm:
            flash('Parolele nu coincid.', 'danger')
            return redirect(url_for('register'))
        if len(password) < 6:
            flash('Parola trebuie sa aiba cel putin 6 caractere.', 'danger')
            return redirect(url_for('register'))
        if User.query.filter_by(email=email).first():
            flash('Acest email este deja inregistrat.', 'danger')
            return redirect(url_for('register'))

        new_user = User(
            name=name, email=email,
            password=generate_password_hash(password, method='pbkdf2:sha256'),
            role=role,
            is_verified=True,#(role == 'Adopter'),
        )
        db.session.add(new_user)
        db.session.commit()
        if role == 'Provider':
            flash('Cont creat! Adapostul tau va fi verificat de un moderator inainte '
                  'de a putea publica animale.', 'success')
        else:
            flash('Cont creat cu succes! Te poti autentifica.', 'success')
        return redirect(url_for('login'))
    return render_template('register.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        user = User.query.filter_by(email=request.form['email']).first()
        if user and check_password_hash(user.password, request.form['password']):
            login_user(user)
            return redirect(url_for('index'))
        flash('Email sau parola incorecte.', 'danger')
    return render_template('login.html')


@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('index'))


# --------------------------------------------------------------------------
# ROUTES - F1 POST ANIMAL
# --------------------------------------------------------------------------
@app.route('/add', methods=['GET', 'POST'])
@login_required
def add_animal():
    if current_user.role != 'Provider':
        flash('Doar adaposturile/furnizorii pot adauga animale.', 'danger')
        return redirect(url_for('index'))
    if not current_user.is_verified:
        flash('Contul tau de furnizor nu a fost inca verificat de un moderator.',
              'warning')
        return redirect(url_for('index'))

    if request.method == 'POST':
        try:
            image_name = process_and_save_image(request.files.get('image'))
        except ValueError as e:
            flash(str(e), 'danger')
            return redirect(url_for('add_animal'))

        animal = Animal(
            name=request.form['name'],
            species=request.form['species'],
            sex=request.form.get('sex'),
            age=request.form.get('age'),
            size=request.form['size'],
            energy=request.form['energy'],
            city=request.form.get('city'),
            good_with_kids='good_with_kids' in request.form,
            is_vaccinated='is_vaccinated' in request.form,
            is_sterilized='is_sterilized' in request.form,
            microchip=request.form.get('microchip'),
            story=request.form.get('story'),
            image=image_name,
            provider_id=current_user.id,
        )
        db.session.add(animal)
        db.session.commit()

        check_alerts_for_new_animal(animal)  # F6

        flash('Animalul a fost publicat cu succes!', 'success')
        return redirect(url_for('my_animals'))
    return render_template('add.html')


@app.route('/my-animals')
@login_required
def my_animals():
    if current_user.role != 'Provider':
        return redirect(url_for('index'))
    animals = Animal.query.filter_by(provider_id=current_user.id)\
        .order_by(Animal.created_at.desc()).all()
    return render_template('my_animals.html', animals=animals)


# --------------------------------------------------------------------------
# ROUTES - F4 ADOPTION REQUEST
# --------------------------------------------------------------------------
@app.route('/adopt/<int:animal_id>', methods=['GET', 'POST'])
@login_required
def submit_request(animal_id):
    animal = Animal.query.get_or_404(animal_id)
    if current_user.role != 'Adopter':
        flash('Doar adoptatorii pot trimite cereri de adoptie.', 'danger')
        return redirect(url_for('animal_detail', animal_id=animal_id))

    if request.method == 'POST':
        new_request = AdoptionRequest(
            animal_id=animal_id,
            adopter_id=current_user.id,
            experience=request.form.get('experience', 'Fara detalii.'),
            housing=request.form.get('housing'),
            free_time=request.form.get('free_time'),
        )
        db.session.add(new_request)
        db.session.commit()
        notify(animal.provider_id,
               f"Cerere noua de adoptie pentru {animal.name} de la {current_user.name}.")
        flash('Cererea de adoptie a fost trimisa cu succes!', 'success')
        return redirect(url_for('animal_detail', animal_id=animal_id))

    return render_template('adopt.html', animal=animal)


# --------------------------------------------------------------------------
# ROUTES - F5 DASHBOARD
# --------------------------------------------------------------------------
@app.route('/dashboard')
@login_required
def dashboard():
    if current_user.role != 'Provider':
        flash('Acces restrictionat.', 'danger')
        return redirect(url_for('index'))
    requests_received = (db.session.query(AdoptionRequest)
                         .join(Animal)
                         .filter(Animal.provider_id == current_user.id)
                         .order_by(AdoptionRequest.created_at.desc())
                         .all())
    return render_template('dashboard.html', requests=requests_received)


@app.route('/status/<int:request_id>/<string:status>', methods=['POST'])
@login_required
def update_status(request_id, status):
    if status not in ('Approved', 'Rejected', 'Pending'):
        abort(400)
    req = AdoptionRequest.query.get_or_404(request_id)
    if req.animal.provider_id != current_user.id:
        abort(403)
    req.status = status
    db.session.commit()
    notify(req.adopter_id,
           f"Cererea ta de adoptie pentru {req.animal.name} a fost {status}.")
    flash(f'Cererea a fost actualizata: {status}.', 'info')
    return redirect(url_for('dashboard'))


# --------------------------------------------------------------------------
# ROUTES - F6 SAVED ALERTS + NOTIFICATIONS
# --------------------------------------------------------------------------
@app.route('/save-alert', methods=['POST'])
@login_required
def save_alert():
    alert = SavedAlert(
        user_id=current_user.id,
        species=request.form.get('species', '').strip() or None,
        size=request.form.get('size', '').strip() or None,
        city=request.form.get('city', '').strip() or None,
    )
    db.session.add(alert)
    db.session.commit()
    flash('Alerta salvata! Vei fi notificat cand apar animale care se potrivesc.',
          'success')
    return redirect(url_for('index'))


@app.route('/notifications')
@login_required
def notifications():
    notes = Notification.query.filter_by(user_id=current_user.id)\
        .order_by(Notification.created_at.desc()).all()
    for n in notes:
        n.is_read = True
    db.session.commit()
    return render_template('notifications.html', notes=notes)


# --------------------------------------------------------------------------
# ROUTES - FAVORITES
# --------------------------------------------------------------------------
@app.route('/favorite/<int:animal_id>', methods=['POST'])
@login_required
def toggle_favorite(animal_id):
    fav = Favorite.query.filter_by(user_id=current_user.id,
                                   animal_id=animal_id).first()
    if fav:
        db.session.delete(fav)
    else:
        db.session.add(Favorite(user_id=current_user.id, animal_id=animal_id))
    db.session.commit()
    return redirect(request.referrer or url_for('index'))


@app.route('/favorites')
@login_required
def favorites():
    favs = Favorite.query.filter_by(user_id=current_user.id).all()
    return render_template('favorites.html', favorites=favs)


# --------------------------------------------------------------------------
# ROUTES - CHAT
# --------------------------------------------------------------------------
@app.route('/chat/<int:animal_id>', methods=['GET', 'POST'])
@login_required
def chat(animal_id):
    animal = Animal.query.get_or_404(animal_id)
    if current_user.id == animal.provider_id:
        other_id = request.args.get('with', type=int)
        if not other_id:
            flash('Selecteaza un utilizator din mesajele primite.', 'warning')
            return redirect(url_for('inbox'))
    else:
        other_id = animal.provider_id

    if request.method == 'POST':
        body = request.form.get('body', '').strip()
        if body:
            msg = Message(animal_id=animal_id, sender_id=current_user.id,
                          receiver_id=other_id, body=body)
            db.session.add(msg)
            db.session.commit()
            notify(other_id, f"Mesaj nou despre {animal.name} de la {current_user.name}.")
        return redirect(url_for('chat', animal_id=animal_id, **{'with': other_id}))

    msgs = (Message.query
            .filter(Message.animal_id == animal_id)
            .filter(((Message.sender_id == current_user.id) &
                     (Message.receiver_id == other_id)) |
                    ((Message.sender_id == other_id) &
                     (Message.receiver_id == current_user.id)))
            .order_by(Message.created_at.asc()).all())
    other = User.query.get(other_id)
    return render_template('chat.html', animal=animal, messages=msgs, other=other)


@app.route('/inbox')
@login_required
def inbox():
    msgs = (Message.query
            .filter((Message.sender_id == current_user.id) |
                    (Message.receiver_id == current_user.id))
            .order_by(Message.created_at.desc()).all())
    convos = {}
    for m in msgs:
        other_id = m.receiver_id if m.sender_id == current_user.id else m.sender_id
        key = (m.animal_id, other_id)
        if key not in convos:
            convos[key] = {
                'animal': m.animal,
                'other': User.query.get(other_id),
                'last': m,
            }
    return render_template('inbox.html', convos=convos.values())


# --------------------------------------------------------------------------
# ROUTES - ADMIN / MODERATOR
# --------------------------------------------------------------------------
@app.route('/admin')
@login_required
def admin_panel():
    if current_user.role != 'Admin':
        abort(403)
    pending = User.query.filter_by(role='Provider', is_verified=False).all()
    all_providers = User.query.filter_by(role='Provider').all()
    return render_template('admin.html', pending=pending,
                           all_providers=all_providers)


@app.route('/admin/verify/<int:user_id>', methods=['POST'])
@login_required
def admin_verify(user_id):
    if current_user.role != 'Admin':
        abort(403)
    provider = User.query.get_or_404(user_id)
    provider.is_verified = True
    db.session.commit()
    notify(provider.id, 'Contul tau de furnizor a fost verificat! Poti publica animale.')
    flash(f'{provider.name} a fost verificat.', 'success')
    return redirect(url_for('admin_panel'))
2
# --------------------------------------------------------------------------
# DB INIT
# --------------------------------------------------------------------------
with app.app_context():
    db.create_all()
    
    # Creează un admin automat dacă nu există deja niciunul în baza de date
    admin_exists = User.query.filter_by(role='Admin').first()
    if not admin_exists:
        admin_cont = User(
            name="Administrator",
            email="admin@animatch.ro",
            password=generate_password_hash("admin1234", method='pbkdf2:sha256'),
            role="Admin",
            is_verified=True
        )
        db.session.add(admin_cont)
        db.session.commit()
        print("[INFO] Contul de admin a fost creat! Email: admin@animatch.ro | Parola: admin1234")


if __name__ == '__main__':
    app.run(debug=True)
