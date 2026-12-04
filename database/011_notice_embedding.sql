-- Embedding inputs of notice records that have no program documents (Youth Center policies).
-- Program text pieces point at emb_input through doc_chunk; this does the same for a notice record's fields.
-- Vectors stay in emb_vector (shared, keyed by input hash). Repeatable; changes no existing rows.
-- notice_emb is derived: a changed notice points its field at a new input; nothing is deleted physically.
CREATE TABLE IF NOT EXISTS bene_fit.notice_emb (
    src_record_id uuid NOT NULL,
    fld_nm text NOT NULL,
    emb_input_hash text NOT NULL,
    rgst_id bigint,
    rgst_dttm timestamptz NOT NULL DEFAULT date_trunc('second',CURRENT_TIMESTAMP),
    upt_id bigint,
    upt_dttm timestamptz NOT NULL DEFAULT date_trunc('second',CURRENT_TIMESTAMP),
    del_yn boolean NOT NULL DEFAULT false,
    del_dttm timestamptz,
    del_id bigint,
    CONSTRAINT pk_notice_emb PRIMARY KEY (src_record_id, fld_nm),
    CONSTRAINT fk_notice_emb_record FOREIGN KEY (src_record_id) REFERENCES bene_fit.src_record(id),
    CONSTRAINT fk_notice_emb_input FOREIGN KEY (emb_input_hash) REFERENCES bene_fit.emb_input(input_hash)
);
CREATE INDEX IF NOT EXISTS ix_notice_emb_input ON bene_fit.notice_emb(emb_input_hash);
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_trigger WHERE tgname='trg_audit' AND tgrelid='bene_fit.notice_emb'::regclass) THEN
        CREATE TRIGGER trg_audit BEFORE INSERT OR UPDATE ON bene_fit.notice_emb
            FOR EACH ROW EXECUTE FUNCTION bene_fit.maintain_audit();
        CREATE TRIGGER trg_no_delete BEFORE DELETE ON bene_fit.notice_emb
            FOR EACH ROW EXECUTE FUNCTION bene_fit.reject_physical_delete();
    END IF;
END $$;
