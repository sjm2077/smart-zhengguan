"""Local presentation only. Never open the configured MySQL database."""
from config.settings import *
import secrets
SECRET_KEY=secrets.token_urlsafe(48)
DEBUG=False
ALLOWED_HOSTS=['127.0.0.1','localhost']
state=Path(os.environ['SPPA_RUNTIME'])
state.mkdir(parents=True,exist_ok=True)
DATABASES={'default':{'ENGINE':'django.db.backends.sqlite3','NAME':state/'presentation.sqlite3'}}
CORS_ALLOWED_ORIGINS=['http://127.0.0.1:5174']
SPPA_PRESENTATION=True
