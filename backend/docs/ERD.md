# Backend Entity-Relationship Diagram

This ERD documents the current ORM schema and the Alembic schema at revision
`0002` (`0001` followed by `0002`). It includes all 16 tables present in the
current SQLAlchemy models. PostgreSQL `TIMESTAMPTZ` is shorthand for
`TIMESTAMP WITH TIME ZONE`; enum type names and `VECTOR` are PostgreSQL types.

```mermaid
erDiagram
    %% Identity and recruitment
    users {
        UUID id PK
        VARCHAR(320) email UK
        VARCHAR(255) password_hash
        VARCHAR(255) full_name
        role role
        VARCHAR(100) department
        TEXT[] skills
        BOOLEAN is_active
        TIMESTAMPTZ created_at
    }

    recruitment_requests {
        UUID id PK
        UUID requester_id FK
        VARCHAR(100) department
        VARCHAR(255) title
        request_reason reason
        TEXT[] locations
        INTEGER headcount
        DATE target_date
        TEXT missions
        TEXT[] must_have_skills
        TEXT[] learnable_skills
        JSONB proposed_criteria
        request_status status
        TEXT drh_comment
        TIMESTAMPTZ created_at
        TIMESTAMPTZ updated_at
    }

    job_offers {
        UUID id PK
        UUID request_id FK, UK
        UUID recruiter_id FK
        offer_status status
        UUID current_version_id FK
        search_channel[] strategy_channels
        TEXT strategy_notes
        strategy_status strategy_status
        UUID strategy_validated_by FK
        TEXT strategy_drh_comment
        UUID grid_validated_by FK
        TIMESTAMPTZ grid_frozen_at
        UUID closed_by FK
        TIMESTAMPTZ closed_at
        TIMESTAMPTZ created_at
    }

    job_offer_versions {
        UUID id PK
        UUID offer_id FK
        VARCHAR(20) version_number
        VARCHAR(255) title
        TEXT description
        TEXT[] locations
        TEXT qualifications
        TEXT conditions
        BOOLEAN is_frozen
        UUID created_by FK
        TIMESTAMPTZ created_at
    }

    evaluation_criteria {
        UUID id PK
        UUID offer_id FK
        VARCHAR(255) label
        criterion_category category
        INTEGER weight
        INTEGER max_score
    }

    %% Applications and candidate material
    candidates {
        UUID id PK
        VARCHAR(320) email UK
        VARCHAR(255) full_name
        VARCHAR(50) phone
        TIMESTAMPTZ anonymized_at
        TIMESTAMPTZ created_at
    }

    applications {
        UUID id PK
        UUID offer_id FK
        UUID candidate_id FK
        application_status status
        TEXT preselection_reason
        UUID preselected_by FK
        TEXT manager_opinion
        manager_stance manager_stance
        UUID manager_opinion_by FK
        TIMESTAMPTZ transmitted_at
        final_vote drh_vote
        TEXT drh_comment
        TIMESTAMPTZ drh_voted_at
        final_vote manager_vote
        TEXT manager_comment
        TIMESTAMPTZ manager_voted_at
        final_outcome final_outcome
        UUID decision_recorded_by FK
        TIMESTAMPTZ decision_recorded_at
        TIMESTAMPTZ evaluated_at
        TIMESTAMPTZ retention_expires_at
        BOOLEAN is_purged
        TIMESTAMPTZ created_at
    }

    documents {
        UUID id PK
        UUID application_id FK
        document_type doc_type
        VARCHAR(255) filename
        TEXT storage_path
        VARCHAR(100) mime_type
        TEXT extracted_text
        TIMESTAMPTZ uploaded_at
        BOOLEAN is_purged
        TIMESTAMPTZ purged_at
    }

    document_chunks {
        UUID id PK
        UUID document_id FK
        VARCHAR(255) section
        INTEGER page
        TEXT content
        VECTOR(1536) embedding
    }

    %% Scheduling and assessment
    availability_slots {
        UUID id PK
        UUID user_id FK
        TIMESTAMPTZ start_at
        TIMESTAMPTZ end_at
        BOOLEAN is_available
        TEXT reason
    }

    interviews {
        UUID id PK
        UUID application_id FK
        UUID offer_version_id FK
        interview_type interview_type
        TIMESTAMPTZ start_at
        TIMESTAMPTZ end_at
        JSONB proposed_slots
        TEXT candidate_constraint_text
        TEXT location_or_link
        TEXT candidate_instructions
        interview_status status
        UUID scheduled_by FK
        UUID rescheduled_from_id FK
        calendar_provider calendar_provider
        TEXT provider_event_uri
        TEXT provider_invitee_uri
        TEXT provider_cancel_url
        TEXT provider_reschedule_url
        VARCHAR(64) provider_booking_status
        TIMESTAMPTZ created_at
        TIMESTAMPTZ updated_at
    }

    evaluations {
        UUID id PK
        UUID interview_id FK
        UUID evaluator_id FK
        UUID offer_version_id FK
        TEXT[] assigned_skills
        evaluation_status status
        JSONB ai_suggested_questions
        TEXT overall_comment
        recommendation recommendation
        TIMESTAMPTZ submitted_at
    }

    evaluation_scores {
        UUID id PK
        UUID evaluation_id FK
        UUID criterion_id FK
        NUMERIC(5,2) score
        TEXT comment
    }

    %% Notifications, audit, and external calendar integration
    notifications {
        UUID id PK
        UUID user_id FK
        VARCHAR(64) type
        VARCHAR(255) title
        TEXT body
        VARCHAR(64) entity_type
        UUID entity_id
        BOOLEAN is_read
        TIMESTAMPTZ created_at
    }

    audit_logs {
        UUID id PK
        UUID actor_id
        VARCHAR(64) actor_role
        VARCHAR(64) action
        VARCHAR(64) entity_type
        UUID entity_id
        UUID offer_id
        UUID application_id
        VARCHAR(20) offer_version
        TEXT reason
        JSONB metadata
        TIMESTAMPTZ created_at
    }

    calendar_integrations {
        UUID id PK
        UUID user_id FK
        calendar_provider provider
        TEXT provider_user_uri
        TEXT provider_organization_uri
        TEXT access_token_encrypted
        TEXT refresh_token_encrypted
        TIMESTAMPTZ token_expires_at
        TEXT[] scopes
        calendar_integration_status status
        TIMESTAMPTZ created_at
        TIMESTAMPTZ updated_at
    }

    %% Required user references
    users ||--o{ recruitment_requests : requests
    users ||--o{ job_offers : recruits
    users ||--o{ job_offer_versions : creates
    users o|--o{ job_offers : strategy_approver
    users o|--o{ job_offers : grid_approver
    users o|--o{ job_offers : closes
    users ||--o{ availability_slots : availability
    users ||--o{ interviews : schedules
    users ||--o{ evaluations : evaluates
    users ||--o{ notifications : receives
    users ||--o{ calendar_integrations : connects

    %% Recruitment and application lifecycle
    recruitment_requests ||--o| job_offers : produces
    job_offers ||--o{ job_offer_versions : versions
    job_offers o{--o| job_offer_versions : current_version
    job_offers ||--o{ evaluation_criteria : defines
    job_offers ||--o{ applications : receives
    candidates ||--o{ applications : submits
    users o|--o{ applications : preselects
    users o|--o{ applications : records_manager_opinion
    users o|--o{ applications : records_decision
    applications ||--o{ documents : includes
    documents ||--o{ document_chunks : split_into

    %% Interview and evaluation lifecycle
    applications ||--o{ interviews : schedules
    job_offer_versions ||--o{ interviews : uses_version
    interviews o|--o{ interviews : rescheduled_from
    interviews ||--o{ evaluations : receives
    job_offer_versions ||--o{ evaluations : evaluates_version
    evaluations ||--o{ evaluation_scores : has_scores
    evaluation_criteria ||--o{ evaluation_scores : scored_by
```

## Entities and cardinalities

- A recruitment request is submitted by one user and can produce at most one
  job offer (`job_offers.request_id` is unique). An offer can have multiple
  versions and evaluation criteria; its `current_version_id` is optional.
- Candidates and job offers are many-to-many through `applications`. Each
  application is unique for an `(offer_id, candidate_id)` pair and carries
  workflow and decision state.
- Applications can have multiple documents and interviews. Document chunks
  belong to documents. Interviews and offer versions are evaluated by users
  through `evaluations`; each interview/evaluator pair is unique.
- Evaluations and criteria are associated through `evaluation_scores`, which
  stores the score and optional comment for each pair.
- Users can have availability slots, notifications, and calendar integrations.
  A calendar integration is unique per `(user_id, provider)`.
- SQLAlchemy models define foreign-key columns but do not declare
  `relationship()` properties. The cardinalities in the diagram are inferred
  from foreign keys and uniqueness constraints.

## Unique and check constraints

Unique constraints and indexes represented or relevant to the ERD:

- `users.email`, `candidates.email`, and `job_offers.request_id`.
- `job_offer_versions(offer_id, version_number)`.
- `applications(offer_id, candidate_id)`.
- `evaluations(interview_id, evaluator_id)`.
- `evaluation_scores(evaluation_id, criterion_id)`.
- `calendar_integrations(user_id, provider)`.
- Partial unique index on `audit_logs.metadata ->> 'confirmation_jti'` for
  rows whose action is `AI_SCHEDULING_COMMIT`.

Check constraints:

- Recruitment request `headcount > 0`.
- Evaluation criterion `weight > 0 AND weight <= 100`, and `max_score > 0`.
- Availability slot `end_at > start_at`.
- Interview start and end are either both null or both set, and end is after
  start when set.
- Evaluation score `score >= 0`.
- A live document must have filename, storage path, and MIME type; a purged
  document must have filename, storage path, and extracted text cleared.

Revision `0001` also installs database triggers that make `audit_logs`
append-only and prevent changes to frozen job-offer versions. Revision `0002`
removes the grid and criteria guard triggers along with the retired grid
tables.

`audit_logs` intentionally has no foreign keys so audit history survives
changes to its subjects. Its `actor_id`, `offer_id`, `application_id`, and
`entity_id` are therefore not modeled as relationships. Likewise,
`notifications.entity_id` is polymorphic and has no foreign key. Department
names are stored as strings; there is no `departments` table at the current
migration head.

## ORM and migration comparison

- Revision `0001` is an earlier schema. Revision `0002` consolidates it by
  dropping `departments`, `recruitment_strategies`, `evaluation_grids`,
  `final_decisions`, and `interview_evaluators`, and reshaping columns such as
  department references, evaluation criteria, applications, interviews, and
  evaluations. The ERD shows the resulting revision `0002` schema, not the
  historical `0001` layout.
- The current mapped tables and columns match the post-`0002` schema, with one
  configuration-dependent exception: the ORM uses
  `Vector(get_settings().embedding_dim)`, while the migration fixes the column
  at `VECTOR(1536)`. They match with the default embedding dimension of 1536;
  configuring another dimension would make the ORM and database disagree.
- The `0002` upgrade drops the old grid and evaluator-assignment tables but
  does not drop their PostgreSQL enum types (`grid_status` and
  `evaluator_assignment_status`). These are leftover, unused enum types at
  the migration head, not tables or relationships in the current ERD.

The diagram lists PostgreSQL column types and key markers. It omits defaults
and nullability from the Mermaid attribute labels for readability; these
remain defined in `app/models/tables.py` and the Alembic revisions.
