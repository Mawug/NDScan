FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1

RUN apt-get update && apt-get install -y --no-install-recommends gettext \
    && apt-get clean

# Utilisateur non privilégié : l'application ne tourne jamais en root.
RUN useradd --create-home --uid 1000 ndscan
WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY --chown=ndscan:ndscan . .
RUN NDSCAN_DEBUG=1 python manage.py compilemessages \
    && NDSCAN_DEBUG=1 python manage.py collectstatic --noinput

USER ndscan
EXPOSE 8000
CMD ["sh", "-c", "python manage.py migrate --noinput && python manage.py runserver 0.0.0.0:8000"]
