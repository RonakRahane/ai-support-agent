"""Creates the full schema so the database can be built from migrations alone.

Revision ID: c3d4e5f6a7b8
Revises: b2c3d4e5f6a7
Create Date: 2026-08-15
"""

from __future__ import annotations

from alembic import op

revision = "c3d4e5f6a7b8"
down_revision = "b2c3d4e5f6a7"
branch_labels = None
depends_on = None


_TABLES: tuple[str, ...] = (
    """
    CREATE TABLE IF NOT EXISTS agents (
        id character varying(100) NOT NULL,
        user_id character varying(100) NOT NULL,
        name character varying(255) NOT NULL,
        description text,
        system_prompt text,
        model character varying(100),
        avatar character varying(500),
        is_active boolean,
        config jsonb,
        created_at timestamp without time zone,
        updated_at timestamp without time zone,
        CONSTRAINT agents_pkey PRIMARY KEY (id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS billing_customers (
        id uuid NOT NULL,
        user_id character varying(100) NOT NULL,
        polar_customer_id character varying(255),
        email character varying(255),
        created_at timestamp without time zone,
        updated_at timestamp without time zone,
        CONSTRAINT billing_customers_pkey PRIMARY KEY (id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS billing_events (
        id uuid NOT NULL,
        event_id character varying(255) NOT NULL,
        event_type character varying(100) NOT NULL,
        user_id character varying(100),
        payload jsonb,
        processed_at timestamp without time zone,
        created_at timestamp without time zone,
        CONSTRAINT billing_events_pkey PRIMARY KEY (id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS billing_subscriptions (
        id uuid NOT NULL,
        user_id character varying(100) NOT NULL,
        plan_slug character varying(50) NOT NULL,
        polar_subscription_id character varying(255),
        status character varying(50) NOT NULL,
        current_period_start timestamp without time zone,
        current_period_end timestamp without time zone,
        cancel_at_period_end boolean,
        created_at timestamp without time zone,
        updated_at timestamp without time zone,
        CONSTRAINT billing_subscriptions_pkey PRIMARY KEY (id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS conversations (
        id uuid NOT NULL,
        user_id character varying(100) NOT NULL,
        created_at timestamp without time zone,
        last_activity timestamp without time zone,
        status character varying(50),
        summary text,
        agent_id character varying(100),
        CONSTRAINT conversations_pkey PRIMARY KEY (id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS decision_traces (
        id uuid NOT NULL,
        trace_id character varying(100) NOT NULL,
        conversation_id uuid NOT NULL,
        action character varying(50) NOT NULL,
        reasoning text,
        input_data jsonb,
        output_data jsonb,
        confidence_score double precision,
        confidence_factors jsonb,
        policy_applied character varying(100),
        llm_tokens_used integer,
        duration_ms integer,
        created_at timestamp without time zone,
        CONSTRAINT decision_traces_pkey PRIMARY KEY (id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS documents (
        id uuid NOT NULL,
        user_id character varying(100) NOT NULL,
        title character varying(500) NOT NULL,
        content text NOT NULL,
        source_type character varying(50) NOT NULL,
        source_url character varying(2000),
        chunk_index integer,
        parent_doc_id uuid,
        embedding vector(1024),
        metadata jsonb,
        created_at timestamp without time zone,
        agent_id character varying(100),
        CONSTRAINT documents_pkey PRIMARY KEY (id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS escalations (
        id uuid NOT NULL,
        conversation_id uuid NOT NULL,
        ticket_id character varying(100) NOT NULL,
        status character varying(50),
        priority character varying(20) NOT NULL,
        reason text NOT NULL,
        context jsonb NOT NULL,
        assigned_to character varying(255),
        resolution_notes text,
        created_at timestamp without time zone,
        resolved_at timestamp without time zone,
        CONSTRAINT escalations_pkey PRIMARY KEY (id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS interaction_metrics (
        id uuid NOT NULL,
        user_id character varying(100) NOT NULL,
        conversation_id uuid NOT NULL,
        outcome character varying(50) NOT NULL,
        confidence_score double precision,
        resolution_time_ms integer,
        tokens_used integer,
        cost_usd double precision,
        query_category character varying(100),
        query_intent character varying(255),
        created_at timestamp without time zone,
        agent_id character varying(100),
        CONSTRAINT interaction_metrics_pkey PRIMARY KEY (id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS llm_models (
        id uuid NOT NULL,
        model_id character varying(255) NOT NULL,
        display_name character varying(255) NOT NULL,
        provider character varying(50) NOT NULL,
        description text,
        input_cost_per_1m double precision,
        output_cost_per_1m double precision,
        is_enabled boolean,
        is_default boolean,
        sort_order integer,
        created_at timestamp without time zone,
        updated_at timestamp without time zone,
        CONSTRAINT llm_models_pkey PRIMARY KEY (id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS messages (
        id uuid NOT NULL,
        conversation_id uuid NOT NULL,
        role character varying(20) NOT NULL,
        content text NOT NULL,
        sources jsonb,
        confidence_score double precision,
        faithfulness_verdict character varying(30),
        created_at timestamp without time zone,
        CONSTRAINT messages_pkey PRIMARY KEY (id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS plans (
        id uuid NOT NULL,
        slug character varying(50) NOT NULL,
        name character varying(100) NOT NULL,
        price_usd_month double precision,
        polar_product_id character varying(255),
        max_conversations_month integer,
        max_documents integer,
        max_stores integer,
        trace_retention_days integer,
        is_active boolean,
        created_at timestamp without time zone,
        CONSTRAINT plans_pkey PRIMARY KEY (id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS policies (
        id uuid NOT NULL,
        user_id character varying(100) NOT NULL,
        name character varying(100) NOT NULL,
        policy_type character varying(50) NOT NULL,
        pattern character varying(500),
        config jsonb,
        refusal_message text NOT NULL,
        is_active boolean,
        created_at timestamp without time zone,
        agent_id character varying(100),
        CONSTRAINT policies_pkey PRIMARY KEY (id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS shopify_connections (
        id uuid NOT NULL,
        user_id character varying(100) NOT NULL,
        shop_domain character varying(255) NOT NULL,
        access_token_encrypted text NOT NULL,
        scopes text NOT NULL,
        status character varying(30) NOT NULL,
        shop_name character varying(255),
        last_error text,
        last_verified_at timestamp without time zone,
        installed_at timestamp without time zone,
        updated_at timestamp without time zone,
        agent_id character varying(100),
        CONSTRAINT shopify_connections_pkey PRIMARY KEY (id),
        CONSTRAINT uq_shopify_user_shop UNIQUE (user_id, shop_domain)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS shopify_webhook_events (
        id uuid NOT NULL,
        event_id character varying(255) NOT NULL,
        topic character varying(100) NOT NULL,
        shop_domain character varying(255) NOT NULL,
        payload jsonb,
        processed_at timestamp without time zone,
        created_at timestamp without time zone,
        CONSTRAINT shopify_webhook_events_pkey PRIMARY KEY (id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS tool_calls (
        id uuid NOT NULL,
        trace_id character varying(100) NOT NULL,
        conversation_id uuid NOT NULL,
        user_id character varying(100) NOT NULL,
        tool_name character varying(100) NOT NULL,
        iteration integer,
        arguments jsonb,
        result_summary jsonb,
        success boolean,
        error text,
        is_terminal boolean,
        duration_ms integer,
        created_at timestamp without time zone,
        agent_id character varying(100),
        CONSTRAINT tool_calls_pkey PRIMARY KEY (id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS unanswered_queries (
        id uuid NOT NULL,
        user_id character varying(100) NOT NULL,
        query text NOT NULL,
        intent character varying(255),
        category character varying(100),
        reason character varying(255),
        created_at timestamp without time zone,
        agent_id character varying(100),
        CONSTRAINT unanswered_queries_pkey PRIMARY KEY (id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS usage_counters (
        id uuid NOT NULL,
        user_id character varying(100) NOT NULL,
        period character varying(7) NOT NULL,
        feature character varying(50) NOT NULL,
        count integer NOT NULL,
        updated_at timestamp without time zone,
        agent_id character varying(100),
        CONSTRAINT usage_counters_pkey PRIMARY KEY (id),
        CONSTRAINT uq_usage_user_period_feature UNIQUE (user_id, period, feature)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS usage_logs (
        id uuid NOT NULL,
        user_id character varying(100) NOT NULL,
        action character varying(50) NOT NULL,
        tokens_used integer,
        model character varying(50),
        cost_usd double precision,
        created_at timestamp without time zone,
        agent_id character varying(100),
        CONSTRAINT usage_logs_pkey PRIMARY KEY (id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS users (
        id character varying(100) NOT NULL,
        email character varying(255),
        created_at timestamp without time zone,
        CONSTRAINT users_pkey PRIMARY KEY (id)
    )
    """,
)

_FOREIGN_KEYS: tuple[tuple[str, str, str], ...] = (
    ("agents", "agents_user_id_fkey",
     "FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE"),
    ("billing_customers", "billing_customers_user_id_fkey",
     "FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE"),
    ("billing_subscriptions", "billing_subscriptions_user_id_fkey",
     "FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE"),
    ("conversations", "fk_conversations_agent_id",
     "FOREIGN KEY (agent_id) REFERENCES agents(id) ON DELETE CASCADE"),
    ("decision_traces", "decision_traces_conversation_id_fkey",
     "FOREIGN KEY (conversation_id) REFERENCES conversations(id) ON DELETE CASCADE"),
    ("documents", "fk_documents_agent_id",
     "FOREIGN KEY (agent_id) REFERENCES agents(id) ON DELETE CASCADE"),
    ("escalations", "escalations_conversation_id_fkey",
     "FOREIGN KEY (conversation_id) REFERENCES conversations(id) ON DELETE CASCADE"),
    ("interaction_metrics", "fk_interaction_metrics_agent_id",
     "FOREIGN KEY (agent_id) REFERENCES agents(id) ON DELETE CASCADE"),
    ("interaction_metrics", "interaction_metrics_conversation_id_fkey",
     "FOREIGN KEY (conversation_id) REFERENCES conversations(id) ON DELETE CASCADE"),
    ("messages", "messages_conversation_id_fkey",
     "FOREIGN KEY (conversation_id) REFERENCES conversations(id)"),
    ("policies", "fk_policies_agent_id",
     "FOREIGN KEY (agent_id) REFERENCES agents(id) ON DELETE CASCADE"),
    ("shopify_connections", "fk_shopify_connections_agent_id",
     "FOREIGN KEY (agent_id) REFERENCES agents(id) ON DELETE CASCADE"),
    ("tool_calls", "fk_tool_calls_agent_id",
     "FOREIGN KEY (agent_id) REFERENCES agents(id) ON DELETE CASCADE"),
    ("tool_calls", "tool_calls_conversation_id_fkey",
     "FOREIGN KEY (conversation_id) REFERENCES conversations(id) ON DELETE CASCADE"),
    ("unanswered_queries", "fk_unanswered_queries_agent_id",
     "FOREIGN KEY (agent_id) REFERENCES agents(id) ON DELETE CASCADE"),
    ("usage_counters", "fk_usage_counters_agent_id",
     "FOREIGN KEY (agent_id) REFERENCES agents(id) ON DELETE CASCADE"),
    ("usage_logs", "fk_usage_logs_agent_id",
     "FOREIGN KEY (agent_id) REFERENCES agents(id) ON DELETE CASCADE"),
)

_INDEXES: tuple[str, ...] = (
    "CREATE INDEX IF NOT EXISTS ix_agents_user_id ON public.agents USING btree (user_id)",
    "CREATE INDEX IF NOT EXISTS ix_billing_customers_polar_customer_id ON public.billing_customers USING btree (polar_customer_id)",
    "CREATE INDEX IF NOT EXISTS ix_billing_events_user_id ON public.billing_events USING btree (user_id)",
    "CREATE INDEX IF NOT EXISTS ix_billing_subscriptions_polar_subscription_id ON public.billing_subscriptions USING btree (polar_subscription_id)",
    "CREATE INDEX IF NOT EXISTS ix_conversations_agent_id ON public.conversations USING btree (agent_id)",
    "CREATE INDEX IF NOT EXISTS ix_conversations_user_id ON public.conversations USING btree (user_id)",
    "CREATE INDEX IF NOT EXISTS ix_decision_traces_trace_id ON public.decision_traces USING btree (trace_id)",
    "CREATE INDEX IF NOT EXISTS ix_documents_agent_id ON public.documents USING btree (agent_id)",
    "CREATE INDEX IF NOT EXISTS ix_documents_parent_doc_id ON public.documents USING btree (parent_doc_id)",
    "CREATE INDEX IF NOT EXISTS ix_documents_user_id ON public.documents USING btree (user_id)",
    "CREATE INDEX IF NOT EXISTS ix_documents_user_parent ON public.documents USING btree (user_id, parent_doc_id)",
    "CREATE INDEX IF NOT EXISTS ix_escalations_status_priority ON public.escalations USING btree (status, priority)",
    "CREATE INDEX IF NOT EXISTS ix_interaction_metrics_agent_id ON public.interaction_metrics USING btree (agent_id)",
    "CREATE INDEX IF NOT EXISTS ix_metrics_outcome ON public.interaction_metrics USING btree (outcome, created_at)",
    "CREATE INDEX IF NOT EXISTS ix_metrics_user_date ON public.interaction_metrics USING btree (user_id, created_at)",
    "CREATE INDEX IF NOT EXISTS ix_policies_agent_id ON public.policies USING btree (agent_id)",
    "CREATE INDEX IF NOT EXISTS ix_policies_user_active ON public.policies USING btree (user_id, is_active)",
    "CREATE INDEX IF NOT EXISTS ix_shopify_connections_agent_id ON public.shopify_connections USING btree (agent_id)",
    "CREATE INDEX IF NOT EXISTS ix_shopify_connections_user_id ON public.shopify_connections USING btree (user_id)",
    "CREATE INDEX IF NOT EXISTS ix_shopify_user_status ON public.shopify_connections USING btree (user_id, status)",
    "CREATE INDEX IF NOT EXISTS ix_shopify_webhook_events_shop_domain ON public.shopify_webhook_events USING btree (shop_domain)",
    "CREATE INDEX IF NOT EXISTS ix_tool_calls_agent_id ON public.tool_calls USING btree (agent_id)",
    "CREATE INDEX IF NOT EXISTS ix_tool_calls_conversation_created ON public.tool_calls USING btree (conversation_id, created_at)",
    "CREATE INDEX IF NOT EXISTS ix_tool_calls_trace_id ON public.tool_calls USING btree (trace_id)",
    "CREATE INDEX IF NOT EXISTS ix_tool_calls_user_tool ON public.tool_calls USING btree (user_id, tool_name)",
    "CREATE INDEX IF NOT EXISTS ix_traces_conversation_created ON public.decision_traces USING btree (conversation_id, created_at)",
    "CREATE INDEX IF NOT EXISTS ix_unanswered_category_created ON public.unanswered_queries USING btree (category, created_at)",
    "CREATE INDEX IF NOT EXISTS ix_unanswered_queries_agent_id ON public.unanswered_queries USING btree (agent_id)",
    "CREATE INDEX IF NOT EXISTS ix_unanswered_queries_user_id ON public.unanswered_queries USING btree (user_id)",
    "CREATE INDEX IF NOT EXISTS ix_usage_counters_agent_id ON public.usage_counters USING btree (agent_id)",
    "CREATE INDEX IF NOT EXISTS ix_usage_counters_user_period ON public.usage_counters USING btree (user_id, period)",
    "CREATE INDEX IF NOT EXISTS ix_usage_logs_agent_id ON public.usage_logs USING btree (agent_id)",
    "CREATE INDEX IF NOT EXISTS ix_usage_user_date ON public.usage_logs USING btree (user_id, created_at)",
    "CREATE UNIQUE INDEX IF NOT EXISTS ix_billing_customers_user_id ON public.billing_customers USING btree (user_id)",
    "CREATE UNIQUE INDEX IF NOT EXISTS ix_billing_events_event_id ON public.billing_events USING btree (event_id)",
    "CREATE UNIQUE INDEX IF NOT EXISTS ix_billing_subscriptions_user_id ON public.billing_subscriptions USING btree (user_id)",
    "CREATE UNIQUE INDEX IF NOT EXISTS ix_escalations_ticket_id ON public.escalations USING btree (ticket_id)",
    "CREATE UNIQUE INDEX IF NOT EXISTS ix_llm_models_model_id ON public.llm_models USING btree (model_id)",
    "CREATE UNIQUE INDEX IF NOT EXISTS ix_plans_slug ON public.plans USING btree (slug)",
    "CREATE UNIQUE INDEX IF NOT EXISTS ix_shopify_webhook_events_event_id ON public.shopify_webhook_events USING btree (event_id)",
    "CREATE UNIQUE INDEX IF NOT EXISTS ix_users_email ON public.users USING btree (email)",
)

_LLM_MODEL_SEED = """
INSERT INTO llm_models (
    id, model_id, display_name, provider, description,
    input_cost_per_1m, output_cost_per_1m, is_enabled, is_default, sort_order,
    created_at, updated_at
)
VALUES
    (gen_random_uuid(), 'google/gemma-3n-e2b-it:free',
     'Gemma 3N E2B (Free) — Fast', 'openrouter',
     'Google''s efficient instruction-tuned model. Free tier.',
     0.0, 0.0, true, true, 0, now() AT TIME ZONE 'UTC', now() AT TIME ZONE 'UTC'),
    (gen_random_uuid(), 'anthropic/claude-sonnet-4',
     'Claude Sonnet 4 — Premium', 'openrouter',
     'Anthropic''s latest premium reasoning model.',
     3.0, 15.0, true, false, 1, now() AT TIME ZONE 'UTC', now() AT TIME ZONE 'UTC'),
    (gen_random_uuid(), 'deepseek/deepseek-r1-0528:free',
     'DeepSeek R1 (Free) — Reasoning', 'openrouter',
     'DeepSeek reasoning model with strong math and code ability. Free tier.',
     0.0, 0.0, true, false, 2, now() AT TIME ZONE 'UTC', now() AT TIME ZONE 'UTC'),
    (gen_random_uuid(), 'google/gemini-2.5-flash',
     'Gemini 2.5 Flash — Balanced', 'openrouter',
     'Google''s balanced speed/quality model.',
     0.15, 0.60, true, false, 3, now() AT TIME ZONE 'UTC', now() AT TIME ZONE 'UTC'),
    (gen_random_uuid(), 'moonshotai/kimi-k2:free',
     'Kimi K2 (Free) — Multilingual', 'openrouter',
     'Moonshot multilingual assistant. Free tier.',
     0.0, 0.0, true, false, 4, now() AT TIME ZONE 'UTC', now() AT TIME ZONE 'UTC'),
    (gen_random_uuid(), 'nvidia/nemotron-ultra-253b:free',
     'Nemotron Ultra 253B (Free) — Large', 'openrouter',
     'NVIDIA''s large-scale reasoning model. Free tier.',
     0.0, 0.0, true, false, 5, now() AT TIME ZONE 'UTC', now() AT TIME ZONE 'UTC'),
    (gen_random_uuid(), 'qwen/qwen3-coder:free',
     'Qwen3 Coder (Free) — Code', 'openrouter',
     'Alibaba''s code-specialized model. Free tier.',
     0.0, 0.0, false, false, 6, now() AT TIME ZONE 'UTC', now() AT TIME ZONE 'UTC')
ON CONFLICT (model_id) DO NOTHING
"""


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    for statement in _TABLES:
        op.execute(statement)

    for table, name, definition in _FOREIGN_KEYS:
        op.execute(
            f"""
            DO $$
            BEGIN
                IF NOT EXISTS (
                    SELECT 1 FROM pg_constraint
                     WHERE conname = '{name}'
                       AND conrelid = '{table}'::regclass
                ) THEN
                    ALTER TABLE {table} ADD CONSTRAINT {name} {definition};
                END IF;
            END $$;
            """
        )

    for statement in _INDEXES:
        op.execute(statement)

    op.execute(_LLM_MODEL_SEED)


def downgrade() -> None:
    raise NotImplementedError(
        "The baseline revision cannot be downgraded — it would drop the entire "
        "schema. Restore from a backup instead."
    )
