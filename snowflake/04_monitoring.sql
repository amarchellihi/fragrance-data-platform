-- Cost and usage, from the metadata that Snowflake keeps. ACCOUNT_USAGE lags by up to a few hours.
use role accountadmin;

create or replace view fdp_prod.ops.v_daily_credits as
select
    warehouse_name,
    to_date(start_time) as usage_date,
    sum(credits_used) as credits
from snowflake.account_usage.warehouse_metering_history
where warehouse_name like 'FDP_%'
group by warehouse_name, to_date(start_time);

-- Slowest queries of the last seven days, with the two usual causes: scanning too much, spilling.
create or replace view fdp_prod.ops.v_expensive_queries as
select
    query_id,
    query_tag,
    warehouse_name,
    total_elapsed_time / 1000 as elapsed_s,
    bytes_scanned,
    partitions_scanned / nullif(partitions_total, 0) as share_of_partitions_scanned,
    bytes_spilled_to_local_storage + bytes_spilled_to_remote_storage as bytes_spilled,
    left(query_text, 200) as query_start
from snowflake.account_usage.query_history
where
    warehouse_name like 'FDP_%'
    and start_time > dateadd(day, -7, current_timestamp())
qualify row_number() over (order by total_elapsed_time desc) <= 50;
