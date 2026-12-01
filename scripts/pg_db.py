"""Local PostgreSQL connection; never print connection strings or credentials."""
import os
from pathlib import Path
import time
import psycopg

ROOT = Path(__file__).resolve().parents[1]


def wait_for_database(seconds, check=None, clock=time.monotonic, sleep=time.sleep):
    """Run check until it succeeds. Docker Desktop is often still starting right after sign-in."""
    def query():
        with connect() as db:
            db.execute('SELECT 1 FROM bene_fit.benefit_ver LIMIT 1')
    deadline = clock() + seconds
    while True:
        try:
            return (check or query)()
        except psycopg.OperationalError:
            if clock() >= deadline:
                raise
            sleep(10)


def connect(*, database=None):
    values = {}
    path = ROOT / '.env.postgres'
    if path.exists():
        for line in path.read_text(encoding='utf-8-sig').splitlines():
            if line.strip() and not line.lstrip().startswith('#'):
                key, sep, value = line.partition('=')
                if not sep: raise ValueError('Invalid .env.postgres entry')
                values[key.strip()] = value.strip()
    def setting(key, fallback=''):
        return os.environ.get(key, values.get(key, fallback))
    return psycopg.connect(host=setting('PGHOST', '127.0.0.1'), port=setting('PGPORT', '55432'),
        dbname=database or setting('PGDATABASE', setting('POSTGRES_DB', 'bene_fit')),
        user=setting('PGUSER', setting('POSTGRES_USER', 'bene_fit')),
        password=setting('PGPASSWORD', setting('POSTGRES_PASSWORD')),
        connect_timeout=10, autocommit=True)
