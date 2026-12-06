\getenv auth_app_password AUTH_APP_PASSWORD
\getenv auth_migrator_password AUTH_MIGRATOR_PASSWORD
\getenv todo_app_password TODO_APP_PASSWORD
\getenv todo_migrator_password TODO_MIGRATOR_PASSWORD

CREATE ROLE auth_app LOGIN PASSWORD :'auth_app_password';
CREATE ROLE auth_migrator LOGIN PASSWORD :'auth_migrator_password';
CREATE ROLE todo_app LOGIN PASSWORD :'todo_app_password';
CREATE ROLE todo_migrator LOGIN PASSWORD :'todo_migrator_password';

CREATE DATABASE auth_db OWNER auth_migrator;
CREATE DATABASE todo_db OWNER todo_migrator;

GRANT CONNECT ON DATABASE auth_db TO auth_app;
GRANT CONNECT ON DATABASE todo_db TO todo_app;

\connect auth_db
GRANT USAGE ON SCHEMA public TO auth_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO auth_app;
ALTER DEFAULT PRIVILEGES FOR ROLE auth_migrator IN SCHEMA public
    GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO auth_app;

\connect todo_db
GRANT USAGE ON SCHEMA public TO todo_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO todo_app;
ALTER DEFAULT PRIVILEGES FOR ROLE todo_migrator IN SCHEMA public
    GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO todo_app;
