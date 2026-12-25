-- One database per environment, same schemas in each.
-- Run order: 01 to 05. Every statement can be run again without damage.
use role sysadmin;

create database if not exists fdp_dev data_retention_time_in_days = 1;
create database if not exists fdp_prod data_retention_time_in_days = 7;

create schema if not exists fdp_dev.raw;
create schema if not exists fdp_dev.staging;
create schema if not exists fdp_dev.intermediate;
create schema if not exists fdp_dev.reference;
create schema if not exists fdp_dev.snapshots;
create schema if not exists fdp_dev.marts;
create schema if not exists fdp_dev.ops;

create schema if not exists fdp_prod.raw;
create schema if not exists fdp_prod.staging;
create schema if not exists fdp_prod.intermediate;
create schema if not exists fdp_prod.reference;
create schema if not exists fdp_prod.snapshots;
create schema if not exists fdp_prod.marts;
create schema if not exists fdp_prod.ops;
