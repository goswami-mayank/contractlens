"""Initialize cloud persistence without printing connection details or secrets."""
from alembic import command
from alembic.config import Config
from app.config import ROOT
from app.cloud import check_database, load_openai_key
from app.storage import check_storage


def main():
    try:
        command.upgrade(Config(str(ROOT / 'alembic.ini')), 'head')
        check_database()
        check_storage(create=True)
        load_openai_key()
    except Exception:
        # Database/HTTP exceptions can carry credentials or decrypted parameters.
        print('Supabase setup failed. Check the Postgres URI, migration permissions, private storage credentials, and named Vault secret. No credentials were logged.')
        return 1
    print('Supabase migrations, private document bucket, and OpenAI credential source verified. No secrets were displayed.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
