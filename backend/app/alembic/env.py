import asyncio
from collections.abc import Iterable

from alembic import context
from alembic.operations import MigrationScript
from alembic.runtime.migration import MigrationContext
from sqlalchemy import pool, text
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import create_async_engine

from app.config.path_conf import ALEMBIC_VERSION_DIR
from app.config.setting import settings
from app.core.base_model import MappedBase
from app.core.logger import logger
from app.utils.import_util import ImportUtil

ALEMBIC_VERSION_DIR.mkdir(parents=True, exist_ok=True)

ImportUtil.find_models(MappedBase)

alembic_config = context.config

target_metadata = MappedBase.metadata
alembic_config.set_main_option("sqlalchemy.url", settings.ASYNC_DB_URI)


def run_migrations_offline() -> None:
    """离线模式运行迁移
    """
    url = alembic_config.get_main_option("sqlalchemy.url")
    # 确保URL不为None
    if url is None:
        raise ValueError("数据库URL未正确配置，请检查环境配置文件")

    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """异步模式运行迁移
    """
    url = alembic_config.get_main_option("sqlalchemy.url")
    if url is None:
        raise ValueError("数据库URL未正确配置，请检查环境配置文件")

    connectable = create_async_engine(url, poolclass=pool.NullPool)

    async def run_async_migrations() -> None:
        async with connectable.connect() as connection:
            await connection.run_sync(do_run_migrations)
        await connectable.dispose()

    def do_run_migrations(connection: Connection) -> None:
        if connection.dialect.name == "mysql":
            connection.execute(text("SET FOREIGN_KEY_CHECKS=0"))

        def process_revision_directives(
            context: MigrationContext,
            revision: str | Iterable[str | None] | Iterable[str],
            directives: list[MigrationScript],
        ) -> None:
            script = directives[0]

            # 检查所有操作集是否为空
            # 注意：清空 directives 与 `alembic check` 命令（1.9+）互斥——check 会取
            # generated_revisions[-1] 而崩溃。官方已知限制；本项目用 dev 启动时的
            # revision + 文件 diff 做等价检查，不依赖 alembic check。
            all_empty = all(ops.is_empty() for ops in script.upgrade_ops_list)

            if all_empty:
                # 如果没有实际变更，不生成迁移文件
                directives[:] = []
                logger.info("❎️ 未检测到模型变更，不生成迁移文件")
            else:
                logger.info("✅️ 检测到模型变更，生成迁移文件")

        def include_name(name, type_, parent_names) -> bool:
            # 只对 MappedBase 中存在的表做 autogenerate 对比（官方推荐范式：
            # 用 schema_qualified_table_name 全名匹配），自动忽略数据库中的
            # 非模型表（apscheduler_jobs、alembic_version 及未来新增的任何非模型表），
            # 避免被误判为多余表而生成 DROP。注意 include_name 仅作用于反射侧对象。
            if type_ == "table":
                return parent_names["schema_qualified_table_name"] in target_metadata.tables
            return True

        def include_object(obj, name, type_, reflected, compare_to) -> bool:
            # 代码生成插件使用物理表，迁移由 codegen 单独生成空迁移控制；
            # 不参与自动 autogenerate，避免生成 create_table/alter 冲突迁移。
            if type_ == "table" and getattr(obj, "info", {}).get("generated_plugin"):
                return False
            return True

        def compare_type(context, inspected_column, metadata_column, inspected_type, metadata_type):
            """pgvector VECTOR 与模型 Vector(dim) 视为同型，避免每次启动误生成 alter。"""
            try:
                from pgvector.sqlalchemy import Vector
            except ImportError:
                return None
            insp_name = type(inspected_type).__name__.upper()
            meta = metadata_type
            # with_variant 包装时取实现类型
            impl = getattr(meta, "impl", meta)
            if isinstance(meta, Vector) or isinstance(impl, Vector) or insp_name == "VECTOR":
                meta_dim = getattr(meta, "dim", None) or getattr(impl, "dim", None)
                insp_dim = getattr(inspected_type, "dim", None)
                if meta_dim is not None and insp_dim is not None and int(meta_dim) == int(insp_dim):
                    return False
            return None

        def render_item(type_, obj, autogen_context):
            """确保 autogenerate 写出 Vector 时带上 import，避免 NameError。"""
            if type_ == "type":
                try:
                    from pgvector.sqlalchemy import Vector
                except ImportError:
                    return False
                if isinstance(obj, Vector):
                    autogen_context.imports.add("from pgvector.sqlalchemy import Vector")
                    return f"Vector({obj.dim})"
                # 反射侧偶发以 VECTOR 类呈现
                if type(obj).__name__.upper() == "VECTOR":
                    autogen_context.imports.add("from pgvector.sqlalchemy import Vector")
                    dim = getattr(obj, "dim", None)
                    return f"Vector({dim})" if dim is not None else "Vector"
            return False

        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            # compare_type 自 Alembic 1.12 起默认开启，无需显式传入
            compare_type=compare_type,
            compare_server_default=True,  # 默认关闭的可选增强；MySQL 下简单场景可靠，若出现误报移除本行即可
            render_as_batch=True,  # SQLite 不支持部分 ALTER，须走 batch 重建；对 MySQL/PG 无影响
            transaction_per_migration=True,
            include_name=include_name,
            include_object=include_object,
            process_revision_directives=process_revision_directives,
            render_item=render_item,
        )
        context.run_migrations()
        connection.commit()

    asyncio.run(run_async_migrations())


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
