"""Gunicorn settings (read from the environment)."""

import multiprocessing
import os

bind = f"0.0.0.0:{os.environ.get('PORT', '8000')}"

workers = int(os.environ.get("GUNICORN_WORKERS") or (multiprocessing.cpu_count() * 2 + 1))
threads = int(os.environ.get("GUNICORN_THREADS", "1"))
timeout = int(os.environ.get("GUNICORN_TIMEOUT", "60"))
graceful_timeout = 30
keepalive = 5
max_requests = 1000
max_requests_jitter = 100

# Only trust X-Forwarded-* from Traefik's docker network.
forwarded_allow_ips = os.environ.get("TRAEFIK_NETWORK_CIDR", "127.0.0.1")

accesslog = "-"
errorlog = "-"
loglevel = os.environ.get("GUNICORN_LOGLEVEL", "info")
access_log_format = '%({cf-connecting-ip}i)s %(h)s "%(r)s" %(s)s %(b)s %(L)ss "%(a)s"'
worker_tmp_dir = "/dev/shm"
