#!/bin/bash
# create_pg_databases.sh
# Auto-create PostgreSQL databases on initial container launch.

set -e

DATABASES="bookstore_cart bookstore_order bookstore_pay bookstore_ship bookstore_comment_rate healthcare_patient healthcare_doctor healthcare_appointment"

for DB in $DATABASES; do
    echo "Creating PostgreSQL database: $DB"
    psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" <<-EOSQL
        SELECT 'CREATE DATABASE $DB' WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = '$DB')\gexec
        GRANT ALL PRIVILEGES ON DATABASE $DB TO $POSTGRES_USER;
EOSQL
done

echo "All PostgreSQL databases created successfully."
