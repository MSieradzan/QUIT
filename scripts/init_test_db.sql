-- Runs once when the postgres container's data volume is first created
-- (docker-entrypoint-initdb.d). Creates the second database used by the
-- pg_conn test fixture (design.md §4) alongside the dev "quant" database
-- the container's own POSTGRES_DB already creates.
CREATE DATABASE quant_test;
