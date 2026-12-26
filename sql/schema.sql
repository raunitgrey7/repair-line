DROP TABLE IF EXISTS schedule, call_responses, waiting_list, visits, technicians, customers CASCADE;

CREATE TABLE customers (
    id          text PRIMARY KEY,
    name        text NOT NULL,
    phone       text NOT NULL,
    language    text NOT NULL CHECK (language IN ('en', 'hi')),
    do_not_call boolean NOT NULL DEFAULT false
);

CREATE TABLE technicians (
    id   text PRIMARY KEY,
    name text NOT NULL
);

CREATE TABLE visits (
    id          text PRIMARY KEY,
    customer_id text NOT NULL REFERENCES customers (id),
    visit_date  date NOT NULL,
    appliance   text NOT NULL,
    problem     text,
    landmark    text,
    status      text NOT NULL DEFAULT 'booked' CHECK (status IN
        ('booked', 'confirmed', 'rescheduled', 'cancelled', 'needs_human', 'offered'))
);

CREATE TABLE waiting_list (
    id              text PRIMARY KEY,
    customer_id     text NOT NULL REFERENCES customers (id),
    appliance       text NOT NULL,
    problem         text NOT NULL,
    landmark        text NOT NULL,
    preferred_slots text[] NOT NULL,
    waiting_since   timestamptz NOT NULL,
    visit_id        text REFERENCES visits (id)      -- set when a freed slot was given to them
);

-- One row for every key press and every unanswered call.
CREATE TABLE call_responses (
    id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    run_id      text NOT NULL,
    visit_id    text NOT NULL REFERENCES visits (id),
    attempt     int  NOT NULL,
    key_pressed text,
    result      text NOT NULL CHECK (result IN
        ('confirm', 'cancel', 'reschedule', 'wrong_key', 'no_answer')),
    created_at  timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE schedule (
    technician_id text NOT NULL REFERENCES technicians (id),
    visit_date    date NOT NULL,
    slot          text NOT NULL CHECK (slot IN ('09-11', '11-13', '14-16', '16-18')),
    visit_id      text NOT NULL REFERENCES visits (id),
    reason        text NOT NULL DEFAULT 'booked before the calls',
    -- The two rules that make double booking impossible, whatever the code does:
    CONSTRAINT one_visit_per_technician_slot UNIQUE (technician_id, visit_date, slot),
    CONSTRAINT one_slot_per_visit UNIQUE (visit_id)
);
