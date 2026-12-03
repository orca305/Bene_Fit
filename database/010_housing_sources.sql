-- Source codes for notices beyond LH and MyHome: applyhome (Korea Real Estate Board), Incheon Urban & Housing
-- Corporation, and Bizinfo business support notices. Repeatable; no business rows change. The incremental
-- notice sync also inserts these rows when missing, so applying this file is optional.
INSERT INTO bene_fit.data_src(cd,nm) VALUES ('applyhome','청약홈 분양 공고'),('incheon-ih','인천도시공사 공고'),
    ('bizinfo','기업마당 지원사업 공고') ON CONFLICT (cd) DO NOTHING;
