-- Member sign-in and sessions. Personal data lives in its own schema and is physically deleted on
-- logout or withdrawal, so the soft-delete triggers of business tables are deliberately not attached.
-- One DO block: atomic, repeatable, and safe inside an outer transaction. No existing rows change.
DO $$
DECLARE g record; item text; grp bigint; seq integer; t text;
BEGIN
    SET LOCAL search_path = bene_fit_member, bene_fit, public;
    CREATE SCHEMA IF NOT EXISTS bene_fit_member;

    CREATE TABLE IF NOT EXISTS bene_fit_member.member (
        -- Numeric like the audit columns (rgst_id, upt_id, del_id) that will name members.
        id bigint GENERATED ALWAYS AS IDENTITY CONSTRAINT pk_member PRIMARY KEY,
        stat_cd varchar(20) NOT NULL DEFAULT 'pending',
        rgst_id bigint, rgst_dttm timestamptz NOT NULL DEFAULT date_trunc('second',CURRENT_TIMESTAMP),
        upt_id bigint, upt_dttm timestamptz NOT NULL DEFAULT date_trunc('second',CURRENT_TIMESTAMP),
        del_yn boolean NOT NULL DEFAULT false, del_dttm timestamptz, del_id bigint
    );
    CREATE TABLE IF NOT EXISTS bene_fit_member.member_credential (
        id bigint GENERATED ALWAYS AS IDENTITY CONSTRAINT pk_member_credential PRIMARY KEY,
        member_id bigint NOT NULL CONSTRAINT fk_member_credential_member_id REFERENCES bene_fit_member.member(id),
        provider_cd varchar(20) NOT NULL,
        -- Keyed hash of the provider's user number. The number itself is never stored.
        subj_hash text NOT NULL CONSTRAINT ck_member_credential_subj_hash CHECK (subj_hash ~ '^[0-9a-f]{64}$'),
        rgst_id bigint, rgst_dttm timestamptz NOT NULL DEFAULT date_trunc('second',CURRENT_TIMESTAMP),
        upt_id bigint, upt_dttm timestamptz NOT NULL DEFAULT date_trunc('second',CURRENT_TIMESTAMP),
        del_yn boolean NOT NULL DEFAULT false, del_dttm timestamptz, del_id bigint,
        CONSTRAINT uq_member_credential_provider_subj UNIQUE (provider_cd,subj_hash),
        CONSTRAINT uq_member_credential_member_provider UNIQUE (member_id,provider_cd)
    );
    CREATE TABLE IF NOT EXISTS bene_fit_member.member_session (
        id bigint GENERATED ALWAYS AS IDENTITY CONSTRAINT pk_member_session PRIMARY KEY,
        member_id bigint NOT NULL CONSTRAINT fk_member_session_member_id REFERENCES bene_fit_member.member(id),
        token_hash text NOT NULL CONSTRAINT uq_member_session_token_hash UNIQUE
            CONSTRAINT ck_member_session_token_hash CHECK (token_hash ~ '^[0-9a-f]{64}$'),
        expire_dttm timestamptz NOT NULL,
        last_seen_dttm timestamptz NOT NULL DEFAULT date_trunc('second',CURRENT_TIMESTAMP),
        rgst_id bigint, rgst_dttm timestamptz NOT NULL DEFAULT date_trunc('second',CURRENT_TIMESTAMP),
        upt_id bigint, upt_dttm timestamptz NOT NULL DEFAULT date_trunc('second',CURRENT_TIMESTAMP),
        del_yn boolean NOT NULL DEFAULT false, del_dttm timestamptz, del_id bigint
    );
    CREATE INDEX IF NOT EXISTS idx_member_session_member_id ON bene_fit_member.member_session(member_id);

    FOR g IN SELECT * FROM (VALUES ('MEMBER_STAT',ARRAY['pending','active','blocked']),
                                   ('AUTH_PROVIDER',ARRAY['kakao'])) AS v(cd,items)
    LOOP
        INSERT INTO bene_fit.cmmn_cd(cd,cd_nm,node_type_cd,sys_yn) VALUES (g.cd,g.cd,'GROUP',true)
            ON CONFLICT (prnt_cd_id,cd) DO NOTHING;
        SELECT id INTO STRICT grp FROM bene_fit.cmmn_cd WHERE prnt_cd_id IS NULL AND cd=g.cd;
        seq := 0;
        FOREACH item IN ARRAY g.items LOOP
            INSERT INTO bene_fit.cmmn_cd(prnt_cd_id,cd,cd_nm,node_type_cd,sort_seq,sys_yn)
                VALUES (grp,item,item,'ITEM',seq,true) ON CONFLICT (prnt_cd_id,cd) DO NOTHING;
            seq := seq+1;
        END LOOP;
    END LOOP;

    FOREACH t IN ARRAY ARRAY['member','member_credential','member_session'] LOOP
        EXECUTE format('DROP TRIGGER IF EXISTS trg_audit ON bene_fit_member.%I',t);
        EXECUTE format('CREATE TRIGGER trg_audit BEFORE INSERT OR UPDATE ON bene_fit_member.%I FOR EACH ROW EXECUTE FUNCTION bene_fit.maintain_audit()',t);
    END LOOP;
    DROP TRIGGER IF EXISTS trg_codes ON bene_fit_member.member;
    CREATE TRIGGER trg_codes BEFORE INSERT OR UPDATE ON bene_fit_member.member
        FOR EACH ROW EXECUTE FUNCTION bene_fit.validate_cmmn_codes('MEMBER_STAT','stat_cd');
    DROP TRIGGER IF EXISTS trg_codes ON bene_fit_member.member_credential;
    CREATE TRIGGER trg_codes BEFORE INSERT OR UPDATE ON bene_fit_member.member_credential
        FOR EACH ROW EXECUTE FUNCTION bene_fit.validate_cmmn_codes('AUTH_PROVIDER','provider_cd');
END $$;
