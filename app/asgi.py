from .config import load_secrets
from .main import create_app

load_secrets()
app = create_app()
