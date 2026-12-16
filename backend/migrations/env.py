"""Ambiente do Alembic: usa a mesma DATABASE_URL da aplicação."""

from alembic import context

from app.core.database import banco_configurado, obter_engine
from app.models import Base

if not banco_configurado():
    raise SystemExit("Defina DATABASE_URL para rodar as migrations.")

with obter_engine().connect() as conexao:
    context.configure(connection=conexao, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()
