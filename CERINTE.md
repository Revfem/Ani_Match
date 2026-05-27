# Maparea cerințelor din documentație → implementare

## Cerințe funcționale
| ID | Cerință | Status | Unde |
|----|---------|--------|------|
| F1 | Carte de identitate animal (nume, specie, sex, vârstă, vaccin, sterilizare, microcip, poză) | ✅ Complet | `/add`, model `Animal`, upload+resize imagine |
| F2 | Filtrare după specie, talie, energie, compatibilitate copii (+oraș, +reset) | ✅ Complet | `/` index, filtrare insensibilă la diacritice |
| F3 | Înregistrare + autentificare (cu confirmare parolă, validare, GDPR) | ✅ Complet | `/register`, `/login`, hash pbkdf2 |
| F4 | Cerere de adopție prin formular (experiență, locuință, timp liber) | ✅ Complet | `/adopt/<id>`, status Pending |
| F5 | Dashboard furnizor cu status cereri + notificare adoptator | ✅ Complet | `/dashboard`, `/status/...` (POST securizat) |
| F6 | Alerte email pentru animale noi care se potrivesc filtrelor | ✅ Complet | `SavedAlert`, `check_alerts_for_new_animal`, email opțional |

## Funcționalități adiționale (din secțiunile 1.2 / 1.4)
- ✅ **Pagină publică unică** per animal (`/animal/<id>`) — UC1.6
- ✅ **Chat** adoptator ↔ furnizor (`/chat`, `/inbox`)
- ✅ **Favorite** (salvare animale) — rol Adoptator
- ✅ **Rol Moderator/Admin** — verifică adăposturile noi (`/admin`)
- ✅ **Notificări** in-app pentru toate evenimentele

## Cerințe non-funcționale
- ✅ **Securitate auth**: parole hash-uite (pbkdf2:sha256)
- ✅ **Autorizare**: middleware pe rol; furnizorul nu poate modifica cererile altuia (403)
- ✅ **CSRF**: protecție reală pe toate formularele (Flask-WTF)
- ✅ **Optimizare imagini**: redimensionare + compresie automată sub 500KB (Pillow)
- ✅ **GDPR**: consimțământ obligatoriu la înregistrare
