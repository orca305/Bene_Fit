-- Codes for storing a reviewed notice attachment as its own source and document type.
-- One DO block: atomic, repeatable, and safe inside an outer transaction. No business rows change.
DO $$
DECLARE c record; grp bigint;
BEGIN
    SET LOCAL search_path = bene_fit, public;
    FOR c IN SELECT conname FROM pg_constraint
        WHERE conrelid='bene_fit.src_snapshot'::regclass AND contype='c'
          AND pg_get_constraintdef(oid) LIKE '%extracted_api_records%'
          AND pg_get_constraintdef(oid) LIKE '%= ANY%'
          AND pg_get_constraintdef(oid) NOT LIKE '%extracted_attachment%'
    LOOP
        EXECUTE format('ALTER TABLE bene_fit.src_snapshot DROP CONSTRAINT %I',c.conname);
        ALTER TABLE bene_fit.src_snapshot ADD CONSTRAINT ck_src_snapshot_repr_type_cd_attachment
            CHECK (repr_type_cd IN ('extracted_api_records','raw_response','extracted_attachment'));
    END LOOP;
    SELECT id INTO STRICT grp FROM cmmn_cd WHERE prnt_cd_id IS NULL AND cd='REPR_TYPE';
    INSERT INTO cmmn_cd(prnt_cd_id,cd,cd_nm,node_type_cd,sort_seq,sys_yn)
        VALUES (grp,'extracted_attachment','extracted_attachment','ITEM',2,true) ON CONFLICT (prnt_cd_id,cd) DO NOTHING;
    SELECT id INTO STRICT grp FROM cmmn_cd WHERE prnt_cd_id IS NULL AND cd='DOC_TYPE';
    INSERT INTO cmmn_cd(prnt_cd_id,cd,cd_nm,node_type_cd,sort_seq,sys_yn)
        VALUES (grp,'notice_attachment','notice_attachment','ITEM',1,true) ON CONFLICT (prnt_cd_id,cd) DO NOTHING;
END $$;
