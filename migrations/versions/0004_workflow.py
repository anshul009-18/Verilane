"""member names, ticket assignment, tags, internal notes, document dates"""
from alembic import op
import sqlalchemy as sa
revision, down_revision = "0004", "0003"

def upgrade():
    op.add_column("users", sa.Column("name", sa.String(100), nullable=False, server_default=""))
    op.add_column("tickets", sa.Column("assignee_id", sa.Integer))
    op.add_column("tickets", sa.Column("tags", sa.JSON))
    op.create_index("ix_tickets_assignee_id", "tickets", ["assignee_id"])
    op.add_column("documents", sa.Column("created_at", sa.DateTime))
    op.create_table("ticket_notes", sa.Column("id", sa.Integer, primary_key=True),
                    sa.Column("ticket_id", sa.Integer, sa.ForeignKey("tickets.id"), nullable=False),
                    sa.Column("author", sa.String(200), nullable=False), sa.Column("body", sa.Text, nullable=False),
                    sa.Column("created_at", sa.DateTime, nullable=False))
    op.create_index("ix_ticket_notes_ticket_id", "ticket_notes", ["ticket_id"])

def downgrade():
    op.drop_table("ticket_notes")
    with op.batch_alter_table("documents") as b: b.drop_column("created_at")
    with op.batch_alter_table("tickets") as b:
        b.drop_index("ix_tickets_assignee_id"); b.drop_column("tags"); b.drop_column("assignee_id")
    with op.batch_alter_table("users") as b: b.drop_column("name")
