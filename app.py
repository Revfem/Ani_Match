import os
from flask import Flask, render_template, redirect, url_for, request, flash
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.config['SECRET_KEY'] = 'secure-key-for-csrf-protection' # CSRF Protection
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///animatch.db'
db = SQLAlchemy(app)

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

# --- DATABASE MODELS ---

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(100), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    role = db.Column(db.String(20), nullable=False) # 'Adopter' or 'Provider'

class Animal(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    species = db.Column(db.String(50), nullable=False)
    size = db.Column(db.String(50), nullable=False)
    energy = db.Column(db.String(50), nullable=False)
    is_vaccinated = db.Column(db.Boolean, default=False)
    provider_id = db.Column(db.Integer, db.ForeignKey('user.id'))

class AdoptionRequest(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    animal_id = db.Column(db.Integer, db.ForeignKey('animal.id'))
    adopter_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    experience = db.Column(db.Text, nullable=False)
    status = db.Column(db.String(20), default='Pending') # Pending, Approved, Rejected

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# --- ROUTES ---

# F2: Filtering and Searching Animals (Homepage)
@app.route('/')
def index():
    species = request.args.get('species', '')
    size = request.args.get('size', '')
    
    query = Animal.query
    if species:
        query = query.filter_by(species=species)
    if size:
        query = query.filter_by(size=size)
        
    animals = query.all()
    return render_template('index.html', animals=animals)

# F3: User Registration
@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        hashed_pw = generate_password_hash(request.form['password'], method='pbkdf2:sha256')
        new_user = User(
            name=request.form['name'],
            email=request.form['email'],
            password=hashed_pw,
            role=request.form['role']
        )
        # GDPR Consent Validation
        if 'gdpr' not in request.form:
            flash('You must accept the GDPR terms to proceed.', 'danger')
            return redirect(url_for('register'))
            
        try:
            db.session.add(new_user)
            db.session.commit()
            flash('Account successfully created! You can now log in.', 'success')
            return redirect(url_for('login'))
        except:
            flash('Email already exists.', 'danger')
    return render_template('register.html')

# F3: User Login
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        user = User.query.filter_by(email=request.form['email']).first()
        if user and check_password_hash(user.password, request.form['password']):
            login_user(user)
            return redirect(url_for('index'))
        flash('Invalid login credentials.', 'danger')
    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('index'))

# F1: Posting an Animal for Adoption
@app.route('/add', methods=['GET', 'POST'])
@login_required
def add_animal():
    if current_user.role != 'Provider':
        flash('Only shelters/providers can list animals.', 'danger')
        return redirect(url_for('index'))
        
    if request.method == 'POST':
        new_animal = Animal(
            name=request.form['name'],
            species=request.form['species'],
            size=request.form['size'],
            energy=request.form['energy'],
            is_vaccinated='is_vaccinated' in request.form,
            provider_id=current_user.id
        )
        db.session.add(new_animal)
        db.session.commit()
        flash('Animal successfully registered!', 'success')
        return redirect(url_for('index'))
    return render_template('add.html')

# F4: Submitting an Adoption Request
@app.route('/adopt/<int:animal_id>', methods=['POST'])
@login_required
def submit_request(animal_id):
    if current_user.role != 'Adopter':
        flash('Only adopters can submit adoption requests.', 'danger')
        return redirect(url_for('index'))
        
    experience = request.form.get('experience', 'No details provided.')
    new_request = AdoptionRequest(animal_id=animal_id, adopter_id=current_user.id, experience=experience)
    db.session.add(new_request)
    db.session.commit()
    flash('Adoption request successfully submitted!', 'success')
    return redirect(url_for('index'))

# F5: Dashboard Request Management
@app.route('/dashboard')
@login_required
def dashboard():
    if current_user.role != 'Provider':
        flash('Access denied.', 'danger')
        return redirect(url_for('index'))
    
    requests_received = db.session.query(AdoptionRequest).join(Animal).filter(Animal.provider_id == current_user.id).all()
    return render_template('dashboard.html', requests=requests_received)

@app.route('/status/<int:request_id>/<string:status>')
@login_required
def update_status(request_id, status):
    req = AdoptionRequest.query.get_or_404(request_id)
    req.status = status
    db.session.commit()
    flash(f'Request has been {status.lower()}.', 'info')
    return redirect(url_for('dashboard'))

# Database setup
with app.app_context():
    db.create_all()

if __name__ == '__main__':
    app.run(debug=True)