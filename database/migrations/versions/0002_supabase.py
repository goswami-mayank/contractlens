"""Enable Supabase Vault and protect application tables from direct API access."""
from alembic import op
from app.database import Base
from app.config import settings

revision = '0002'
down_revision = '0001'
branch_labels = None
depends_on = None


def upgrade():
    connection = op.get_bind()
    if connection.dialect.name != 'postgresql':
        return
    # Vault is a PostgreSQL extension, not a pip dependency.
    if settings.openai_key_source == 'vault':
        op.execute('CREATE EXTENSION IF NOT EXISTS supabase_vault CASCADE')
    preparer = connection.dialect.identifier_preparer
    for table in Base.metadata.sorted_tables:
        # No browser policies: existing FastAPI authorization owns all access.
        op.execute('ALTER TABLE ' + preparer.quote(table.name) + ' ENABLE ROW LEVEL SECURITY')
    op.execute('ALTER TABLE alembic_version ENABLE ROW LEVEL SECURITY')


def downgrade():
    # Do not remove Vault: it may hold secrets used outside this application.
    if op.get_bind().dialect.name == 'postgresql':
        preparer = op.get_bind().dialect.identifier_preparer
        for table in Base.metadata.sorted_tables:
            op.execute('ALTER TABLE ' + preparer.quote(table.name) + ' DISABLE ROW LEVEL SECURITY')
        op.execute('ALTER TABLE alembic_version DISABLE ROW LEVEL SECURITY')
