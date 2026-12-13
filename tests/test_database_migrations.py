from alembic.config import Config
from alembic.script import ScriptDirectory


def test_backend_schema_migration_is_current_single_head():
    config = Config("database/alembic.ini")
    scripts = ScriptDirectory.from_config(config)
    assert scripts.get_heads() == ["f8014a7d2001"]
    revision = scripts.get_revision("f8014a7d2001")
    assert revision.down_revision == "c6043e1b497f"
