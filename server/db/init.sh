#!/bin/bash

set -e
set -u

# Create database
create_database() {
	psql -v ON_ERROR_STOP=1 -U "$POSTGRES_MASTER" <<-EOSQL
        CREATE USER $APP_POSTGRES_USER WITH PASSWORD '$APP_POSTGRES_PASSWORD';
        ALTER USER $APP_POSTGRES_USER WITH SUPERUSER;
        CREATE DATABASE $APP_POSTGRES_DB;
        ALTER DATABASE $APP_POSTGRES_DB OWNER TO $APP_POSTGRES_USER;
EOSQL
}

grant_permissions() {
	psql -v ON_ERROR_STOP=1 -U "$POSTGRES_MASTER" <<-EOSQL
        GRANT ALL PRIVILEGES ON DATABASE $APP_POSTGRES_DB TO $APP_POSTGRES_USER;
EOSQL
}

create_tables() {
    psql -v ON_ERROR_STOP=1 -U "$APP_POSTGRES_USER" -d "$APP_POSTGRES_DB" <<-EOSQL

        CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

        CREATE TABLE customers (
            id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
            name VARCHAR(255) NOT NULL,
            address VARCHAR(255) NOT NULL,
            username VARCHAR(255),
            hash TEXT NOT NULL,
            disabled BOOLEAN NOT NULL DEFAULT FALSE
        );
EOSQL
}

populate_customers() {
	psql -v ON_ERROR_STOP=1 -U "$APP_POSTGRES_USER" -d "$APP_POSTGRES_DB" <<-EOSQL
        INSERT INTO customers (name, address, username, hash) VALUES
        ('Alice Johnson', '123 Maple Street', 'alice', '\$2b\$12\$NpQzC.763GZOIte7D0.GCe3wocby3wgIfOMsy/FNUe2flYdbNjEQ2'),
        ('Bob Smith', '456 Oak Avenue', 'bob', '\$2b\$12$/5L.aT4qC5flKDmK6cndsOl0dS98FEW8ptZ0oUKHLVQezstycojhK'),
        ('Carol White', '789 Pine Lane', 'carol', '\$2b\$12\$3ACJZBysi2V1wXrRSe0zHOKe9WhM5dLkppxCz0Jl2aR7e1hTIdBoC'),
        ('David Brown', '101 Cherry Drive', 'david', '\$2b\$12\$Q.4iidCetG04CpvF0xS5zOOFmkAi5wuvOUodtHflpw6N79lgUwBrW'),
        ('John Doe', '123 Fake Street', 'john', '\$2b\$12\$f8X2mV0u91ihs8GcX/R4DOEaJJrtxECQ1GBe4b/b53MLYdiQSE8tu'),
        ('Eve Black', '202 Birch Road', 'eve', '\$2b\$12\$nqErTiDhtbV1WGpPIn19F.Z3Fz43gRSw2zGwojNOXgAbd0l4M33Fe');
EOSQL
}

connect_database() {
	psql -U "$APP_POSTGRES_USER" -d "$APP_POSTGRES_DB"
}

create_database
grant_permissions
create_tables
populate_customers
connect_database
