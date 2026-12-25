-- Watchdog inside Snowflake. The main schedule is in Dagster; this one still works when Dagster is
-- down, which is exactly when a missing load would go unnoticed.
-- Run after the first `fdp ingest`, which creates the OPS tables. SYSADMIN can read and write them
-- because it inherits FDP_LOADER, their owner (see 03_roles.sql).
use role accountadmin;

grant execute task on account to role sysadmin;

use role sysadmin;

create or replace task fdp_prod.ops.watch_freshness
    warehouse = fdp_read_wh
    schedule = 'USING CRON 0 8 * * * Europe/Paris'
as
insert into fdp_prod.ops.incidents
    (incident_id, kind, severity, object_name, detail, status, opened_at)
select
    left(sha2('no_load_check|' || to_char(current_date()), 256), 12),
    'no_load_check',
    'high',
    'pipeline',
    'no file was checked in the last 30 hours',
    'open',
    sysdate()
from (select max(checked_at) as last_check from fdp_prod.ops.load_audit) as audit
where coalesce(audit.last_check, '2000-01-01'::timestamp_ntz) < dateadd(hour, -30, sysdate());

create or replace task fdp_prod.ops.trim_audit
    warehouse = fdp_read_wh
    after fdp_prod.ops.watch_freshness
as
delete from fdp_prod.ops.load_audit
where status = 'skipped' and checked_at < dateadd(day, -90, sysdate());

-- Children first, then the root: a root task cannot start with suspended children.
alter task fdp_prod.ops.trim_audit resume;
alter task fdp_prod.ops.watch_freshness resume;
