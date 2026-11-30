-- Optional: install after selecting the desktop vec_val model and pgvector.
-- The core schema does not require this extension or any downloaded model.
BEGIN;
CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS pg_prewarm;
SET LOCAL search_path = bene_fit, public;
CREATE TABLE emb_vector (
    emb_model_id uuid NOT NULL,
    input_hash text NOT NULL,
    dim_cnt integer NOT NULL,
    vec_val vector NOT NULL,
    gen_dttm timestamptz NOT NULL DEFAULT now(),
    rgst_id bigint,
    rgst_dttm timestamptz NOT NULL DEFAULT date_trunc('second',CURRENT_TIMESTAMP),
    upt_id bigint,
    upt_dttm timestamptz NOT NULL DEFAULT date_trunc('second',CURRENT_TIMESTAMP),
    del_yn boolean NOT NULL DEFAULT false,
    del_dttm timestamptz,
    del_id bigint,
    CONSTRAINT pk_emb_vector PRIMARY KEY (emb_model_id, input_hash),
    CONSTRAINT fk_emb_vector_input FOREIGN KEY (input_hash) REFERENCES emb_input(input_hash),
    CONSTRAINT fk_emb_vector_model FOREIGN KEY (emb_model_id, dim_cnt) REFERENCES emb_model(id, dim_cnt),
    CONSTRAINT ck_emb_vector_dimensions CHECK (vector_dims(vec_val) = dim_cnt),
    CONSTRAINT ck_emb_vector_nonzero CHECK (vector_norm(vec_val) > 0)
);
-- Exact scans read vectors inline rather than thousands of separate TOAST fetches.
ALTER TABLE emb_vector ALTER COLUMN vec_val SET STORAGE PLAIN;
CREATE INDEX ix_emb_vector_active ON emb_vector(emb_model_id,input_hash) WHERE NOT del_yn;
CREATE TRIGGER trg_audit BEFORE INSERT OR UPDATE ON emb_vector FOR EACH ROW EXECUTE FUNCTION maintain_audit();
CREATE TRIGGER trg_no_delete BEFORE DELETE ON emb_vector FOR EACH ROW EXECUTE FUNCTION reject_physical_delete();
CREATE TRIGGER immutable_vectors BEFORE UPDATE OR DELETE ON emb_vector FOR EACH ROW EXECUTE FUNCTION protect_versioned_content();
-- Always filter by emb_model_id and current_doc_chunk before comparing vectors.
-- Add a model-specific ANN index only after dimension and precision are selected.
COMMIT;
