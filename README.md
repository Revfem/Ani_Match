# 🐾 AniMatch — Platformă de adopție a animalelor

Aplicație web Flask care digitalizează procesul de adopție: adăposturile publică
animale, adoptatorii le filtrează, trimit cereri și comunică prin chat.

## Pornire rapidă

```bash
pip install -r requirements.txt
python seed.py      # populează baza de date cu date demo (opțional)
python app.py       # pornește serverul pe http://127.0.0.1:5000
```

## Conturi demo (după `seed.py`)

| Rol        | Email                  | Parolă      |
|------------|------------------------|-------------|
| Admin      | admin@animatch.ro      | admin123    |
| Furnizor   | shelter@animatch.ro    | shelter123  |
| Adoptator  | maria@example.com      | maria123    |

## Stack
Flask · SQLAlchemy · Flask-Login · Flask-WTF (CSRF) · Pillow · Bootstrap-free CSS propriu

## Notificări email (F6)
Implicit, notificările se salvează în baza de date (pagina **Notificări**).
Pentru a trimite și email real, în `app.py` setează `MAIL_ENABLED = True` și
completează `MAIL_USERNAME` / `MAIL_PASSWORD` (ex. parolă de aplicație Gmail).
