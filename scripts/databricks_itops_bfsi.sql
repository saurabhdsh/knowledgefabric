-- Weave demo: BFSI ITOPS warehouse (Unity Catalog)
-- Catalog/schema: workspace.itops_bfsi
-- Product / infrastructure vendors only (no IT services firms).

CREATE SCHEMA IF NOT EXISTS workspace.itops_bfsi
COMMENT 'Weave Knowledge Fabric demo — BFSI IT operations with measured FK relationships';

-- --------------------------------------------------------------------------
-- Organization & people
-- --------------------------------------------------------------------------

CREATE OR REPLACE TABLE workspace.itops_bfsi.business_units (
  bu_id            STRING NOT NULL,
  bu_name          STRING NOT NULL,
  bu_code          STRING NOT NULL,
  region           STRING,
  cost_center      STRING,
  criticality      STRING
) USING DELTA;

CREATE OR REPLACE TABLE workspace.itops_bfsi.locations (
  location_id      STRING NOT NULL,
  location_name    STRING NOT NULL,
  location_type    STRING NOT NULL,
  city             STRING,
  country          STRING,
  region           STRING,
  timezone         STRING,
  is_dr_site       BOOLEAN
) USING DELTA;

CREATE OR REPLACE TABLE workspace.itops_bfsi.vendors (
  vendor_id        STRING NOT NULL,
  vendor_name      STRING NOT NULL,
  vendor_category  STRING NOT NULL,
  support_tier     STRING,
  contract_ref     STRING,
  status           STRING
) USING DELTA;

CREATE OR REPLACE TABLE workspace.itops_bfsi.assignment_groups (
  group_id         STRING NOT NULL,
  group_name       STRING NOT NULL,
  bu_id            STRING,
  manager_emp_id   STRING,
  queue_email      STRING,
  on_call_rota     STRING
) USING DELTA;

CREATE OR REPLACE TABLE workspace.itops_bfsi.employees (
  emp_id           STRING NOT NULL,
  employee_number  STRING NOT NULL,
  first_name       STRING NOT NULL,
  last_name        STRING NOT NULL,
  email            STRING,
  role_title       STRING,
  support_level    STRING,
  group_id         STRING,
  location_id      STRING,
  hire_date        DATE,
  status           STRING
) USING DELTA;

-- --------------------------------------------------------------------------
-- Service & CMDB
-- --------------------------------------------------------------------------

CREATE OR REPLACE TABLE workspace.itops_bfsi.environments (
  env_id           STRING NOT NULL,
  env_name         STRING NOT NULL,
  env_code         STRING NOT NULL,
  risk_level       STRING
) USING DELTA;

CREATE OR REPLACE TABLE workspace.itops_bfsi.business_services (
  service_id       STRING NOT NULL,
  service_name     STRING NOT NULL,
  service_code     STRING NOT NULL,
  bu_id            STRING NOT NULL,
  criticality      STRING NOT NULL,
  channel          STRING,
  owner_group_id   STRING,
  sla_id           STRING,
  status           STRING
) USING DELTA;

CREATE OR REPLACE TABLE workspace.itops_bfsi.applications (
  app_id           STRING NOT NULL,
  app_name         STRING NOT NULL,
  app_code         STRING NOT NULL,
  service_id       STRING NOT NULL,
  vendor_id        STRING,
  tech_stack       STRING,
  tier             STRING,
  owner_group_id   STRING,
  status           STRING
) USING DELTA;

CREATE OR REPLACE TABLE workspace.itops_bfsi.cmdb_cis (
  ci_id            STRING NOT NULL,
  ci_name          STRING NOT NULL,
  ci_class         STRING NOT NULL,
  app_id           STRING,
  env_id           STRING NOT NULL,
  location_id      STRING,
  vendor_id        STRING,
  ip_address       STRING,
  hostname         STRING,
  criticality      STRING,
  lifecycle_status STRING,
  last_discovered  TIMESTAMP
) USING DELTA;

CREATE OR REPLACE TABLE workspace.itops_bfsi.ci_relationships (
  rel_id           STRING NOT NULL,
  parent_ci_id     STRING NOT NULL,
  child_ci_id      STRING NOT NULL,
  relationship_type STRING NOT NULL
) USING DELTA;

-- --------------------------------------------------------------------------
-- SLAs & compliance
-- --------------------------------------------------------------------------

CREATE OR REPLACE TABLE workspace.itops_bfsi.slas (
  sla_id           STRING NOT NULL,
  sla_name         STRING NOT NULL,
  priority         STRING NOT NULL,
  response_mins    INT,
  resolve_mins     INT,
  coverage_window  STRING
) USING DELTA;

CREATE OR REPLACE TABLE workspace.itops_bfsi.compliance_controls (
  control_id       STRING NOT NULL,
  control_name     STRING NOT NULL,
  framework        STRING NOT NULL,
  description      STRING,
  owner_group_id   STRING
) USING DELTA;

-- --------------------------------------------------------------------------
-- Operations ticketing
-- --------------------------------------------------------------------------

CREATE OR REPLACE TABLE workspace.itops_bfsi.incidents (
  incident_id      STRING NOT NULL,
  incident_number  STRING NOT NULL,
  short_description STRING NOT NULL,
  description      STRING,
  priority         STRING NOT NULL,
  urgency          STRING,
  impact           STRING,
  state            STRING NOT NULL,
  category         STRING,
  subcategory      STRING,
  service_id       STRING,
  assignment_group_id STRING,
  assigned_to      STRING,
  opened_at        TIMESTAMP NOT NULL,
  resolved_at      TIMESTAMP,
  closed_at        TIMESTAMP,
  resolved_by      STRING,
  resolution_code  STRING,
  resolution_notes STRING,
  problem_id       STRING,
  change_id        STRING,
  customer_impact_count INT,
  channel          STRING,
  is_major         BOOLEAN
) USING DELTA;

CREATE OR REPLACE TABLE workspace.itops_bfsi.incident_work_notes (
  note_id          STRING NOT NULL,
  incident_id      STRING NOT NULL,
  note_ts          TIMESTAMP NOT NULL,
  author_emp_id    STRING,
  note_type        STRING,
  note_text        STRING
) USING DELTA;

CREATE OR REPLACE TABLE workspace.itops_bfsi.problems (
  problem_id       STRING NOT NULL,
  problem_number   STRING NOT NULL,
  short_description STRING NOT NULL,
  root_cause       STRING,
  status           STRING NOT NULL,
  priority         STRING,
  service_id       STRING,
  assignment_group_id STRING,
  known_error_id   STRING,
  opened_at        TIMESTAMP,
  closed_at        TIMESTAMP
) USING DELTA;

CREATE OR REPLACE TABLE workspace.itops_bfsi.known_errors (
  known_error_id   STRING NOT NULL,
  ke_number        STRING NOT NULL,
  short_description STRING NOT NULL,
  workaround       STRING,
  permanent_fix  STRING,
  status           STRING,
  service_id       STRING
) USING DELTA;

CREATE OR REPLACE TABLE workspace.itops_bfsi.changes (
  change_id        STRING NOT NULL,
  change_number    STRING NOT NULL,
  short_description STRING NOT NULL,
  change_type      STRING NOT NULL,
  risk             STRING,
  state            STRING NOT NULL,
  service_id       STRING,
  assignment_group_id STRING,
  requested_by     STRING,
  cab_required     BOOLEAN,
  planned_start    TIMESTAMP,
  planned_end      TIMESTAMP,
  actual_start     TIMESTAMP,
  actual_end       TIMESTAMP,
  implementation_notes STRING,
  backout_plan     STRING,
  compliance_tag   STRING
) USING DELTA;

CREATE OR REPLACE TABLE workspace.itops_bfsi.change_tasks (
  task_id          STRING NOT NULL,
  change_id        STRING NOT NULL,
  task_number      STRING NOT NULL,
  task_type        STRING NOT NULL,
  state            STRING,
  assigned_to      STRING,
  planned_start    TIMESTAMP,
  planned_end      TIMESTAMP,
  description      STRING
) USING DELTA;

CREATE OR REPLACE TABLE workspace.itops_bfsi.releases (
  release_id       STRING NOT NULL,
  release_number   STRING NOT NULL,
  release_name     STRING NOT NULL,
  release_type     STRING,
  state            STRING,
  service_id       STRING,
  change_id        STRING,
  planned_date     DATE,
  deployed_date    DATE
) USING DELTA;

CREATE OR REPLACE TABLE workspace.itops_bfsi.service_requests (
  request_id       STRING NOT NULL,
  request_number   STRING NOT NULL,
  short_description STRING NOT NULL,
  request_type     STRING,
  state            STRING NOT NULL,
  requested_for    STRING,
  assignment_group_id STRING,
  opened_at        TIMESTAMP,
  closed_at        TIMESTAMP
) USING DELTA;

-- --------------------------------------------------------------------------
-- Monitoring, outages, MIM
-- --------------------------------------------------------------------------

CREATE OR REPLACE TABLE workspace.itops_bfsi.monitoring_alerts (
  alert_id         STRING NOT NULL,
  alert_source     STRING NOT NULL,
  severity         STRING NOT NULL,
  alert_name       STRING NOT NULL,
  ci_id            STRING,
  service_id       STRING,
  fired_at         TIMESTAMP NOT NULL,
  cleared_at       TIMESTAMP,
  status           STRING,
  metric_name      STRING,
  metric_value     DOUBLE
) USING DELTA;

CREATE OR REPLACE TABLE workspace.itops_bfsi.outages (
  outage_id        STRING NOT NULL,
  outage_number    STRING NOT NULL,
  title            STRING NOT NULL,
  service_id       STRING NOT NULL,
  incident_id      STRING,
  severity         STRING,
  started_at       TIMESTAMP NOT NULL,
  ended_at         TIMESTAMP,
  channel          STRING,
  customers_impacted INT,
  root_cause_summary STRING,
  status           STRING
) USING DELTA;

CREATE OR REPLACE TABLE workspace.itops_bfsi.major_incident_bridges (
  bridge_id        STRING NOT NULL,
  incident_id      STRING NOT NULL,
  bridge_name      STRING NOT NULL,
  opened_at        TIMESTAMP NOT NULL,
  closed_at        TIMESTAMP,
  facilitator_emp_id STRING,
  bridge_url       STRING,
  status           STRING
) USING DELTA;

CREATE OR REPLACE TABLE workspace.itops_bfsi.sla_breaches (
  breach_id        STRING NOT NULL,
  sla_id           STRING NOT NULL,
  incident_id      STRING NOT NULL,
  breach_type      STRING NOT NULL,
  breached_at      TIMESTAMP NOT NULL,
  target_mins      INT,
  actual_mins      INT
) USING DELTA;

-- --------------------------------------------------------------------------
-- Link / bridge tables
-- --------------------------------------------------------------------------

CREATE OR REPLACE TABLE workspace.itops_bfsi.incident_cis (
  incident_id      STRING NOT NULL,
  ci_id            STRING NOT NULL,
  link_role        STRING
) USING DELTA;

CREATE OR REPLACE TABLE workspace.itops_bfsi.incident_services (
  incident_id      STRING NOT NULL,
  service_id       STRING NOT NULL,
  impact_level     STRING
) USING DELTA;

CREATE OR REPLACE TABLE workspace.itops_bfsi.change_cis (
  change_id        STRING NOT NULL,
  ci_id            STRING NOT NULL,
  change_action    STRING
) USING DELTA;

CREATE OR REPLACE TABLE workspace.itops_bfsi.alert_to_incident (
  alert_id         STRING NOT NULL,
  incident_id      STRING NOT NULL,
  correlation_type STRING
) USING DELTA;
