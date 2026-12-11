from alembic.config import Config
from alembic.script import ScriptDirectory


def test_backend_schema_migration_is_current_single_head():
    config = Config("database/alembic.ini")
    scripts = ScriptDirectory.from_config(config)
    assert scripts.get_heads() == ["e4f8c4a2d1b7"]
    revision = scripts.get_revision("e4f8c4a2d1b7")
    assert revision.down_revision == "d9b272091395"
