"""Read the PostgreSQL public catalog while preserving the existing browser API contract."""
from pg_db import connect


def records(db, identifier=None):
    statement = 'SELECT meta_json,fld_json FROM bene_fit.current_benefit_ver WHERE true'
    args = ()
    if identifier is not None:
        statement += " AND meta_json->>'id'=%s"
        args = (identifier,)
    statement += " ORDER BY meta_json->>'id'"
    for meta, fields in db.execute(statement, args):
        yield {**meta, 'fields':fields}


def coverage():
    from pg_embeddings import status
    return status()
