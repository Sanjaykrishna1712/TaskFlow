FROM postgres:18

# The official image runs this initialization script only for a new data directory.
COPY init/01-taskflow-roles-and-databases.sql /docker-entrypoint-initdb.d/01-taskflow-roles-and-databases.sql
