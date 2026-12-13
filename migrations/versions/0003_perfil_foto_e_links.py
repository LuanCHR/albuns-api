"""foto de perfil, link da playlist no Spotify e URI do álbum nas faixas

Revision ID: 0003
Revises: 0002
"""
from alembic import op
import sqlalchemy as sa

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("users") as batch:
        batch.add_column(sa.Column("avatar_data", sa.LargeBinary(), nullable=True))
        batch.add_column(sa.Column("avatar_type", sa.String(length=20), nullable=True))
    with op.batch_alter_table("playlists") as batch:
        batch.add_column(sa.Column("spotify_url", sa.String(length=200), nullable=True))
    with op.batch_alter_table("tracks") as batch:
        batch.add_column(sa.Column("album_uri", sa.String(length=60), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("tracks") as batch:
        batch.drop_column("album_uri")
    with op.batch_alter_table("playlists") as batch:
        batch.drop_column("spotify_url")
    with op.batch_alter_table("users") as batch:
        batch.drop_column("avatar_type")
        batch.drop_column("avatar_data")
