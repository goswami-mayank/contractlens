"""Initial relational schema, full-text index and immutable PostgreSQL audit trigger."""
from alembic import op
from app.database import Base

revision='0001'
down_revision=None
branch_labels=None
depends_on=None


def upgrade():
    connection=op.get_bind()
    Base.metadata.create_all(connection)
    if connection.dialect.name=='postgresql':
        op.execute("CREATE INDEX IF NOT EXISTS ix_clauses_fts ON clauses USING GIN (to_tsvector('english', text))")
        op.execute("CREATE OR REPLACE FUNCTION contractlens_immutable_audit() RETURNS trigger AS $$ BEGIN RAISE EXCEPTION 'Audit events are immutable'; END; $$ LANGUAGE plpgsql")
        op.execute('CREATE TRIGGER immutable_audit BEFORE UPDATE OR DELETE ON audit_logs FOR EACH ROW EXECUTE FUNCTION contractlens_immutable_audit()')


def downgrade():
    if op.get_bind().dialect.name=='postgresql':
        op.execute('DROP TRIGGER IF EXISTS immutable_audit ON audit_logs')
        op.execute('DROP FUNCTION IF EXISTS contractlens_immutable_audit()')
    Base.metadata.drop_all(op.get_bind())
