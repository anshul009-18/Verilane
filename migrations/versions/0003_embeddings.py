"""stored chunk embeddings"""
from alembic import op
import sqlalchemy as sa
revision, down_revision = "0003", "0002"

def upgrade(): op.add_column("chunks", sa.Column("embedding", sa.JSON))
def downgrade():
    with op.batch_alter_table("chunks") as b: b.drop_column("embedding")
