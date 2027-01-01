"""complete profile, prescription, discharge, and follow-up fields

Revision ID: a1b2c3d4e5f6
Revises: 47a4ed530dbd
"""
from alembic import op
import sqlalchemy as sa


revision = "a1b2c3d4e5f6"
down_revision = "47a4ed530dbd"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("doctor_profiles") as batch:
        batch.add_column(sa.Column("mobile", sa.String(length=30)))
        batch.add_column(sa.Column("profile_photo", sa.String(length=255)))
        batch.add_column(sa.Column("years_experience", sa.Integer()))
        batch.add_column(sa.Column("department", sa.String(length=150)))
    with op.batch_alter_table("hospitals") as batch:
        batch.add_column(sa.Column("hospital_type", sa.String(length=100)))
        batch.add_column(sa.Column("postal_code", sa.String(length=20)))
        batch.add_column(sa.Column("email", sa.String(length=255)))
        batch.add_column(sa.Column("website", sa.String(length=255)))
        batch.add_column(sa.Column("departments", sa.JSON()))
    with op.batch_alter_table("prescription_items") as batch:
        batch.add_column(sa.Column("brand_name", sa.String(length=255)))
        batch.add_column(sa.Column("timing", sa.String(length=100)))
        batch.add_column(sa.Column("start_date", sa.Date()))
        batch.add_column(sa.Column("end_date", sa.Date()))
        batch.add_column(sa.Column("total_quantity", sa.String(length=100)))
        batch.add_column(sa.Column("before_after_food", sa.String(length=30)))
        batch.add_column(sa.Column("reason_for_prescribing", sa.Text()))
    with op.batch_alter_table("discharge_summaries") as batch:
        batch.add_column(sa.Column("follow_up_date", sa.Date()))
    op.create_table(
        "follow_up_appointments",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("patient_id", sa.Integer(), sa.ForeignKey("patient_profiles.id"), nullable=False),
        sa.Column("doctor_id", sa.Integer(), sa.ForeignKey("doctor_profiles.id"), nullable=False),
        sa.Column("hospital_id", sa.Integer(), sa.ForeignKey("hospitals.id"), nullable=False),
        sa.Column("encounter_id", sa.Integer(), sa.ForeignKey("medical_encounters.id")),
        sa.Column("scheduled_at", sa.DateTime(), nullable=False),
        sa.Column("reason", sa.Text()),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("notes", sa.Text()),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_follow_up_appointments_patient_id", "follow_up_appointments", ["patient_id"])


def downgrade():
    op.drop_index("ix_follow_up_appointments_patient_id", table_name="follow_up_appointments")
    op.drop_table("follow_up_appointments")
    with op.batch_alter_table("discharge_summaries") as batch:
        batch.drop_column("follow_up_date")
    with op.batch_alter_table("prescription_items") as batch:
        for name in ("reason_for_prescribing", "before_after_food", "total_quantity", "end_date", "start_date", "timing", "brand_name"):
            batch.drop_column(name)
    with op.batch_alter_table("hospitals") as batch:
        for name in ("departments", "website", "email", "postal_code", "hospital_type"):
            batch.drop_column(name)
    with op.batch_alter_table("doctor_profiles") as batch:
        for name in ("department", "years_experience", "profile_photo", "mobile"):
            batch.drop_column(name)
