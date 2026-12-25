# Running on Snowflake

The loading code and the dbt models pass on an emulator. The scripts for roles, warehouses, budget and
tasks have only been checked by static tests. Run them on a trial account first.

1. Install: `pip install -c constraints.txt -e ".[snowflake]"`
2. In Snowsight, run `snowflake/01_databases.sql`, `02_warehouses_and_cost.sql` and `03_roles.sql`,
   in this order. Script 02 creates a resource monitor and needs ACCOUNTADMIN.
3. Give the project roles to your user:

   ```sql
   use role securityadmin;
   grant role fdp_loader to user <you>;
   grant role fdp_transformer to user <you>;
   grant role fdp_agent to user <you>;
   ```

4. Set the connection. Key-pair authentication is recommended; `SNOWFLAKE_PASSWORD` also works where
   the account allows it.

   ```bash
   export FDP_TARGET=snowflake SNOWFLAKE_DATABASE=FDP_DEV
   export SNOWFLAKE_ACCOUNT=... SNOWFLAKE_USER=... SNOWFLAKE_PRIVATE_KEY_PATH=...
   ```

   PowerShell: `$env:FDP_TARGET = "snowflake"`, and so on.

5. `fdp backfill`, then `fdp monitor`.
6. After a first run on FDP_PROD, `04_monitoring.sql` and `05_tasks.sql`.

To read the cost: `select * from fdp_prod.ops.v_daily_credits order by usage_date desc;`
