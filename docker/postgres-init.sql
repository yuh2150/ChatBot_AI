-- PostgreSQL initialization script
-- This runs when the container starts for the first time

-- Create the extensions that are needed for the application
CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS btree_gin;
CREATE EXTENSION IF NOT EXISTS ltree;

-- Grant necessary permissions (if needed)
-- Note: These extensions are typically installed in the public schema by default
