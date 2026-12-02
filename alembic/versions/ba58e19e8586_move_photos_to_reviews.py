"""move_photos_to_reviews

Revision ID: ba58e19e8586
Revises: 6c214b3d491b
Create Date: 2026-12-02 20:40:31.544426

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'ba58e19e8586'
down_revision: Union[str, Sequence[str], None] = '6c214b3d491b'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # 1. Adăugăm coloanele noi (storage_key temporar nullable=True ca să nu crape pe cele 6 poze existente)
    op.add_column('photos', sa.Column('review_id', sa.Integer(), nullable=True))
    op.add_column('photos', sa.Column('storage_key', sa.String(), nullable=True))

    # 2. Completăm storage_key și noul image_url pentru cele 6 poze gallery deja existente
    op.execute("""
        UPDATE photos
        SET storage_key = 'public/' || regexp_replace(image_url, '^.*/', ''),
            image_url = '/media/public/' || regexp_replace(image_url, '^.*/', '')
        WHERE storage_key IS NULL;
    """)

    # 3. Acum că toate rândurile au storage_key, îl facem obligatoriu (NOT NULL)
    op.alter_column('photos', 'storage_key', existing_type=sa.String(), nullable=False)

    # 4. Ștergem vechile constrângeri înainte să ștergem coloana appointment_id
    op.drop_constraint('appointment_only_for_work', 'photos', type_='check')
    op.drop_constraint('valid_kind', 'photos', type_='check')
    op.drop_constraint(op.f('photos_appointment_id_fkey'), 'photos', type_='foreignkey')
    op.drop_column('photos', 'appointment_id')

    # 5. Creăm noile constrângeri cu nume explicite (nu None!)
    op.create_unique_constraint('uq_photos_review_id', 'photos', ['review_id'])
    op.create_foreign_key('photos_review_id_fkey', 'photos', 'reviews', ['review_id'], ['review_id'], ondelete='CASCADE')
    op.create_check_constraint('valid_kind', 'photos', "kind IN ('gallery', 'review')")
    op.create_check_constraint(
        'review_only_for_review_photo',
        'photos',
        "(kind = 'gallery' AND review_id IS NULL) OR (kind = 'review' AND review_id IS NOT NULL)",
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_constraint('review_only_for_review_photo', 'photos', type_='check')
    op.drop_constraint('valid_kind', 'photos', type_='check')
    op.drop_constraint('photos_review_id_fkey', 'photos', type_='foreignkey')
    op.drop_constraint('uq_photos_review_id', 'photos', type_='unique')

    op.add_column('photos', sa.Column('appointment_id', sa.INTEGER(), autoincrement=False, nullable=True))
    op.create_foreign_key(op.f('photos_appointment_id_fkey'), 'photos', 'appointments', ['appointment_id'], ['appointment_id'], ondelete='RESTRICT')
    op.create_check_constraint('valid_kind', 'photos', "kind IN ('gallery', 'work')")
    op.create_check_constraint('appointment_only_for_work', 'photos', "appointment_id is NULL or kind = 'work'")

    op.execute("""
        UPDATE photos
        SET image_url = '/uploads/' || regexp_replace(image_url, '^.*/', '')
        WHERE image_url LIKE '/media/public/%';
    """)

    op.drop_column('photos', 'storage_key')
    op.drop_column('photos', 'review_id')