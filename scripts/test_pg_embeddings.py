"""Native vector schema checks in a rolled-back transaction; no model is loaded."""
import hashlib
from psycopg import Error
from pg_db import connect
from pg_embeddings import register, vector_text, activate, status


def rejects(db, statement, params):
    try:
        with db.transaction():
            db.execute(statement,params)
    except Error:
        return
    raise AssertionError('Invalid vector/schema mutation was accepted')


def main():
    with connect() as db, db.transaction(force_rollback=True):
        model_id = register(db)
        text = 'Synthetic vector constraint fixture; rollback only'
        hashed = hashlib.sha256(text.encode()).hexdigest()
        db.execute('INSERT INTO bene_fit.emb_input(input_hash,input_cont) VALUES (%s,%s)',(hashed,text))
        vector = vector_text([1.]+[0.]*1023)
        insert = 'INSERT INTO bene_fit.emb_vector(emb_model_id,input_hash,dim_cnt,vec_val) VALUES (%s,%s,%s,%s::vector)'
        rejects(db,insert,(model_id,hashed,1024,'[1,0]'))
        rejects(db,insert,(model_id,hashed,1024,vector_text([0.]*1024)))
        db.execute(insert,(model_id,hashed,1024,vector))
        assert db.execute('SELECT vec_val <=> %s::vector FROM bene_fit.emb_vector WHERE emb_model_id=%s AND input_hash=%s',
                          (vector,model_id,hashed)).fetchone()[0]==0
        rejects(db,'UPDATE bene_fit.emb_vector SET vec_val=%s::vector WHERE emb_model_id=%s AND input_hash=%s',
                (vector_text([0.,1.]+[0.]*1022),model_id,hashed))
        rejects(db,'UPDATE bene_fit.emb_input SET input_cont=%s WHERE input_hash=%s',('changed',hashed))
        db.execute('UPDATE bene_fit.emb_vector SET del_yn=true WHERE emb_model_id=%s AND input_hash=%s',(model_id,hashed))
        assert db.execute('SELECT del_yn,del_dttm IS NOT NULL FROM bene_fit.emb_vector WHERE emb_model_id=%s AND input_hash=%s',
                          (model_id,hashed)).fetchone()==(True,True)
        assert db.execute('SELECT pg_try_advisory_lock(661127,1)').fetchone()[0]
        with connect() as second:
            assert not second.execute('SELECT pg_try_advisory_lock(661127,1)').fetchone()[0]
        db.execute('SELECT pg_advisory_unlock(661127,1)')
    with connect() as db:
        assert not db.execute('SELECT 1 FROM bene_fit.emb_input WHERE input_hash=%s',(hashed,)).fetchone()
    if not status()['complete']:
        try:
            activate()
        except RuntimeError:
            pass
        else:
            raise AssertionError('Incomplete model activated')
    print('Native pgvector dimensions, nonzero, immutability, soft deletion, writer lock, rollback and activation guard: PASS')


if __name__=='__main__':
    main()
