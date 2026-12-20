-- Runs once, when the database volume is first created.
-- Migrations run as divimart_owner; the API and worker connect as divimart_app, which owns nothing.
CREATE ROLE divimart_owner LOGIN;
CREATE ROLE divimart_app LOGIN;
ALTER DATABASE divimart OWNER TO divimart_owner;
