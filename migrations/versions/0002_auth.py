"""users, organisations, audit log and tenant columns"""
from alembic import op
import sqlalchemy as sa
revision, down_revision = "0002", "0001"
SCOPED = ("customers", "tickets", "documents")

def pk(): return sa.Column("id", sa.Integer, primary_key=True)
def org(): return sa.Column("org_id", sa.Integer, sa.ForeignKey("organizations.id"), nullable=False)
def text(name, size): return sa.Column(name, sa.String(size), nullable=False)

def upgrade():
    op.create_table("organizations", pk(), text("name", 100), sa.UniqueConstraint("name"))
    op.execute("INSERT INTO organizations (name) VALUES ('Default')")  # owns existing rows
    op.create_table("users", pk(), org(), text("email", 200), text("password_hash", 200), text("role", 10), sa.UniqueConstraint("email"))
    op.create_index("ix_users_org_id", "users", ["org_id"])
    op.create_table("tokens", sa.Column("digest", sa.String(64), primary_key=True),
                    sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
                    sa.Column("expires_at", sa.DateTime, nullable=False))
    op.create_table("audit_logs", pk(), org(), text("actor", 200), text("action", 50), text("target", 200),
                    sa.Column("created_at", sa.DateTime, nullable=False))
    op.create_index("ix_audit_logs_org_id", "audit_logs", ["org_id"])
    for table in SCOPED:
        with op.batch_alter_table(table) as b:
            b.add_column(sa.Column("org_id", sa.Integer, nullable=False, server_default="1"))
            b.create_foreign_key(f"fk_{table}_org", "organizations", ["org_id"], ["id"])
            b.create_index(f"ix_{table}_org_id", ["org_id"])
        with op.batch_alter_table(table) as b: b.alter_column("org_id", server_default=None)
    with op.batch_alter_table("customers") as b:
        b.drop_index("ix_customers_email")
        b.create_index("ix_customers_email", ["email"])
        b.create_unique_constraint("uq_customer_org_email", ["org_id", "email"])

def downgrade():
    with op.batch_alter_table("customers") as b:
        b.drop_constraint("uq_customer_org_email", type_="unique")
        b.drop_index("ix_customers_email")
        b.create_index("ix_customers_email", ["email"], unique=True)
    for table in SCOPED:
        with op.batch_alter_table(table) as b:
            b.drop_index(f"ix_{table}_org_id")
            b.drop_constraint(f"fk_{table}_org", type_="foreignkey")
            b.drop_column("org_id")
    for table in ("audit_logs", "tokens", "users", "organizations"): op.drop_table(table)
