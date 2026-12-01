"""Incremental plan/history/source guards without changing PostgreSQL."""
import sqlite3
import json
import sys
from unittest.mock import patch
import sync_postgres as sync


class Result:
    def __init__(self,rows):self.rows=rows
    def __iter__(self):return iter(self.rows)
    def fetchone(self):return self.rows[0]


class Database:
    def __init__(self):self.statements=[]
    def execute(self,statement,*args):
        self.statements.append(statement)
        if 'pg_try_advisory_lock' in statement:return Result([(True,)])
        if 'SELECT old_rec_id' in statement:return Result([('known-record',)])
        return Result([('known-doc',)])


def main():
    with sqlite3.connect(':memory:') as kb:
        kb.execute('CREATE TABLE documents(id,record_id,version_hash,current,metadata,fields,snapshot)')
        kb.execute("INSERT INTO documents VALUES('known-doc','known-record','hash',0,'{}','{}','{}')")
        assert sync.pending(Database(),kb)==[]
        kb.execute("INSERT INTO documents VALUES('new-doc','known-record','hash',0,'{}','{}','{}')")
        try:sync.pending(Database(),kb)
        except ValueError:pass
        else:raise AssertionError('Unknown historical version accepted')
        kb.execute("UPDATE documents SET current=1 WHERE id='new-doc'")
        assert len(sync.pending(Database(),kb))==1
    db=Database()
    with patch.object(sync,'settings',return_value={}):
        try:sync.apply(db,None,None,[('new-doc','unknown-record',None,None,None,None,None)])
        except ValueError:pass
        else:raise AssertionError('Unknown source record accepted')
    assert not any('INSERT' in x for x in db.statements)
    print('Incremental pending/history guards and unknown-source rejection before inserts: PASS')


def native():
    from pg_db import connect
    from contextlib import closing
    record_id='gov24:999000000026'
    with closing(sync.source_db(sync.CATALOG)) as cat,sqlite3.connect(':memory:') as kb,connect() as db:
        record=json.loads(cat.execute('SELECT record FROM benefits WHERE id=?',(record_id,)).fetchone()[0])
        snapshot={'fixture':'synthetic rollback-only incremental transaction'}
        hashed=sync.digest(sync.packed(snapshot));doc='synthetic-rollback@'+hashed
        fields=sync.chunks_for(record,doc)[0]
        kb.execute('CREATE TABLE chunks(id,document_id,field,start,end,text,retrieval_text,locator)')
        kb.execute('CREATE TABLE condition_groups(id,document_id,relation_evidence)')
        kb.execute('CREATE TABLE documents(id,record_id,current)')
        before=db.execute("SELECT id FROM bene_fit.current_benefit_ver WHERE meta_json->>'id'=%s",(record_id,)).fetchone()[0]
        try:
            with db.transaction():
                with patch.object(sync,'verify',side_effect=RuntimeError('synthetic verification failure')):
                    sync.apply(db,kb,cat,[(doc,record_id,hashed,1,sync.packed({}),sync.packed(fields),sync.packed(snapshot))])
        except RuntimeError as error:
            assert str(error)=='synthetic verification failure'
        else:raise AssertionError('Expected verification failure')
        assert db.execute("SELECT id FROM bene_fit.current_benefit_ver WHERE meta_json->>'id'=%s",(record_id,)).fetchone()[0]==before
        assert not db.execute('SELECT 1 FROM bene_fit.doc WHERE old_doc_id=%s',(doc,)).fetchone()
        assert not db.execute('SELECT 1 FROM bene_fit.src_snapshot WHERE cont_hash=%s',(hashed,)).fetchone()
        with db.transaction(force_rollback=True):
            db.execute('UPDATE bene_fit.benefit_ver SET current_yn=false WHERE id=%s',(before,))
            try:sync.verify(db)
            except ValueError as error:assert str(error)=='Current normalized ID set changed'
            else:raise AssertionError('A missing current version was not detected')
        assert db.execute('SELECT current_yn FROM bene_fit.benefit_ver WHERE id=%s',(before,)).fetchone()[0]
    print('Native incremental verification failure rolled back versions, snapshots and current flags: PASS')


if __name__=='__main__':
    main()
    if '--native' in sys.argv:native()
