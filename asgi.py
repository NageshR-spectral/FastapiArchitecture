import os, sys

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# Make sure /site/wwwroot/src is included
sys.path.append(BASE_DIR)
sys.path.append(os.path.join(BASE_DIR, "src"))

from src.main import create_app

app = create_app()
