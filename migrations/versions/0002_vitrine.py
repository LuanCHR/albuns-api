"""vitrine: perfil público, capas e álbuns salvos

Revision ID: 0002
Revises: 0001
"""
from alembic import op
import sqlalchemy as sa

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("users") as batch:
        batch.add_column(sa.Column("handle", sa.String(length=30), nullable=True))
        batch.add_column(sa.Column("bio", sa.String(length=280), nullable=True))
        batch.create_index("ix_users_handle", ["handle"], unique=True)
    with op.batch_alter_table("playlists") as batch:
        batch.add_column(
            sa.Column("is_public", sa.Boolean(), nullable=False, server_default=sa.true())
        )
        batch.add_column(sa.Column("cover_data", sa.LargeBinary(), nullable=True))
        batch.add_column(sa.Column("cover_type", sa.String(length=20), nullable=True))
    with op.batch_alter_table("tracks") as batch:
        batch.add_column(sa.Column("image_url", sa.String(length=500), nullable=True))
    op.create_table(
        "saved_albums",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("owner_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=300), nullable=False),
        sa.Column("artist", sa.String(length=200), nullable=False),
        sa.Column("release_year", sa.Integer(), nullable=True),
        sa.Column("total_tracks", sa.Integer(), nullable=True),
        sa.Column("image_url", sa.String(length=500), nullable=True),
        sa.Column("added_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("owner_id", "name", "artist", name="uq_saved_album_identity"),
    )
    op.create_index("ix_saved_albums_owner_id", "saved_albums", ["owner_id"])


def downgrade() -> None:
    op.drop_index("ix_saved_albums_owner_id", table_name="saved_albums")
    op.drop_table("saved_albums")
    with op.batch_alter_table("tracks") as batch:
        batch.drop_column("image_url")
    with op.batch_alter_table("playlists") as batch:
        batch.drop_column("cover_type")
        batch.drop_column("cover_data")
        batch.drop_column("is_public")
    with op.batch_alter_table("users") as batch:
        batch.drop_index("ix_users_handle")
        batch.drop_column("bio")
        batch.drop_column("handle")
