# 0004. psycopg 3 is the only Postgres driver

Status: proposed, 2026-12-19

## Decision

The API, the worker and migrations all use psycopg 3 (`postgresql+psycopg://`). The architecture
names asyncpg.

## Why

An order and the job that sends its SMS must be saved in one transaction. Procrastinate can join the
app's transaction only through a psycopg connection, and it installs psycopg anyway. With asyncpg we
would run two drivers and insert jobs with hand-written SQL.

psycopg is a little slower than asyncpg. That does not matter at DiviMart's size.
