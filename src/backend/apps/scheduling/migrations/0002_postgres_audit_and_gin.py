"""PostgreSQL-specific immutability trigger on AUDIT_LOGS and GIN indexes."""

from django.db import migrations


def apply_postgres_extras(apps: object, schema_editor: object) -> None:
    if schema_editor.connection.vendor != "postgresql":  # type: ignore[attr-defined]
        return
    schema_editor.execute(  # type: ignore[attr-defined]
        """
        CREATE OR REPLACE FUNCTION prevent_audit_log_mutation()
        RETURNS TRIGGER AS $$
        BEGIN
            RAISE EXCEPTION 'AUDIT_LOGS table is append-only; UPDATE and DELETE are forbidden.';
        END;
        $$ LANGUAGE plpgsql;

        DROP TRIGGER IF EXISTS trg_audit_logs_immutable ON audit_logs;
        CREATE TRIGGER trg_audit_logs_immutable
        BEFORE UPDATE OR DELETE ON audit_logs
        FOR EACH ROW EXECUTE FUNCTION prevent_audit_log_mutation();

        CREATE INDEX IF NOT EXISTS idx_audit_logs_details_gin
            ON audit_logs USING GIN (details);

        CREATE INDEX IF NOT EXISTS idx_appointments_notes_gin
            ON appointments USING GIN (to_tsvector('simple', COALESCE(medical_notes, '')));
        """
    )


def revert_postgres_extras(apps: object, schema_editor: object) -> None:
    if schema_editor.connection.vendor != "postgresql":  # type: ignore[attr-defined]
        return
    schema_editor.execute(  # type: ignore[attr-defined]
        """
        DROP TRIGGER IF EXISTS trg_audit_logs_immutable ON audit_logs;
        DROP FUNCTION IF EXISTS prevent_audit_log_mutation();
        DROP INDEX IF EXISTS idx_audit_logs_details_gin;
        DROP INDEX IF EXISTS idx_appointments_notes_gin;
        """
    )


class Migration(migrations.Migration):
    dependencies = [
        ("scheduling", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(apply_postgres_extras, reverse_code=revert_postgres_extras),
    ]
