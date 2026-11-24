from alembic.config import Config
from alembic import command
from app.config import ROOT

if __name__=='__main__':
    command.upgrade(Config(str(ROOT/'alembic.ini')),'head')
    print('Database migrations applied.')
