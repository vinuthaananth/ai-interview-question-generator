CREATE TABLE IF NOT EXISTS public.question
(
    id bigint NOT NULL,
    answer text COLLATE pg_catalog."default",
    approved_by character varying(255) COLLATE pg_catalog."default",
    approved_date date,
    approved_time time(6) without time zone,
    domains character varying(255)[] COLLATE pg_catalog."default",
    notes character varying(255) COLLATE pg_catalog."default",
    question text COLLATE pg_catalog."default",
    status character varying(255) COLLATE pg_catalog."default",
    subtopics character varying(255)[] COLLATE pg_catalog."default",
    technologies character varying(255)[] COLLATE pg_catalog."default",
    uploaded_by character varying(255) COLLATE pg_catalog."default",
    uploaded_date date,
    uploaded_time time(6) without time zone,
    CONSTRAINT question_pkey PRIMARY KEY (id),
    CONSTRAINT question_status_check CHECK (status::text = ANY (ARRAY['APPROVED'::character varying, 'PENDING'::character varying, 'MODIFIED'::character varying, 'REJECTED'::character varying]::text[]))
)