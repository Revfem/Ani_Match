"""Populeaza baza de date cu date demo pentru prezentare."""
from app import app, db, User, Animal, AdoptionRequest, Message
from werkzeug.security import generate_password_hash
from PIL import Image, ImageDraw
import os, uuid

def make_img(color, emoji_label):
    img = Image.new('RGB', (800, 600), color)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 480, 800, 600], fill=(0, 0, 0, 30))
    d.text((30, 510), emoji_label, fill='white')
    fn = f"{uuid.uuid4().hex}.jpg"
    img.save(os.path.join('static', 'uploads', fn), 'JPEG', quality=80)
    return fn

with app.app_context():
    db.drop_all()
    db.create_all()

    def pw(p): return generate_password_hash(p, method='pbkdf2:sha256')

    admin = User(name='Moderator', email='admin@animatch.ro', password=pw('admin123'),
                 role='Admin', is_verified=True)
    shelter = User(name='Adapostul Speranta', email='shelter@animatch.ro', password=pw('shelter123'),
                   role='Provider', is_verified=True)
    shelter2 = User(name='ONG Labute', email='ong@animatch.ro', password=pw('ong123'),
                    role='Provider', is_verified=False)  # neverificat, pt demo admin
    adopter = User(name='Maria Ionescu', email='maria@example.com', password=pw('maria123'),
                   role='Adopter', is_verified=True)
    db.session.add_all([admin, shelter, shelter2, adopter])
    db.session.commit()

    animals = [
        Animal(name='Rex', species='Câine', sex='Mascul', age='3 ani', size='Large',
               energy='High', city='București', good_with_kids=True, is_vaccinated=True,
               is_sterilized=True, microchip='642090000111222',
               story='Rex este un cățel energic și prietenos, ideal pentru o familie activă.',
               image=make_img((180, 120, 70), 'Rex'), provider_id=shelter.id),
        Animal(name='Luna', species='Pisică', sex='Femelă', age='1 an', size='Small',
               energy='Medium', city='Cluj-Napoca', good_with_kids=True, is_vaccinated=True,
               is_sterilized=False, story='Luna este o pisicuță blândă care adoră să toarcă în brațe.',
               image=make_img((110, 130, 120), 'Luna'), provider_id=shelter.id),
        Animal(name='Toby', species='Câine', sex='Mascul', age='5 ani', size='Medium',
               energy='Low', city='București', good_with_kids=False, is_vaccinated=True,
               is_sterilized=True, story='Toby e calm și loial, perfect pentru un apartament liniștit.',
               image=make_img((150, 100, 60), 'Toby'), provider_id=shelter.id),
    ]
    db.session.add_all(animals)
    db.session.commit()

    req = AdoptionRequest(animal_id=animals[0].id, adopter_id=adopter.id,
                          experience='Am avut un labrador timp de 10 ani.',
                          housing='Casă cu curte', free_time='Peste 3 ore')
    db.session.add(req)
    msg = Message(animal_id=animals[0].id, sender_id=adopter.id, receiver_id=shelter.id,
                  body='Bună ziua! Aș dori mai multe detalii despre Rex.')
    db.session.add(msg)
    db.session.commit()
    print('Seed complet. Conturi demo:')
    print('  Admin:     admin@animatch.ro / admin123')
    print('  Furnizor:  shelter@animatch.ro / shelter123')
    print('  Adoptator: maria@example.com / maria123')
