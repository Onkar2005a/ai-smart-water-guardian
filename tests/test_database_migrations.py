from alembic.config import Config
from alembic.script import ScriptDirectory


def test_backend_schema_migration_is_current_single_head():
    config = Config("database/alembic.ini")
    scripts = ScriptDirectory.from_config(config)
    assert scripts.get_heads() == ["c6043e1b497f"]
    revision = scripts.get_revision("c6043e1b497f")
    assert revision.down_revision == "e4f8c4a2d1b7"
