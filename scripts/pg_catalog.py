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


def missing_ids(db):
    """Programs the latest applied refresh no longer found in their source list. They stay visible."""
    return {x[0] for x in db.execute("""SELECT old_rec_id FROM bene_fit.src_record
        WHERE type_cd='program' AND presence_stat_cd='missing'""")}


GONE_AFTER_DAYS = 14


def gone_ids(db, days=GONE_AFTER_DAYS):
    """Missing programs not seen for this many days. Search moves them to the hidden list; they come back if seen again."""
    return {x[0] for x in db.execute("""SELECT old_rec_id FROM bene_fit.src_record
        WHERE type_cd='program' AND presence_stat_cd='missing' AND last_seen_dttm < now() - make_interval(days => %s)""", (days,))}


GOVERNMENT_TYPES = ('시군구','광역시도')
# Bodies run by a local government. They share its organisation code in the source.
AFFILIATED_TYPES = ('지방출자_출연기관','지방공기업')


def org_regions(rows, regions):
    """Province of local bodies whose names do not start with one.

    rows: (record_id, agency, agency_type, organisation code). Anything that cannot be
    resolved to exactly one province is left out.
    """
    rows = list(rows)
    owners = {}
    for _, agency, kind, code in rows:
        words = str(agency or '').split()
        if kind in GOVERNMENT_TYPES and code and words and words[0] in regions:
            owners.setdefault(code, set()).add((words[0], words[1] if len(words) > 1 else None))
    result = {}
    for rid, agency, kind, code in rows:
        name = str(agency or '').strip()
        named = next((region for region in regions if name.startswith(region)), None)
        places = []
        if kind in AFFILIATED_TYPES:
            found = {region for region, _ in owners.get(code, ())}
            if len(found) != 1 or (named and named not in found):
                continue
            region = found.pop()
            places = sorted({district for _, district in owners[code] if district})
        elif kind == '교육청' and named:
            region = named
        else:
            continue
        result[rid] = {'org_type': kind, 'org_region': region, 'org_places': places}
    return result


def org_rows(db):
    return db.execute("""SELECT v.meta_json->>'id', v.fld_json->>'agency', v.fld_json->>'agency_type',
            s.raw_json#>>'{original_records,gov24-list,소관기관코드}'
        FROM bene_fit.current_benefit_ver v
        JOIN bene_fit.benefit_ver_src l ON l.benefit_ver_id=v.id
        JOIN bene_fit.src_snapshot s ON s.id=l.src_snapshot_id
        WHERE v.meta_json->>'source'='gov24'""")


def coverage():
    from pg_embeddings import status
    return status()
