"""Create a project-owned PostgreSQL cluster. Never modify global PostgreSQL configuration."""
from pathlib import Path
import os
import shutil
import secrets
import subprocess
import json
import argparse

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / 'data' / '.postgres.json'


def run(args, **kwargs):
    result = subprocess.run([str(a) for a in args], capture_output=True, text=True, timeout=60, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0), **kwargs)
    if result.returncode:
        # Do not expose connection credentials or command arguments in error messages.
        raise RuntimeError('PostgreSQL command failed: ' + result.stderr[-1500:])
    return result


def start_local():
    if not CONFIG.exists():
        return
    config = json.loads(CONFIG.read_text())
    binary = Path(config['bin'])
    cluster = ROOT / 'data' / 'postgres'
    status = subprocess.run([str(binary/'pg_ctl.exe' if os.name=='nt' else binary/'pg_ctl'), '-D', str(cluster), 'status'], capture_output=True, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    if status.returncode:
        # Avoid Windows child-process pipe inheritance keeping communicate() open.
        with (ROOT/'data'/'postgres-control.log').open('a',encoding='utf-8') as output:
            process=subprocess.Popen([str(binary/('pg_ctl.exe' if os.name=='nt' else 'pg_ctl')), '-D', str(cluster), '-l', str(ROOT/'data'/'postgres.log'), '-w', 'start'], stdout=output, stderr=output, creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            if process.wait(timeout=60):
                raise RuntimeError('Project PostgreSQL could not start; inspect data/postgres-control.log.')


def setup(port=55432):
    if CONFIG.exists():
        start_local()
        ensure_database()
        print('Project PostgreSQL is running.')
        return
    candidate = shutil.which('initdb')
    binary = Path(candidate).parent if candidate else Path('C:/PostgreSQL/18/bin')
    suffix = '.exe' if os.name=='nt' else ''
    if not (binary / ('initdb'+suffix)).exists():
        raise RuntimeError('Install PostgreSQL 16+ and add its bin directory to PATH.')
    data = ROOT / 'data'
    data.mkdir(exist_ok=True)
    cluster = data / 'postgres'
    if cluster.exists():
        raise RuntimeError('A cluster directory already exists without project metadata. Inspect it manually before retrying.')
    password = secrets.token_urlsafe(40)
    password_file = data / '.postgres-init-password'
    password_file.write_text(password, encoding='utf-8')
    try:
        run([binary/('initdb'+suffix), '-D', cluster, '-U', 'contractlens', '--auth=scram-sha-256', '--encoding=UTF8', '--locale=C', '--pwfile='+str(password_file)])
    finally:
        password_file.unlink(missing_ok=True)
    with (cluster/'postgresql.conf').open('a',encoding='utf-8') as file:
        file.write(f"\n# Project-owned ContractLens cluster\nlisten_addresses = '127.0.0.1'\nport = {port}\nmax_connections = 40\n")
    CONFIG.write_text(json.dumps({'bin': str(binary), 'port': port, 'password': password}),encoding='utf-8')
    os.chmod(CONFIG,0o600)
    start_local()
    ensure_database()
    print(f'Project PostgreSQL created on 127.0.0.1:{port}. Credentials remain in ignored local runtime data.')


def ensure_database():
    import psycopg
    config=json.loads(CONFIG.read_text())
    with psycopg.connect(host='127.0.0.1',port=config['port'],user='contractlens',password=config['password'],dbname='postgres',autocommit=True) as connection:
        if not connection.execute("SELECT 1 FROM pg_database WHERE datname='contractlens_db'").fetchone():
            connection.execute('CREATE DATABASE contractlens_db')


if __name__ == '__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--port',type=int,default=55432)
    parser.add_argument('--start',action='store_true')
    args=parser.parse_args()
    start_local() if args.start else setup(args.port)
