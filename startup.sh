# python -m uvicorn asgi:app --host 0.0.0.0 --port 8000
python -m gunicorn asgi:app --workers 4 --worker-class uvicorn.workers.UvicornWorker --bind 0.0.0.0:8000