-- Access control. Each role can do its own job and nothing else.
--
--   role             raw      models   marts   ops
--   FDP_LOADER       write    -        -       write
--   FDP_TRANSFORMER  read     write    write   write
--   FDP_ANALYST      -        -        read    -
--   FDP_AGENT        read     read     read    read
--
-- "models" = staging, intermediate, reference, snapshots.
-- dbt creates its objects, so it needs CREATE on its schemas; it cannot touch RAW.
use role useradmin;

create role if not exists fdp_loader comment = 'Ingestion service';
create role if not exists fdp_transformer comment = 'dbt service';
create role if not exists fdp_analyst comment = 'Reads the marts';
create role if not exists fdp_agent comment = 'Triage agent: reads everything, changes nothing';

use role securityadmin;

-- SYSADMIN keeps control of what the project roles create.
grant role fdp_loader to role sysadmin;
grant role fdp_transformer to role sysadmin;
grant role fdp_analyst to role sysadmin;
grant role fdp_agent to role sysadmin;

grant usage on warehouse fdp_load_wh to role fdp_loader;
grant usage on warehouse fdp_transform_wh to role fdp_transformer;
grant usage on warehouse fdp_read_wh to role fdp_analyst;
grant usage on warehouse fdp_read_wh to role fdp_agent;

-- FDP_DEV
grant usage on database fdp_dev to role fdp_loader;
grant usage on database fdp_dev to role fdp_transformer;
grant usage on database fdp_dev to role fdp_analyst;
grant usage on database fdp_dev to role fdp_agent;

grant usage, create table, create stage on schema fdp_dev.raw to role fdp_loader;
grant usage, create table on schema fdp_dev.ops to role fdp_loader;

grant usage on schema fdp_dev.raw to role fdp_transformer;
grant select on all tables in schema fdp_dev.raw to role fdp_transformer;
grant select on future tables in schema fdp_dev.raw to role fdp_transformer;
grant usage on schema fdp_dev.ops to role fdp_transformer;
grant select, insert, update on all tables in schema fdp_dev.ops to role fdp_transformer;
grant select, insert, update on future tables in schema fdp_dev.ops to role fdp_transformer;
grant usage, create table, create view on schema fdp_dev.staging to role fdp_transformer;
grant usage, create table, create view on schema fdp_dev.intermediate to role fdp_transformer;
grant usage, create table, create view on schema fdp_dev.reference to role fdp_transformer;
grant usage, create table, create view on schema fdp_dev.snapshots to role fdp_transformer;
grant usage, create table, create view on schema fdp_dev.marts to role fdp_transformer;

grant usage on schema fdp_dev.marts to role fdp_analyst;
grant select on all tables in schema fdp_dev.marts to role fdp_analyst;
grant select on future tables in schema fdp_dev.marts to role fdp_analyst;

grant usage on schema fdp_dev.raw to role fdp_agent;
grant select on all tables in schema fdp_dev.raw to role fdp_agent;
grant select on future tables in schema fdp_dev.raw to role fdp_agent;
grant usage on schema fdp_dev.staging to role fdp_agent;
grant select on all tables in schema fdp_dev.staging to role fdp_agent;
grant select on future tables in schema fdp_dev.staging to role fdp_agent;
grant select on all views in schema fdp_dev.staging to role fdp_agent;
grant select on future views in schema fdp_dev.staging to role fdp_agent;
grant usage on schema fdp_dev.intermediate to role fdp_agent;
grant select on all tables in schema fdp_dev.intermediate to role fdp_agent;
grant select on future tables in schema fdp_dev.intermediate to role fdp_agent;
grant usage on schema fdp_dev.reference to role fdp_agent;
grant select on all tables in schema fdp_dev.reference to role fdp_agent;
grant select on future tables in schema fdp_dev.reference to role fdp_agent;
grant usage on schema fdp_dev.snapshots to role fdp_agent;
grant select on all tables in schema fdp_dev.snapshots to role fdp_agent;
grant select on future tables in schema fdp_dev.snapshots to role fdp_agent;
grant usage on schema fdp_dev.marts to role fdp_agent;
grant select on all tables in schema fdp_dev.marts to role fdp_agent;
grant select on future tables in schema fdp_dev.marts to role fdp_agent;
grant usage on schema fdp_dev.ops to role fdp_agent;
grant select on all tables in schema fdp_dev.ops to role fdp_agent;
grant select on future tables in schema fdp_dev.ops to role fdp_agent;

-- FDP_PROD
grant usage on database fdp_prod to role fdp_loader;
grant usage on database fdp_prod to role fdp_transformer;
grant usage on database fdp_prod to role fdp_analyst;
grant usage on database fdp_prod to role fdp_agent;

grant usage, create table, create stage on schema fdp_prod.raw to role fdp_loader;
grant usage, create table on schema fdp_prod.ops to role fdp_loader;

grant usage on schema fdp_prod.raw to role fdp_transformer;
grant select on all tables in schema fdp_prod.raw to role fdp_transformer;
grant select on future tables in schema fdp_prod.raw to role fdp_transformer;
grant usage on schema fdp_prod.ops to role fdp_transformer;
grant select, insert, update on all tables in schema fdp_prod.ops to role fdp_transformer;
grant select, insert, update on future tables in schema fdp_prod.ops to role fdp_transformer;
grant usage, create table, create view on schema fdp_prod.staging to role fdp_transformer;
grant usage, create table, create view on schema fdp_prod.intermediate to role fdp_transformer;
grant usage, create table, create view on schema fdp_prod.reference to role fdp_transformer;
grant usage, create table, create view on schema fdp_prod.snapshots to role fdp_transformer;
grant usage, create table, create view on schema fdp_prod.marts to role fdp_transformer;

grant usage on schema fdp_prod.marts to role fdp_analyst;
grant select on all tables in schema fdp_prod.marts to role fdp_analyst;
grant select on future tables in schema fdp_prod.marts to role fdp_analyst;

grant usage on schema fdp_prod.raw to role fdp_agent;
grant select on all tables in schema fdp_prod.raw to role fdp_agent;
grant select on future tables in schema fdp_prod.raw to role fdp_agent;
grant usage on schema fdp_prod.staging to role fdp_agent;
grant select on all tables in schema fdp_prod.staging to role fdp_agent;
grant select on future tables in schema fdp_prod.staging to role fdp_agent;
grant select on all views in schema fdp_prod.staging to role fdp_agent;
grant select on future views in schema fdp_prod.staging to role fdp_agent;
grant usage on schema fdp_prod.intermediate to role fdp_agent;
grant select on all tables in schema fdp_prod.intermediate to role fdp_agent;
grant select on future tables in schema fdp_prod.intermediate to role fdp_agent;
grant usage on schema fdp_prod.reference to role fdp_agent;
grant select on all tables in schema fdp_prod.reference to role fdp_agent;
grant select on future tables in schema fdp_prod.reference to role fdp_agent;
grant usage on schema fdp_prod.snapshots to role fdp_agent;
grant select on all tables in schema fdp_prod.snapshots to role fdp_agent;
grant select on future tables in schema fdp_prod.snapshots to role fdp_agent;
grant usage on schema fdp_prod.marts to role fdp_agent;
grant select on all tables in schema fdp_prod.marts to role fdp_agent;
grant select on future tables in schema fdp_prod.marts to role fdp_agent;
grant usage on schema fdp_prod.ops to role fdp_agent;
grant select on all tables in schema fdp_prod.ops to role fdp_agent;
grant select on future tables in schema fdp_prod.ops to role fdp_agent;
