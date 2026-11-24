from alembic import context
from app.database import Base, engine


def include_object(obj,name,type_,reflected,compare_to):
    # PostgreSQL expression-index reflection differs across SQLAlchemy releases.
    # This specific index is explicitly managed and verified in revision 0001.
    return not (type_=='index' and name=='ix_clauses_fts')

if context.is_offline_mode():
    context.configure(url=engine.url.render_as_string(hide_password=False), target_metadata=Base.metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()
else:
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=Base.metadata, compare_type=True,include_object=include_object)
        with context.begin_transaction():
            context.run_migrations()
