# NDSCan

Relance du projet (v2). Le code de l'application est décrit plus bas ; l'ancienne maquette reste disponible dans `New.zip`.

Décisions et cahier des charges : voir le « Dossier de cadrage » du projet.

## État : lot 1 (en cours)

| Module | État |
|---|---|
| M1. Comptes | Inscription, connexion, déconnexion, mots de passe Argon2, limitation des tentatives, FR/EN |
| M2. Sites | Ajout d'un site, refus des adresses privées, preuve de propriété par DNS TXT ou fichier |
| M9. Journal | Journal d'audit des actions (lecture seule dans l'administration) |
| M3 à M8 | Lots suivants |

## Démarrer en local avec Docker

```bash
cp .env.example .env        # puis changer NDSCAN_SECRET_KEY et POSTGRES_PASSWORD
docker compose up --build   # ajoute --profile lab pour lancer Juice Shop et DVWA
docker compose exec web python manage.py createsuperuser
```

Application : http://127.0.0.1:8000 · Administration : http://127.0.0.1:8000/gestion/

Les cibles de test sont joignables depuis NDSCan sous les noms `http://juice-shop:3000` et `http://dvwa`.
Elles tournent sur un réseau Docker isolé, sans accès à Internet.

## Démarrer sans Docker (tests rapides)

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
NDSCAN_DEBUG=1 python manage.py migrate
NDSCAN_DEBUG=1 python manage.py runserver
```

Sans variables `POSTGRES_*`, l'application utilise SQLite.

## Tests

```bash
NDSCAN_DEBUG=1 python manage.py test
```

## Règles de sécurité appliquées dans le code

- **Contrôle d'accès centralisé** dans `core/access.py` : une vue ne lit jamais une donnée sans passer par là. Un objet d'un autre utilisateur renvoie 404.
- **Cibles** (`targets/validation.py`) : seules les adresses http(s) publiques sont acceptées. Les réseaux privés, locaux et réservés sont refusés, sauf les hôtes de test listés dans `NDSCAN_LOCAL_TEST_HOSTS` quand `NDSCAN_ALLOW_PRIVATE_TARGETS=1`.
- **Preuve de propriété** obligatoire avant toute analyse active (D-009).
- **Journal d'audit** des actions sensibles (`core.AuditEvent`), non modifiable depuis l'administration.
- **En-têtes HTTP** : CSP stricte, `X-Frame-Options: DENY`, `nosniff`, cookies `HttpOnly` et `SameSite`. HSTS et HTTPS sont forcés hors mode développement.
- **Secrets** lus depuis l'environnement uniquement. L'application refuse de démarrer sans `NDSCAN_SECRET_KEY` hors mode développement.

## Traductions

```bash
NDSCAN_DEBUG=1 python manage.py makemessages -l en
# compléter locale/en/LC_MESSAGES/django.po
NDSCAN_DEBUG=1 python manage.py compilemessages
```
