import asyncio
from logging.config import fileConfig

from alembic import context
from sqlalchemy import pool
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import async_engine_from_config

from app.core.config import get_settings
from app.db.base import Base

# Import all models so Alembic autogenerate/metadata discovers them
from app.core import audit_models as _audit_models  # noqa: F401
from app.modules.iam import models as _iam_models  # noqa: F401
from app.modules.organization import models as _org_models  # noqa: F401
from app.modules.curriculum import models as _curriculum_models  # noqa: F401
from app.modules.learning import models as _learning_models  # noqa: F401
from app.modules.attendance_behavior import models as _att_models  # noqa: F401
from app.modules.school_ops import timetable_models as _tt_models  # noqa: F401
from app.modules.communication import notification_models as _notif_models  # noqa: F401
from app.modules.ai import models as _ai_models  # noqa: F401
from app.modules.campus_services import models as _campus_models  # noqa: F401
from app.modules.communication import models as _comm_models  # noqa: F401
from app.modules.school_ops import models as _ops_models  # noqa: F401
from app.modules.school_ops import admissions_models as _adm_models  # noqa: F401
from app.modules.school_ops import hr_models as _hr_models  # noqa: F401
from app.modules.orders_inventory import models as _inv_models  # noqa: F401
from app.modules.future_stubs import models as _future_models  # noqa: F401

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def get_database_url() -> str:
    return get_settings().database_url


def run_migrations_offline() -> None:
    url = get_database_url()
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=target_metadata)
    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    configuration = config.get_section(config.config_ini_section, {})
    configuration["sqlalchemy.url"] = get_database_url()
    connectable = async_engine_from_config(
        configuration,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)
    await connectable.dispose()


def run_migrations_online() -> None:
    asyncio.run(run_async_migrations())


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
