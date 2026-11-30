"""Read-only full source/vector checks of a separately restored database."""
import argparse
import json
from pg_db import connect
from migrate_postgres import verify


def check(database):
    if not database.startswith('bene_fit_restorecheck_'):
        raise ValueError('Use a dedicated bene_fit_restorecheck_ database')
    with connect() as live:
        if database==live.info.dbname:raise ValueError('The restore check must use a separate database')
        with connect(database=database) as restored:
            restored.execute('SET default_transaction_read_only=on')
            live.execute('SET default_transaction_read_only=on')
            report=verify(restored)
            query='''SELECT input_hash,emb_model_id,md5(vec_val::text),gen_dttm
                FROM bene_fit.emb_vector ORDER BY input_hash,emb_model_id'''
            originals=live.execute(query).fetchall()
            if restored.execute(query).fetchall()!=originals:
                raise ValueError('Restored vectors or generation times differ from live data')
            return {'database':database,'source_verification':report['status'],
                    'identical_vectors':len(originals),
                    'restored_facts':restored.execute('SELECT count(*) FROM bene_fit.fact_def').fetchone()[0],
                    'live_facts':live.execute('SELECT count(*) FROM bene_fit.fact_def').fetchone()[0]}


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--database',required=True)
    args=parser.parse_args()
    print(json.dumps(check(args.database)))
