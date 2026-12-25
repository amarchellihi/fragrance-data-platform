-- One warehouse per use, so that the cost of each use can be read directly.
-- XSMALL everywhere: the data is small. Size up only with a query profile in hand.
use role sysadmin;

create warehouse if not exists fdp_load_wh
    warehouse_size = xsmall auto_suspend = 60 auto_resume = true
    initially_suspended = true statement_timeout_in_seconds = 600
    comment = 'Ingestion: PUT and COPY INTO';

create warehouse if not exists fdp_transform_wh
    warehouse_size = xsmall auto_suspend = 60 auto_resume = true
    initially_suspended = true statement_timeout_in_seconds = 1200
    comment = 'dbt';

create warehouse if not exists fdp_read_wh
    warehouse_size = xsmall auto_suspend = 60 auto_resume = true
    initially_suspended = true statement_timeout_in_seconds = 60
    comment = 'Analysts and the triage agent: short queries only';

-- Hard ceiling. Warn at 75 %, let running queries finish at 100 %, cut at 110 %.
use role accountadmin;

create resource monitor if not exists fdp_monthly_budget with
    credit_quota = 10
    frequency = monthly
    start_timestamp = immediately
    triggers
        on 75 percent do notify
        on 100 percent do suspend
        on 110 percent do suspend_immediate;

alter warehouse fdp_load_wh set resource_monitor = fdp_monthly_budget;
alter warehouse fdp_transform_wh set resource_monitor = fdp_monthly_budget;
alter warehouse fdp_read_wh set resource_monitor = fdp_monthly_budget;
