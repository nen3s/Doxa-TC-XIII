"""schema consolidation (15 core + calendar_integrations)

Revision ID: 0002
Revises: 0001
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = '0002'
down_revision = '0001'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute('DROP TRIGGER IF EXISTS grid_guard ON evaluation_grids')
    op.execute('DROP TRIGGER IF EXISTS criteria_guard ON evaluation_criteria')
    op.execute('DROP FUNCTION IF EXISTS guard_grid()')
    op.execute('DROP FUNCTION IF EXISTS guard_criteria()')

    op.execute("ALTER TYPE role ADD VALUE IF NOT EXISTS 'ADMIN'")

    calendar_provider = postgresql.ENUM('CALENDLY', name='calendar_provider')
    calendar_integration_status = postgresql.ENUM(
        'CONNECTED', 'REAUTH_REQUIRED', 'DISCONNECTED', 'ERROR',
        name='calendar_integration_status',
    )
    evaluation_status = postgresql.ENUM(
        'ASSIGNED', 'DRAFT', 'SUBMITTED', 'DECLINED',
        name='evaluation_status',
    )
    calendar_provider.create(op.get_bind(), checkfirst=True)
    calendar_integration_status.create(op.get_bind(), checkfirst=True)
    evaluation_status.create(op.get_bind(), checkfirst=True)

    # users & recruitment_requests: department string instead of department_id FK
    op.drop_constraint('fk_users_department_id_departments', 'users', type_='foreignkey')
    op.drop_index(op.f('ix_users_department_id'), table_name='users')
    op.drop_column('users', 'department_id')
    op.add_column('users', sa.Column('department', sa.String(length=100), nullable=True))

    op.drop_constraint('fk_recruitment_requests_department_id_departments', 'recruitment_requests', type_='foreignkey')
    op.drop_index(op.f('ix_recruitment_requests_department_id'), table_name='recruitment_requests')
    op.drop_column('recruitment_requests', 'department_id')
    op.add_column('recruitment_requests', sa.Column('department', sa.String(length=100), nullable=False))
    op.add_column('recruitment_requests', sa.Column(
        'proposed_criteria', postgresql.JSONB(astext_type=sa.Text()),
        server_default=sa.text("'[]'"), nullable=False))

    # job_offers: strategy + grid validation fields
    op.add_column('job_offers', sa.Column(
        'strategy_channels',
        postgresql.ARRAY(postgresql.ENUM('INTERNAL', 'JOBBOARD', 'NETWORK', 'AGENCY',
                                         name='search_channel', create_type=False)),
        server_default=sa.text("'{}'"), nullable=False))
    op.add_column('job_offers', sa.Column('strategy_notes', sa.Text(), nullable=True))
    op.add_column('job_offers', sa.Column(
        'strategy_status',
        postgresql.ENUM('PROPOSED', 'APPROVED', 'REJECTED', name='strategy_status', create_type=False),
        server_default='PROPOSED', nullable=False))
    op.add_column('job_offers', sa.Column('strategy_validated_by', sa.UUID(), nullable=True))
    op.add_column('job_offers', sa.Column('strategy_drh_comment', sa.Text(), nullable=True))
    op.add_column('job_offers', sa.Column('grid_validated_by', sa.UUID(), nullable=True))
    op.add_column('job_offers', sa.Column('grid_frozen_at', sa.DateTime(timezone=True), nullable=True))
    op.create_foreign_key('fk_job_offers_strategy_validated_by_users', 'job_offers', 'users',
                          ['strategy_validated_by'], ['id'])
    op.create_foreign_key('fk_job_offers_grid_validated_by_users', 'job_offers', 'users',
                          ['grid_validated_by'], ['id'])

    # evaluation_criteria -> offer_id
    op.drop_constraint('fk_evaluation_criteria_grid_id_evaluation_grids', 'evaluation_criteria', type_='foreignkey')
    op.drop_index(op.f('ix_evaluation_criteria_grid_id'), table_name='evaluation_criteria')
    op.drop_column('evaluation_criteria', 'grid_id')
    op.add_column('evaluation_criteria', sa.Column('offer_id', sa.UUID(), nullable=False))
    op.create_foreign_key('fk_evaluation_criteria_offer_id_job_offers',
                          'evaluation_criteria', 'job_offers', ['offer_id'], ['id'], ondelete='CASCADE')
    op.create_index(op.f('ix_evaluation_criteria_offer_id'), 'evaluation_criteria', ['offer_id'], unique=False)

    # candidates: magic links are HMAC-signed, no stored token hash
    op.drop_constraint('uq_candidates_access_token_hash', 'candidates', type_='unique')
    op.drop_column('candidates', 'access_token_hash')
    op.drop_column('candidates', 'token_version')

    # document_chunks: offer_id and application_id resolved via documents -> applications
    op.drop_index(op.f('ix_document_chunks_offer_id_application_id'), table_name='document_chunks')
    op.drop_index(op.f('ix_document_chunks_application_id'), table_name='document_chunks')
    op.drop_constraint('fk_document_chunks_offer_id_job_offers', 'document_chunks', type_='foreignkey')
    op.drop_constraint('fk_document_chunks_application_id_applications', 'document_chunks', type_='foreignkey')
    op.drop_column('document_chunks', 'offer_id')
    op.drop_column('document_chunks', 'application_id')

    # applications: fold final_decisions + rename transmitted_at
    op.drop_column('applications', 'manager_opinion_requested_at')
    op.drop_column('applications', 'transmitted_to_drh_at')
    op.add_column('applications', sa.Column('transmitted_at', sa.DateTime(timezone=True), nullable=True))
    op.add_column('applications', sa.Column(
        'drh_vote', postgresql.ENUM('PENDING', 'APPROVE', 'REJECT', 'REQUEST_COMPLEMENT',
                                    name='final_vote', create_type=False),
        server_default='PENDING', nullable=False))
    op.add_column('applications', sa.Column('drh_comment', sa.Text(), nullable=True))
    op.add_column('applications', sa.Column('drh_voted_at', sa.DateTime(timezone=True), nullable=True))
    op.add_column('applications', sa.Column(
        'manager_vote', postgresql.ENUM('PENDING', 'APPROVE', 'REJECT', 'REQUEST_COMPLEMENT',
                                        name='final_vote', create_type=False),
        server_default='PENDING', nullable=False))
    op.add_column('applications', sa.Column('manager_comment', sa.Text(), nullable=True))
    op.add_column('applications', sa.Column('manager_voted_at', sa.DateTime(timezone=True), nullable=True))
    op.add_column('applications', sa.Column(
        'final_outcome', postgresql.ENUM('PENDING', 'SELECTED', 'NOT_SELECTED', 'COMPLEMENT',
                                         name='final_outcome', create_type=False),
        server_default='PENDING', nullable=False))
    op.add_column('applications', sa.Column('decision_recorded_by', sa.UUID(), nullable=True))
    op.add_column('applications', sa.Column('decision_recorded_at', sa.DateTime(timezone=True), nullable=True))
    op.create_foreign_key('fk_applications_decision_recorded_by_users',
                          'applications', 'users', ['decision_recorded_by'], ['id'])

    # interviews: offer_version_id + Calendly external refs (drop grid_id, ai_suggested_questions)
    op.drop_constraint('fk_interviews_grid_id_evaluation_grids', 'interviews', type_='foreignkey')
    op.drop_index(op.f('ix_interviews_grid_id'), table_name='interviews')
    op.drop_column('interviews', 'grid_id')
    op.drop_column('interviews', 'ai_suggested_questions')
    op.add_column('interviews', sa.Column('offer_version_id', sa.UUID(), nullable=False))
    op.create_foreign_key('fk_interviews_offer_version_id_job_offer_versions',
                          'interviews', 'job_offer_versions', ['offer_version_id'], ['id'])
    op.create_index(op.f('ix_interviews_offer_version_id'), 'interviews', ['offer_version_id'], unique=False)
    op.add_column('interviews', sa.Column(
        'calendar_provider', postgresql.ENUM('CALENDLY', name='calendar_provider', create_type=False), nullable=True))
    op.add_column('interviews', sa.Column('provider_event_uri', sa.Text(), nullable=True))
    op.add_column('interviews', sa.Column('provider_invitee_uri', sa.Text(), nullable=True))
    op.add_column('interviews', sa.Column('provider_cancel_url', sa.Text(), nullable=True))
    op.add_column('interviews', sa.Column('provider_reschedule_url', sa.Text(), nullable=True))
    op.add_column('interviews', sa.Column('provider_booking_status', sa.String(length=64), nullable=True))
    op.create_index(op.f('ix_interviews_provider_event_uri'), 'interviews', ['provider_event_uri'], unique=False)
    op.create_index(op.f('ix_interviews_provider_invitee_uri'), 'interviews', ['provider_invitee_uri'], unique=False)

    # evaluations: fold interview_evaluators + ai_suggested_questions + draft/submit status
    op.drop_constraint('fk_evaluations_grid_id_evaluation_grids', 'evaluations', type_='foreignkey')
    op.drop_index(op.f('ix_evaluations_grid_id'), table_name='evaluations')
    op.drop_column('evaluations', 'grid_id')
    op.add_column('evaluations', sa.Column('offer_version_id', sa.UUID(), nullable=False))
    op.create_foreign_key('fk_evaluations_offer_version_id_job_offer_versions',
                          'evaluations', 'job_offer_versions', ['offer_version_id'], ['id'])
    op.create_index(op.f('ix_evaluations_offer_version_id'), 'evaluations', ['offer_version_id'], unique=False)
    op.add_column('evaluations', sa.Column(
        'assigned_skills', postgresql.ARRAY(sa.Text()), server_default=sa.text("'{}'"), nullable=False))
    op.add_column('evaluations', sa.Column(
        'status', postgresql.ENUM('ASSIGNED', 'DRAFT', 'SUBMITTED', 'DECLINED',
                                  name='evaluation_status', create_type=False),
        server_default='ASSIGNED', nullable=False))
    op.add_column('evaluations', sa.Column(
        'ai_suggested_questions', postgresql.JSONB(astext_type=sa.Text()),
        server_default=sa.text("'[]'"), nullable=False))
    op.alter_column('evaluations', 'overall_comment', existing_type=sa.TEXT(), nullable=True)
    op.alter_column('evaluations', 'recommendation',
                    existing_type=postgresql.ENUM('STRONG_YES', 'YES', 'MAYBE', 'NO', name='recommendation'),
                    nullable=True)
    op.alter_column('evaluations', 'submitted_at', existing_type=sa.DateTime(timezone=True),
                    server_default=None, nullable=True)

    # Drop the 5 removed tables
    op.drop_index(op.f('ix_interview_evaluators_evaluator_id'), table_name='interview_evaluators')
    op.drop_table('interview_evaluators')
    op.drop_table('final_decisions')
    op.drop_table('evaluation_grids')
    op.drop_index(op.f('ix_recruitment_strategies_offer_id'), table_name='recruitment_strategies')
    op.drop_table('recruitment_strategies')
    op.drop_table('departments')

    # Create calendar_integrations
    op.create_table(
        'calendar_integrations',
        sa.Column('user_id', sa.UUID(), nullable=False),
        sa.Column('provider', postgresql.ENUM('CALENDLY', name='calendar_provider', create_type=False),
                  server_default='CALENDLY', nullable=False),
        sa.Column('provider_user_uri', sa.Text(), nullable=False),
        sa.Column('provider_organization_uri', sa.Text(), nullable=True),
        sa.Column('access_token_encrypted', sa.Text(), nullable=False),
        sa.Column('refresh_token_encrypted', sa.Text(), nullable=False),
        sa.Column('token_expires_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('scopes', postgresql.ARRAY(sa.Text()), server_default=sa.text("'{}'"), nullable=False),
        sa.Column('status', postgresql.ENUM('CONNECTED', 'REAUTH_REQUIRED', 'DISCONNECTED', 'ERROR',
                                            name='calendar_integration_status', create_type=False),
                  server_default='CONNECTED', nullable=False),
        sa.Column('id', sa.UUID(), server_default=sa.text('uuid_generate_v4()'), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_calendar_integrations_user_id_users')),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_calendar_integrations')),
        sa.UniqueConstraint('user_id', 'provider', name=op.f('uq_calendar_integrations_user_id_provider')),
    )
    op.create_index(op.f('ix_calendar_integrations_status'), 'calendar_integrations', ['status'], unique=False)
    op.create_index(op.f('ix_calendar_integrations_token_expires_at'),
                    'calendar_integrations', ['token_expires_at'], unique=False)
    op.create_index(op.f('ix_calendar_integrations_user_id'), 'calendar_integrations', ['user_id'], unique=False)


def downgrade() -> None:
    # Rebuild removed 0001 tables/columns so `alembic downgrade base` succeeds cleanly.
    op.drop_index(op.f('ix_calendar_integrations_user_id'), table_name='calendar_integrations')
    op.drop_index(op.f('ix_calendar_integrations_token_expires_at'), table_name='calendar_integrations')
    op.drop_index(op.f('ix_calendar_integrations_status'), table_name='calendar_integrations')
    op.drop_table('calendar_integrations')

    op.create_table('departments',
        sa.Column('name', sa.String(length=100), nullable=False),
        sa.Column('id', sa.UUID(), server_default=sa.text('uuid_generate_v4()'), nullable=False),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_departments')),
        sa.UniqueConstraint('name', name=op.f('uq_departments_name')),
    )
    op.create_table('recruitment_strategies',
        sa.Column('offer_id', sa.UUID(), nullable=False),
        sa.Column('channels', postgresql.ARRAY(postgresql.ENUM('INTERNAL', 'JOBBOARD', 'NETWORK', 'AGENCY', name='search_channel', create_type=False)), nullable=False),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('status', postgresql.ENUM('PROPOSED', 'APPROVED', 'REJECTED', name='strategy_status', create_type=False), server_default='PROPOSED', nullable=False),
        sa.Column('validated_by', sa.UUID(), nullable=True),
        sa.Column('drh_comment', sa.Text(), nullable=True),
        sa.Column('id', sa.UUID(), server_default=sa.text('uuid_generate_v4()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['offer_id'], ['job_offers.id'], name=op.f('fk_recruitment_strategies_offer_id_job_offers')),
        sa.ForeignKeyConstraint(['validated_by'], ['users.id'], name=op.f('fk_recruitment_strategies_validated_by_users')),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_recruitment_strategies')),
    )
    op.create_index(op.f('ix_recruitment_strategies_offer_id'), 'recruitment_strategies', ['offer_id'], unique=False)
    op.create_table('evaluation_grids',
        sa.Column('offer_version_id', sa.UUID(), nullable=False),
        sa.Column('status', postgresql.ENUM('PROPOSED', 'FROZEN', name='grid_status', create_type=False), server_default='PROPOSED', nullable=False),
        sa.Column('proposed_by', sa.UUID(), nullable=False),
        sa.Column('validated_by', sa.UUID(), nullable=True),
        sa.Column('frozen_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('copied_from_grid_id', sa.UUID(), nullable=True),
        sa.Column('rejected_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('drh_comment', sa.Text(), nullable=True),
        sa.Column('id', sa.UUID(), server_default=sa.text('uuid_generate_v4()'), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['copied_from_grid_id'], ['evaluation_grids.id'], name=op.f('fk_evaluation_grids_copied_from_grid_id_evaluation_grids')),
        sa.ForeignKeyConstraint(['offer_version_id'], ['job_offer_versions.id'], name=op.f('fk_evaluation_grids_offer_version_id_job_offer_versions')),
        sa.ForeignKeyConstraint(['proposed_by'], ['users.id'], name=op.f('fk_evaluation_grids_proposed_by_users')),
        sa.ForeignKeyConstraint(['validated_by'], ['users.id'], name=op.f('fk_evaluation_grids_validated_by_users')),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_evaluation_grids')),
        sa.UniqueConstraint('offer_version_id', name=op.f('uq_evaluation_grids_offer_version_id')),
    )
    op.create_table('final_decisions',
        sa.Column('application_id', sa.UUID(), nullable=False),
        sa.Column('drh_vote', postgresql.ENUM('PENDING', 'APPROVE', 'REJECT', 'REQUEST_COMPLEMENT', name='final_vote', create_type=False), server_default='PENDING', nullable=False),
        sa.Column('drh_comment', sa.Text(), nullable=True),
        sa.Column('drh_voted_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('manager_vote', postgresql.ENUM('PENDING', 'APPROVE', 'REJECT', 'REQUEST_COMPLEMENT', name='final_vote', create_type=False), server_default='PENDING', nullable=False),
        sa.Column('manager_comment', sa.Text(), nullable=True),
        sa.Column('manager_voted_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('final_outcome', postgresql.ENUM('PENDING', 'SELECTED', 'NOT_SELECTED', 'COMPLEMENT', name='final_outcome', create_type=False), server_default='PENDING', nullable=False),
        sa.Column('record_comment', sa.Text(), nullable=True),
        sa.Column('recorded_by', sa.UUID(), nullable=True),
        sa.Column('recorded_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('id', sa.UUID(), server_default=sa.text('uuid_generate_v4()'), nullable=False),
        sa.ForeignKeyConstraint(['application_id'], ['applications.id'], name=op.f('fk_final_decisions_application_id_applications')),
        sa.ForeignKeyConstraint(['recorded_by'], ['users.id'], name=op.f('fk_final_decisions_recorded_by_users')),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_final_decisions')),
        sa.UniqueConstraint('application_id', name=op.f('uq_final_decisions_application_id')),
    )
    op.create_table('interview_evaluators',
        sa.Column('interview_id', sa.UUID(), nullable=False),
        sa.Column('evaluator_id', sa.UUID(), nullable=False),
        sa.Column('assigned_skills', postgresql.ARRAY(sa.Text()), server_default=sa.text("'{}'"), nullable=False),
        sa.Column('status', postgresql.ENUM('ASSIGNED', 'DECLINED', 'COMPLETED', name='evaluator_assignment_status', create_type=False), server_default='ASSIGNED', nullable=False),
        sa.Column('id', sa.UUID(), server_default=sa.text('uuid_generate_v4()'), nullable=False),
        sa.ForeignKeyConstraint(['evaluator_id'], ['users.id'], name=op.f('fk_interview_evaluators_evaluator_id_users')),
        sa.ForeignKeyConstraint(['interview_id'], ['interviews.id'], name=op.f('fk_interview_evaluators_interview_id_interviews'), ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_interview_evaluators')),
        sa.UniqueConstraint('interview_id', 'evaluator_id', name=op.f('uq_interview_evaluators_interview_id_evaluator_id')),
    )
    op.create_index(op.f('ix_interview_evaluators_evaluator_id'), 'interview_evaluators', ['evaluator_id'], unique=False)

    op.drop_index(op.f('ix_evaluations_offer_version_id'), table_name='evaluations')
    op.drop_constraint('fk_evaluations_offer_version_id_job_offer_versions', 'evaluations', type_='foreignkey')
    op.drop_column('evaluations', 'offer_version_id')
    op.drop_column('evaluations', 'ai_suggested_questions')
    op.drop_column('evaluations', 'status')
    op.drop_column('evaluations', 'assigned_skills')
    op.add_column('evaluations', sa.Column('grid_id', sa.UUID(), nullable=True))
    op.create_index(op.f('ix_evaluations_grid_id'), 'evaluations', ['grid_id'], unique=False)

    op.drop_index(op.f('ix_interviews_provider_invitee_uri'), table_name='interviews')
    op.drop_index(op.f('ix_interviews_provider_event_uri'), table_name='interviews')
    op.drop_column('interviews', 'provider_booking_status')
    op.drop_column('interviews', 'provider_reschedule_url')
    op.drop_column('interviews', 'provider_cancel_url')
    op.drop_column('interviews', 'provider_invitee_uri')
    op.drop_column('interviews', 'provider_event_uri')
    op.drop_column('interviews', 'calendar_provider')
    op.drop_index(op.f('ix_interviews_offer_version_id'), table_name='interviews')
    op.drop_constraint('fk_interviews_offer_version_id_job_offer_versions', 'interviews', type_='foreignkey')
    op.drop_column('interviews', 'offer_version_id')
    op.add_column('interviews', sa.Column('grid_id', sa.UUID(), nullable=True))
    op.create_index(op.f('ix_interviews_grid_id'), 'interviews', ['grid_id'], unique=False)

    op.drop_index(op.f('ix_evaluation_criteria_offer_id'), table_name='evaluation_criteria')
    op.drop_constraint('fk_evaluation_criteria_offer_id_job_offers', 'evaluation_criteria', type_='foreignkey')
    op.drop_column('evaluation_criteria', 'offer_id')
    op.add_column('evaluation_criteria', sa.Column('grid_id', sa.UUID(), nullable=True))
    op.create_index(op.f('ix_evaluation_criteria_grid_id'), 'evaluation_criteria', ['grid_id'], unique=False)

    op.add_column('document_chunks', sa.Column('application_id', sa.UUID(), nullable=True))
    op.add_column('document_chunks', sa.Column('offer_id', sa.UUID(), nullable=True))
    op.create_index(op.f('ix_document_chunks_application_id'), 'document_chunks', ['application_id'], unique=False)
    op.create_index(op.f('ix_document_chunks_offer_id_application_id'), 'document_chunks', ['offer_id', 'application_id'], unique=False)

    op.drop_constraint('fk_applications_decision_recorded_by_users', 'applications', type_='foreignkey')
    op.drop_column('applications', 'decision_recorded_at')
    op.drop_column('applications', 'decision_recorded_by')
    op.drop_column('applications', 'final_outcome')
    op.drop_column('applications', 'manager_voted_at')
    op.drop_column('applications', 'manager_comment')
    op.drop_column('applications', 'manager_vote')
    op.drop_column('applications', 'drh_voted_at')
    op.drop_column('applications', 'drh_comment')
    op.drop_column('applications', 'drh_vote')
    op.drop_column('applications', 'transmitted_at')

    op.drop_constraint('fk_job_offers_grid_validated_by_users', 'job_offers', type_='foreignkey')
    op.drop_constraint('fk_job_offers_strategy_validated_by_users', 'job_offers', type_='foreignkey')
    op.drop_column('job_offers', 'grid_frozen_at')
    op.drop_column('job_offers', 'grid_validated_by')
    op.drop_column('job_offers', 'strategy_drh_comment')
    op.drop_column('job_offers', 'strategy_validated_by')
    op.drop_column('job_offers', 'strategy_status')
    op.drop_column('job_offers', 'strategy_notes')
    op.drop_column('job_offers', 'strategy_channels')

    op.drop_column('recruitment_requests', 'proposed_criteria')
    op.drop_column('recruitment_requests', 'department')
    op.add_column('recruitment_requests', sa.Column('department_id', sa.UUID(), nullable=True))
    op.create_index(op.f('ix_recruitment_requests_department_id'), 'recruitment_requests', ['department_id'], unique=False)

    op.drop_column('users', 'department')
    op.add_column('users', sa.Column('department_id', sa.UUID(), nullable=True))
    op.create_index(op.f('ix_users_department_id'), 'users', ['department_id'], unique=False)

    op.execute('DROP TYPE IF EXISTS evaluation_status')
    op.execute('DROP TYPE IF EXISTS calendar_integration_status')
    op.execute('DROP TYPE IF EXISTS calendar_provider')
