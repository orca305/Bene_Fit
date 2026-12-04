"""Collect catalog pages with resumable checkpoints; compare source coverage."""
import collections
import contextlib
import datetime as dt
import hashlib
import io
import json
import re
import sys
import time
from pathlib import Path
from check_apis import ROOT, settings, request, redact

OUT = ROOT / "data" / "collection"
CONFIG = settings()
BUDGET = 850
calls = 0


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    temp.write_text(redact(json.dumps(value, ensure_ascii=False, indent=2), CONFIG), encoding="utf-8")
    temp.replace(path)


def fetch(source, token, endpoint, params, key, key_param="serviceKey"):
    global calls
    path = OUT / source / f"{token}.json"
    if path.exists():
        cached = json.loads(path.read_text(encoding="utf-8"))
        if cached["params"] != params:
            raise RuntimeError(f"{source}: cached parameters changed; use a new collection folder")
        if cached["result"]["status"] in ("OK", "EMPTY") and not (source.endswith("-detail") and source.startswith("welfare-") and "_raw_xml" not in cached["result"].get("response", {})):
            return cached
    if calls >= BUDGET:
        raise RuntimeError("Run request budget reached; rerun to resume")
    results = []
    for attempt in range(2):
        if calls >= BUDGET:
            raise RuntimeError("Run request budget reached")
        calls += 1
        results = []
        with contextlib.redirect_stdout(io.StringIO()):
            rows = request(source, endpoint, params, key, CONFIG, results, key_param)
        if results[0]["status"] != "NETWORK_ERROR":
            break
        if attempt == 0:
            time.sleep(1)
    item = {"params": params, "result": results[0], "records": rows}
    save(path, item)
    time.sleep(0.12)
    if results[0]["status"] not in ("OK", "EMPTY"):
        raise RuntimeError(f"{source}: {results[0]['status']}")
    return item


def total_count(value):
    if isinstance(value, dict):
        # odcloud answers a filtered request with matchCount (rows that match) beside totalCount (all rows).
        for key in ("matchCount", "totalCount", "ALL_CNT", "totCount"):
            if str(value.get(key, "")).isdigit():
                return int(value[key])
        for child in value.values():
            found = total_count(child)
            if found is not None:
                return found
    if isinstance(value, list):
        for child in value:
            found = total_count(child)
            if found is not None:
                return found
    return None


def collect(source, endpoint, params, key, page_key, size_key, key_param="serviceKey"):
    rows, signatures, declared = [], set(), None
    for page in range(1, 1001):
        item = fetch(source, f"page-{page:04}", endpoint,
                     {**params, page_key:page, size_key:PAGE_SIZE.get(source, 100)}, key, key_param)
        batch = item["records"]
        count = total_count(item["result"].get("response"))
        if declared is None:
            declared = count
        signature = hashlib.sha256(json.dumps(batch, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
        if batch and signature in signatures:
            raise RuntimeError(f"{source}: repeated page; pagination not advancing")
        signatures.add(signature)
        rows.extend(batch)
        if declared is not None and len(rows) >= declared:
            if len(rows) != declared:
                raise RuntimeError(f"{source}: count exceeds advertised total")
            break
        if not batch:
            if declared is not None and len(rows) != declared:
                raise RuntimeError(f"{source}: early empty page {len(rows)}/{declared}")
            break
        if page % 10 == 0:
            print(f"{source}: {len(rows)} rows", flush=True)
    else:
        raise RuntimeError(f"{source}: page safety limit")
    save(OUT / source / "catalog.json", rows)
    return rows, {"rows":len(rows), "advertised_total":declared,
                  "pages":page, "status":"COMPLETE",
                  "completion_basis":"advertised total" if declared is not None else "empty page"}


def normalized(name):
    return re.sub(r"[^가-힣a-z0-9]", "", str(name).lower())


def compare(catalogs):
    groups = collections.defaultdict(list)
    for source, rows in catalogs.items():
        if source not in ("gov24-list", "welfare-central", "welfare-local"):
            continue
        for row in rows:
            name = row.get("서비스명") or row.get("servNm") or ""
            if normalized(name):
                groups[normalized(name)].append({
                    "source":source, "id":row.get("서비스ID") or row.get("servId"), "name":name,
                    "agency":row.get("소관기관명") or row.get("jurMnofNm") or row.get("bizChrDeptNm"),
                    "region":row.get("ctpvNm"), "district":row.get("sggNm")})
    matches = [v for v in groups.values() if len({x["source"] for x in v}) > 1]
    welfare_only = [x for v in groups.values() if not any(x["source"] == "gov24-list" for x in v)
                    for x in v if x["source"].startswith("welfare-")]
    return {"method":"Exact normalized title candidates only; not verified duplicates or confirmed omissions.",
            "cross_source_title_groups":len(matches), "candidates":matches,
            "welfare_titles_not_matched_to_gov24":len(welfare_only),
            "unmatched_welfare_candidates":welfare_only}


def program_specs():
    """Benefit program lists: source, endpoint, parameters, key name and paging names."""
    specs = [("gov24-"+name,"https://api.odcloud.kr/api/gov24/v3/"+operation,
              {"returnType":"JSON"},"GOV24_SERVICE_KEY","page","perPage","serviceKey")
             for operation, name in (("serviceList","list"),("serviceDetail","detail"),("supportConditions","conditions"))]
    return specs + [
        ("welfare-central","B554287/NationalWelfareInformationsV001/NationalWelfarelistV001",
         {"callTp":"L","srchKeyCode":"001"},"WELFARE_CENTRAL_SERVICE_KEY","pageNo","numOfRows","serviceKey"),
        ("welfare-local","B554287/LocalGovernmentWelfareInformations/LcgvWelfarelist",
         {},"WELFARE_LOCAL_SERVICE_KEY","pageNo","numOfRows","serviceKey")]


# LH notice kinds besides rentals (06): sale (05), housing welfare (13), newlywed-hope town (39).
# Each is collected in its own folder (the page cache is keyed by parameters) and merged into lh-notice.
LH_EXTRA_KINDS = ("05", "13", "39")
LH_EXTRA_PREFIX = "lh-notice-"
# Applyhome (Korea Real Estate Board) sale notices: one call per kind, merged into the applyhome list.
APPLYHOME_BASE = "https://api.odcloud.kr/api/ApplyhomeInfoDetailSvc/v1/"
APPLYHOME_OPERATIONS = {"apt":"getAPTLttotPblancDetail", "urbty":"getUrbtyOfctlLttotPblancDetail",
                        "remndr":"getRemndrLttotPblancDetail"}
APPLYHOME_PREFIX = "applyhome-"
INCHEON_URL = "https://apis.data.go.kr/B552831/ih_v1/slls-posts_v1"
BIZINFO_URL = "https://apis.data.go.kr/1421000/bizinfo/pblancBsnsService"
# Rows per page; Incheon refuses more than 30.
PAGE_SIZE = {"incheon-ih":30, "youth-center":500, "lh-complex":1000}
# LH rental complexes (one row per complex and unit size), 6,768 rows.
LH_COMPLEX_URL = "https://apis.data.go.kr/B552555/lhLeaseInfo1/lhLeaseInfo1"
# Youth Center (온통청년) youth policies: key in the apiKeyNm parameter, pages of up to 500.
YOUTH_URL = "https://www.youthcenter.go.kr/go/ythip/getPlcy"
# Public-rental waiting lists (MyHome) and construction-rental cut-off scores (LH): one call per province, merged later.
WAIT_URL = "https://apis.data.go.kr/1613000/HWSPR03/moveWaitStsList"
CUTLINE_URL = "https://apis.data.go.kr/B552555/lhCsrLsPwiPneScrInfo/getCsrLsPwiPneScrInfo"
WAIT_PREFIX = "myhome-wait-"
CUTLINE_PREFIX = "lh-cutline-"
WAIT_PROVINCES = ("11", "26", "27", "28", "29", "30", "31", "36", "41", "42", "43", "44", "45", "46", "47", "48", "50", "51", "52")
CUTLINE_PROVINCES = ("서울특별시", "부산광역시", "대구광역시", "인천광역시", "광주광역시", "대전광역시", "울산광역시",
                     "세종특별자치시", "경기도", "강원특별자치도", "충청북도", "충청남도", "전북특별자치도",
                     "전라남도", "경상북도", "경상남도", "제주특별자치도")
PAGE_SIZE.update({WAIT_PREFIX+code:1000 for code in WAIT_PROVINCES})


def notice_specs(scope):
    """Housing notice lists; LH takes a posting date range, kept in the scope so a run can resume."""
    def lh(source, kind):
        return (source,"B552555/lhLeaseNoticeInfo1/lhLeaseNoticeInfo1",
                {"UPP_AIS_TP_CD":kind,"PAN_NT_ST_DT":scope["start"],"CLSG_DT":scope["end"]},
                "LH_NOTICE_SERVICE_KEY","PAGE","PG_SZ","ServiceKey")
    return [("myhome","1613000/HWSPR02/rsdtRcritNtcList",
             {},"MYHOME_SERVICE_KEY","pageNo","numOfRows","serviceKey"),
            lh("lh-notice","06")] + [lh(LH_EXTRA_PREFIX+kind, kind) for kind in LH_EXTRA_KINDS] + [
            (APPLYHOME_PREFIX+name, APPLYHOME_BASE+operation,
             {"returnType":"JSON", "cond[RCRIT_PBLANC_DE::GTE]":scope["start"].replace(".", "-")},
             "APPLYHOME_SERVICE_KEY", "page", "perPage", "serviceKey")
            for name, operation in APPLYHOME_OPERATIONS.items()] + [
            ("incheon-ih", INCHEON_URL, {"startCrtrYmd":scope["start"].replace(".", "-"), "endCrtrYmd":scope["end"].replace(".", "-")},
             "INCHEON_IH_SERVICE_KEY", "pageNo", "numOfRows", "serviceKey"),
            # Business support notices: stored for later; not shown to people looking for personal benefits.
            ("bizinfo", BIZINFO_URL, {"dataType":"json"}, "BIZINFO_SERVICE_KEY", "pageNo", "numOfRows", "serviceKey"),
            ("youth-center", YOUTH_URL, {"rtnType":"json"}, "YOUTH_CENTER_API_KEY", "pageNum", "pageSize", "apiKeyNm"),
            ("lh-complex", LH_COMPLEX_URL, {}, "LH_NOTICE_SERVICE_KEY", "PAGE", "PG_SZ", "serviceKey")] + [
            (WAIT_PREFIX+code, WAIT_URL, {"brtcCode":code}, "MYHOME_SERVICE_KEY", "pageNo", "numOfRows", "serviceKey")
            for code in WAIT_PROVINCES] + [
            (CUTLINE_PREFIX+str(i), CUTLINE_URL, {"CNP_NM":name}, "LH_NOTICE_SERVICE_KEY", "pageNo", "numOfRows", "serviceKey")
            for i, name in enumerate(CUTLINE_PROVINCES)]


def year_scope(today):
    return {"start":(today-dt.timedelta(days=365)).strftime("%Y.%m.%d"), "end":today.strftime("%Y.%m.%d")}


def details(catalogs):
    output = {}
    for source, base, operation, key, fields in (
        ("welfare-central","NationalWelfareInformationsV001","NationalWelfaredetailedV001",
         "WELFARE_CENTRAL_SERVICE_KEY", ("tgtrDtlCn", "slctCritCn", "alwServCn", "wlfareInfoOutlCn")),
        ("welfare-local","LocalGovernmentWelfareInformations","LcgvWelfaredetailed",
         "WELFARE_LOCAL_SERVICE_KEY", ("sprtTrgtCn", "slctCritCn", "alwServCn", "aplyMtdCn"))):
        samples = catalogs.get(source, [])[:10]
        values = []
        for row in samples:
            service_id = row["servId"]
            params = {"servId":service_id}
            if source == "welfare-central":
                params["callTp"] = "D"
            item = fetch(source+"-detail", service_id, f"B554287/{base}/{operation}", params, key)
            values.append(item)
        output[source] = {"sample_count":len(values), "fields_present":{
            field:sum(bool(x["result"].get("response", {}).get(field)) for x in values) for field in fields},
            "note":"First 10 catalog services; not a representative accuracy evaluation. wlfareInfoOutlCn is an outline, not necessarily application instructions."}
    return output



def quality(catalogs):
    fields = {
        "gov24-list": ("서비스ID", "서비스명", "지원대상", "선정기준", "지원내용", "신청방법", "신청기한", "상세조회URL"),
        "gov24-detail": ("서비스ID", "지원대상", "선정기준", "지원내용", "신청방법", "구비서류", "법령"),
        "welfare-central": ("servId", "servNm", "servDgst", "servDtlLink"),
        "welfare-local": ("servId", "servNm", "servDgst", "servDtlLink", "ctpvNm", "sggNm"),
        "myhome": ("pblancId", "houseSn", "pblancNm", "beginDe", "endDe", "url"),
        "lh-notice": ("PAN_ID", "PAN_NM", "DTL_URL", "PAN_SS"),
    }
    report = {}
    for source, names in fields.items():
        if source not in catalogs:
            continue
        rows = catalogs[source]
        report[source] = {"rows": len(rows), "nonempty_fields":{
            field: sum(bool(str(row.get(field) or "").strip()) for row in rows) for field in names}}
    gov_sets = {source:{row.get("서비스ID") for row in catalogs[source] if row.get("서비스ID")}
                for source in ("gov24-list", "gov24-detail", "gov24-conditions") if source in catalogs}
    if "gov24-list" in gov_sets:
        report["gov24_id_links"] = {
            source: {"unique_ids":len(ids),
                     "missing_from_list":len(ids - gov_sets["gov24-list"]),
                     "list_ids_not_in_source":len(gov_sets["gov24-list"] - ids)}
            for source, ids in gov_sets.items()}
    report["note"] = "Nonempty field counts measure presence, not correctness. Same names are only duplicate candidates."
    return report


def main():
    today = dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).date()
    # Freeze date range for safe resume, rather than silently changing existing pages.
    scope_path = OUT / "scope.json"
    if scope_path.exists():
        scope = json.loads(scope_path.read_text(encoding="utf-8"))
    else:
        scope = year_scope(today) | {"created_at":dt.datetime.now(dt.timezone.utc).isoformat()}
        save(scope_path, scope)
    specs = program_specs() + notice_specs(scope)
    catalogs, summary = {}, {"scope":scope,"sources":{}}
    for spec in specs:
        source = spec[0]
        try:
            catalogs[source], summary["sources"][source] = collect(*spec)
        except RuntimeError as error:
            summary["sources"][source] = {"status":"INCOMPLETE","reason":str(error)}
        print(source, summary["sources"][source], flush=True)
        save(OUT/"summary.json", summary)
    save(OUT/"quality.json", quality(catalogs))
    comparison = compare(catalogs)
    save(OUT/"comparison.json", comparison)
    summary["comparison"] = {k:v for k,v in comparison.items() if k not in ("candidates","unmatched_welfare_candidates")}
    try:
        summary["welfare_detail_samples"] = details(catalogs)
    except RuntimeError as error:
        summary["detail_error"] = str(error)
    summary["network_requests_this_run"] = calls
    summary["finished_at"] = dt.datetime.now(dt.timezone.utc).isoformat()
    save(OUT/"summary.json", summary)
    print(json.dumps(summary, ensure_ascii=False, indent=2), flush=True)
    return int(any(x["status"] != "COMPLETE" for x in summary["sources"].values()) or "detail_error" in summary)


if __name__ == "__main__":
    sys.exit(main())
