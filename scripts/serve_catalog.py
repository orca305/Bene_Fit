"""Local read-only benefits browser. Run: python scripts/serve_catalog.py"""
import argparse
import gzip
import hashlib
from contextlib import closing
import datetime as dt
import html
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import sqlite3
import psycopg
import sys
import threading
import time
from urllib.parse import parse_qs, urlencode, urlsplit

import auth_web
from catalog import OUTPUT, norm
from guided_ui import guided_body, family_body
from pg_db import connect as pg_connect, wait_for_database
from pg_catalog import records as pg_records, coverage as pg_coverage
from deadlines import catalog_fields
from categories import audience, classify
WEB = Path(__file__).resolve().parents[1] / 'web'
REFRESH_STATUS = Path(__file__).resolve().parents[1] / 'data/refresh/last-run.json'
# The daily run can start late, so only two missed days count as stale.
STALE_AFTER = dt.timedelta(hours=48)
SEMANTIC_PURPOSES = {'birth':'출산 육아 양육 지원', 'elder':'생활 돌봄 요양 지원',
    'housing':'주거 임대 보증금 지원', 'living':'생활비 생계 지원', 'work':'취업 창업 지원',
    'medical':'건강 의료비 지원', 'education':'교육 장학금 지원',
    'finance':'대출 융자 이자 지원 서민금융', 'youth':'청년 지원 청년정책', 'other':'기타 지원'}
SEMANTIC_INTENTS = {
    'housing': {'rent':'월세 주거비 주거급여 지원', 'deposit':'임대보증금 전세자금 지원',
                'public':'공공임대 국민임대 행복주택 공급', 'repair':'집수리 주택개량 주거환경 개선 지원'},
    'living': {'daily':'생활비 생계 지원', 'energy':'전기 가스 난방 에너지 비용 지원',
               'emergency':'긴급복지 위기 생계 지원', 'reduction':'공공요금 감면 지원'}}


def refresh_status(path=None, now=None):
    """The last data refresh, without error texts or file paths."""
    try:
        value = json.loads((path or REFRESH_STATUS).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {'known':False}
    success = value.get('last_success_at')
    if not success and value.get('status') == 'success' and not value.get('plan_only'):
        success = value.get('finished_at')
    try:
        stale = not success or (now or dt.datetime.now().astimezone())-dt.datetime.fromisoformat(success) > STALE_AFTER
    except (TypeError, ValueError):
        success, stale = None, True
    records = value.get('records') or {}
    return {'known':True, **{key:value.get(key) for key in ('status', 'outcome', 'step', 'finished_at')},
            'last_success_at':success, 'stale':stale, 'added':records.get('added'), 'changed':records.get('changed'),
            'missing':(value.get('plan') or {}).get('missing_programs')}


def semantic_query(params):
    if set(params)-{'purpose','q','intent'} or any(len(v)!=1 for v in params.values()):
        raise ValueError('검색어와 지원 종류만 전송할 수 있습니다.')
    purpose=params.get('purpose',[''])[0]
    query=params.get('q',[''])[0].strip()
    intent=params.get('intent',[''])[0]
    if purpose and purpose not in SEMANTIC_PURPOSES:
        raise ValueError('지원 분야를 확인해 주세요.')
    if intent and intent not in SEMANTIC_INTENTS.get(purpose,{}):
        raise ValueError('지원 종류를 확인해 주세요.')
    if len(query)>200 or not (query or purpose):
        raise ValueError('검색어나 지원 분야를 선택해 주세요.')
    # A specific support type replaces the broad purpose phrase (e.g. deposit bias for repairs).
    terms=SEMANTIC_INTENTS.get(purpose,{}).get(intent,SEMANTIC_PURPOSES.get(purpose,''))
    return ' '.join(filter(None,[query,terms]))

def local_request(handler):
    """Admin pages answer only a browser on this PC that addressed the server directly."""
    host=(handler.headers.get('Host') or '').rsplit(':',1)[0].strip('[]').lower()
    proxied=any(handler.headers.get(name) for name in ('X-Forwarded-For','Forwarded','X-Real-IP'))
    return handler.client_address[0] in ('127.0.0.1','::1') and host in ('127.0.0.1','localhost','::1') and not proxied


HOUSING_BODY='''<h1>주택 공고</h1><p class="lead">LH·마이홈·청약홈에서 수집한 임대·분양 공고예요. 고른 지역은 이 화면에서만 쓰고 서버로 보내지 않아요.</p>
<form class="search-form housing-filter"><div><label for="housing-region">지역</label><select id="housing-region"><option value="">전체 지역</option></select></div>
<div><label for="housing-kind">공급 유형</label><select id="housing-kind"><option value="">전체 유형</option></select></div>
<div><label class="storage-option"><input type="checkbox" id="housing-ended"><span>마감된 공고도 보기</span></label></div></form>
<p class="note" id="housing-note" role="status">공고를 불러오는 중이에요.</p>
<div class="count"><strong id="housing-count"></strong></div><div id="housing-list"><div id="housing-results" class="grid"></div></div>
<script src="/housing.js" defer></script>'''

BUSINESS_BODY='''<h1>사업자 지원</h1><p class="lead">기업마당에서 수집한 중소기업·소상공인·창업자 지원사업 공고예요. 고른 조건은 이 화면에서만 쓰고 서버로 보내지 않아요.</p>
<form id="business-form" class="search-form housing-filter"><div><label for="business-query">검색어</label><input id="business-query" type="search" maxlength="60" autocomplete="off" placeholder="사업 이름, 기관, 대상"></div>
<div><label for="business-field">분야</label><select id="business-field"><option value="">전체</option></select></div>
<div><label for="business-region">지역</label><select id="business-region"><option value="">전체</option></select></div>
<div><label class="storage-option"><input type="checkbox" id="business-ended"><span>마감된 공고도 보기</span></label></div></form>
<p class="note" id="business-note" role="status">공고를 불러오는 중이에요.</p>
<div class="count"><strong id="business-count"></strong></div><div id="business-results" class="grid"></div>
<div class="form-actions"><button type="button" id="business-more" class="secondary hidden">공고 더 보기</button></div>
<script src="/business.js" defer></script>'''

HOUSING_DETAIL_BODY='''<a href="/housing">공고 목록</a><div id="housing-detail"><p role="status">공고를 불러오는 중이에요.</p></div><script src="/housing.js" defer></script>'''

ADMIN_BODY='''<h1>관리자</h1><p class="lead">새벽 자동 갱신이 무엇을 가져오고 바꿨는지 확인하는 화면이에요. 이 PC에서만 열려요.</p>
<div id="admin-root"><p role="status">불러오는 중이에요.</p></div><script src="/admin.js" defer></script>'''

SOURCES = {"gov24":"정부24", "welfare-central":"복지로 중앙부처", "welfare-local":"복지로 지자체", "youth-center":"온통청년"}
LABELS = {"summary":"제도 소개","target":"지원 대상","criteria":"선정 기준","benefit":"지원 내용",
          "application":"신청 방법","documents":"구비 서류","deadline":"신청 기한",
          "reference_year":"기준 연도","effective_from":"시행 시작일","effective_to":"시행 종료일",
          "law":"근거 법령","region":"지역","district":"시군구","source_modified_at":"원천 수정일"}



def esc(value):
    return html.escape(str(value or ""), quote=True)


def safe_link(url, label, button=False):
    try:
        parsed = urlsplit(str(url or ""))
        valid = parsed.scheme in ("http","https") and bool(parsed.netloc)
    except ValueError:
        valid = False
    if not valid:
        return '<span class="missing">공식 링크 미확인</span>'
    cls = ' class="link-button"' if button else ''
    return f'<a{cls} href="{esc(url)}" target="_blank" rel="noopener noreferrer">{esc(label)}</a>'


def layout(title, body, active="/", wide=False):
    nav = ""
    for path,label in (("/", "혜택 찾기"), ("/business", "사업자 지원"), ("/account", "마이페이지")):
        current = ' class="active" aria-current="page"' if active == path else ""
        nav += f'<a href="{path}"{current}>{label}</a>'
    return f"""<!doctype html><html lang="ko"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><meta name="description" content="내 조건에 맞는 생활 혜택을 발견하는 Bene_Fit">
<title>{esc(title)} · Bene_Fit</title><link rel="stylesheet" href="/styles.css"><script src="/profile_crypto.js" defer></script><script src="/app.js" defer></script><script src="/housing.js" defer></script><script src="/guided.js" defer></script><script src="/family.js" defer></script><script src="/rules.js" defer></script>
</head><body><header class="site-header"><div class="container"><a class="brand" href="/"><span class="logo">BF</span><span>Bene<em>_Fit</em></span></a>
<nav aria-label="주요 메뉴">{nav}</nav></div></header>
<main class="{"wide" if wide else "wrap"}">{body}</main>
<footer class="container">Bene_Fit · Your Benefits, Your Best Friend.<br>최종 자격과 신청 가능 여부는 해당 기관의 공식 안내를 확인해 주세요. 같은 제도가 출처별로 표시될 수 있습니다.<br><a href="/progress">데이터 준비 과정</a></footer></body></html>"""


def option(value, label, selected):
    return f'<option value="{esc(value)}"{" selected" if value == selected else ""}>{esc(label)}</option>'


def listing(db, params):
    query=params.get("q",[""])[0].strip()
    if len(query)>200 or (query and not norm(query)):
        raise ValueError("한글·영문·숫자로 검색어를 입력해 주세요.")
    return layout("가족 혜택 탐색",guided_body(query),"/",True)


def detail(record):
    if not record:
        return None
    f=record["fields"]
    body=f"""<a href="/">혜택 목록</a><div class="detail-top"><span class="badge">{esc(SOURCES[record['source']])}</span>
<h1>{esc(f.get('name','이름 미확인'))}</h1><p class="lead">{esc(f.get('agency','기관 미확인'))}</p>
{safe_link(f.get('source_url'),'공식 안내 보기',True)}
{safe_link(f['apply_url'],'공식 신청처 보기',True) if f.get('apply_url') else ''}</div>"""
    if not record["detail_available"]:
        body+='<div class="note">상세 정보를 아직 수집하지 못했습니다. 현재는 목록의 요약 정보이며, 누락 항목은 공식 안내에서 확인해 주세요.</div>'
    if record.get('source_missing'):
        body+='<div class="note warning">최근 원본 목록에서 확인되지 않은 제도예요. 끝났거나 바뀌었을 수 있으니 신청 전에 해당 기관에 확인해 주세요.</div>'
    body+='<div class="note">적용 지역과 신청 자격은 검증 전입니다. 신청 기한이 표시되어 있어도 현재 접수 중이라는 뜻은 아닙니다.</div>'
    body+=f'<section class="panel" id="rule-check" data-record-id="{esc(record["id"])}"><h2>조건 검토 상태</h2><button type="button" id="load-rule-check" class="secondary">검토 상태 확인</button><div id="rule-check-output" role="status" aria-live="polite"></div></section>'
    for field,label in LABELS.items():
        if field in ("target","criteria","benefit","application","documents","deadline") or f.get(field):
            value=f.get(field)
            body+=f'<section class="panel"><h2>{label}</h2><div class="content{"" if value else " missing"}">{esc(value) if value else "미확인 · 공식 안내를 확인해 주세요."}</div></section>'
    for field,label in (("baslawList","관련 법령"),("basfrmList","서식·자료"),("inqplCtadrList","문의처"),("inqplHmpgReldList","관련 사이트")):
        refs=record.get("source_references",{}).get(field,[])
        if isinstance(refs,dict): refs=[refs]
        if not isinstance(refs,list): continue
        items=[]
        for item in refs:
            if not isinstance(item,dict): continue
            name=item.get("servSeDetailNm") or "자료"
            url=item.get("servSeDetailLink") or ""
            items.append("<li>"+(safe_link(url,name) if url.startswith(("http://","https://")) else esc(name+" "+url))+"</li>")
        if items:
            body+=f'<section class="panel"><h2>{label}</h2><ul>{"".join(items)}</ul></section>'
    body+=f"""<section class="panel"><h2>정보 확인</h2><p class="meta">목록 조회: {esc(record.get('checked_at') or '미확인')}<br>
상세 조회: {esc(record.get('detail_checked_at') or '별도 조회시각 미확인')}<br>원천 ID: {esc(record['source_id'])}</p>
<details><summary>항목별 정보 출처</summary><ul>"""
    for field,provenance in record.get("provenance",{}).items():
        if field in LABELS:
            origin="상세" if provenance["record"]=="detail" else "목록"
            body+=f'<li>{esc(LABELS[field])}: {esc(SOURCES[record["source"]])} {origin}</li>'
    return layout(f.get("name","제도 상세"),body+"</ul></details></section>")


CATALOG_CACHE={'at':0.0,'plain':b'','gzip':b'','etag':''}
CATALOG_LOCK=threading.Lock()
CATALOG_TTL=300


def catalog_store(build):
    plain=build().encode('utf-8')
    CATALOG_CACHE.update(at=time.monotonic(),plain=plain,gzip=gzip.compress(plain,5),etag='"'+hashlib.sha256(plain).hexdigest()[:24]+'"')


def topic_fields(row):
    """The fields a program belongs to, and 'audience' when it is written for businesses rather than people."""
    topics = classify(row["fields"], row.get("source")) + (["youth"] if row.get("source") == "youth-center" else [])
    return {"topics": topics} | ({"audience": "business"} if audience(row["fields"], topics) else {})


def catalog_cached(build):
    """The catalog JSON for everyone, with a gzip copy and an ETag. Rebuilt at most every CATALOG_TTL seconds;
    once it is stale the old copy is still served while a background thread builds the new one."""
    with CATALOG_LOCK:
        if not CATALOG_CACHE['plain']:
            catalog_store(build)
        elif time.monotonic()-CATALOG_CACHE['at']>CATALOG_TTL and not CATALOG_CACHE.get('building'):
            CATALOG_CACHE['building']=True
            def refresh():
                try:
                    plain=build()
                    with CATALOG_LOCK:
                        catalog_store(lambda: plain)
                except Exception as error:
                    print(f'Catalog refresh failed: {type(error).__name__}',file=sys.stderr,flush=True)
                finally:
                    CATALOG_CACHE['building']=False
                    # A failed rebuild is retried after another interval, not on every request.
                    CATALOG_CACHE['at']=time.monotonic()
            threading.Thread(target=refresh,name='catalog-refresh',daemon=True).start()
        return {k:CATALOG_CACHE[k] for k in ('plain','gzip','etag')}


class Handler(BaseHTTPRequestHandler):
    database=OUTPUT/"catalog.sqlite"
    use_postgres=True
    # Set at startup only when sign-in is configured; otherwise there are no account routes.
    auth=None

    def log_message(self,*args):
        pass

    def respond(self,status,body,content_type="text/html; charset=utf-8",cookies=(),headers=()):
        if isinstance(body,dict):
            # A cached answer: revalidated by ETag, gzip when the browser takes it.
            if self.headers.get("If-None-Match")==body["etag"]:
                status,data,cache,headers=304,b"","no-cache",(("ETag",body["etag"]),)
            else:
                zipped="gzip" in (self.headers.get("Accept-Encoding") or "")
                data,cache=(body["gzip"] if zipped else body["plain"]),"no-cache"
                headers=(("ETag",body["etag"]),("Vary","Accept-Encoding"))+((("Content-Encoding","gzip"),) if zipped else ())
        else:
            data,cache=body.encode("utf-8"),"no-store"
        self.send_response(status)
        self.send_header("Content-Type",content_type)
        self.send_header("Content-Length",str(len(data)))
        self.send_header("Cache-Control",cache)
        for cookie in cookies: self.send_header("Set-Cookie",cookie)
        for name,value in headers: self.send_header(name,value)
        self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("Content-Security-Policy","default-src 'none'; script-src 'self'; connect-src 'self'; style-src 'self' 'unsafe-inline'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        if self.auth and self.path in auth_web.POSTS:
            return auth_web.post(self,self.auth,layout)
        def respond(status,value):
            return self.respond(status,json.dumps(value,ensure_ascii=False),'application/json; charset=utf-8')
        if self.path!='/api/evidence-summary':
            return respond(404,{'message':'찾을 수 없는 경로입니다.'})
        origin=self.headers.get('Origin')
        if origin and origin not in {f'http://127.0.0.1:{self.server.server_port}',f'http://localhost:{self.server.server_port}'}:
            return respond(403,{'message':'같은 사이트에서만 요청할 수 있습니다.'})
        if self.headers.get('Content-Type','').split(';')[0].strip().lower()!='application/json':
            return respond(415,{'message':'JSON 요청이 필요합니다.'})
        try:
            length=int(self.headers.get('Content-Length','0'))
            if not 1<=length<=4096:
                return respond(413,{'message':'요청 크기를 확인해 주세요.'})
            value=json.loads(self.rfile.read(length).decode('utf-8'))
            if not isinstance(value,dict) or set(value)-{'id','chunk_ids','q','purpose','intent'}:
                raise ValueError('검색어·지원 종류·제도·근거 ID만 전송할 수 있습니다.')
            if any(not isinstance(v,str) for k,v in value.items() if k!='chunk_ids'):
                raise ValueError('요청 형식을 확인해 주세요.')
            params={k:[value[k]] for k in ('q','purpose','intent') if k in value}
            public_query=semantic_query(params)
            # Broad purpose terms must not disguise an unrelated or vague explicit question.
            query=value.get('q','').strip() or public_query
            from evidence_summary import summarize
            return respond(200,summarize(value.get('id'),value.get('chunk_ids'),query))
        except ValueError as error:
            return respond(400,{'message':str(error)})
        except (RuntimeError,psycopg.Error,OSError) as error:
            return respond(503,{'message':'요약을 사용할 수 없습니다. 원문 근거를 확인해 주세요.'})

    def do_GET(self):
        try:
            parsed=urlsplit(self.path)
            if self.auth and auth_web.get(self,self.auth,layout,parsed.path,parsed.query):
                return
            params=parse_qs(parsed.query,keep_blank_values=True,max_num_fields=12)
            if parsed.path in ("/styles.css","/app.js","/profile_crypto.js","/guided.js","/family.js","/progress.js","/rules.js","/housing.js","/business.js") or (parsed.path=="/admin.js" and local_request(self)):
                content_type = "text/css; charset=utf-8" if parsed.path.endswith(".css") else "text/javascript; charset=utf-8"
                return self.respond(200,(WEB/parsed.path[1:]).read_text(encoding="utf-8-sig"),content_type)
            if parsed.path == '/progress':
                body='''<h1>검색 데이터 준비 과정</h1><p>공공 제도 설명만 처리합니다. 개인정보는 임베딩하지 않습니다.</p>
<section class="panel" id="embedding-progress"><h2>임베딩 준비 현황</h2>
<p id="embedding-state" role="status">진행 상황 확인 중</p><progress id="embedding-meter" max="1" value="0" style="width:100%"></progress>
<p id="embedding-count"></p><p id="embedding-speed"></p><p id="embedding-updated" class="meta"></p></section>
<section class="panel" id="refresh-status"><h2>자료 갱신</h2>
<p id="refresh-state" role="status">확인 중</p><p id="refresh-detail" class="meta"></p></section>
<ol><li>수집한 원문·검색 조각 준비: 완료</li><li>전체 임베딩 생성: <span id="embedding-step-two">확인 중</span></li>
<li>검색 기능: KURE-v3 공식 근거 검색</li><li>웹 연결: 전체 생성·활성화 후 의미 검색 제공</li></ol>
<p>페이지는 5초마다 갱신됩니다. 창을 닫아도 생성은 계속됩니다. 유사도 검색은 자격 충족 판정이 아닙니다.</p>
<a href="/">혜택 검색으로 이동</a><script src="/progress.js" defer></script>'''
                return self.respond(200,layout('데이터 준비 과정',body))
            if parsed.path == '/housing/notice':
                return self.respond(200,layout('공고 상세',HOUSING_DETAIL_BODY,'/housing'))
            if parsed.path == '/business':
                return self.respond(200,layout('사업자 지원',BUSINESS_BODY,'/business'))
            if parsed.path == '/housing':
                return self.respond(200,layout('주택 공고',HOUSING_BODY,'/housing'))
            if parsed.path == '/admin' or parsed.path == '/api/admin':
                # Operator pages: this machine only, and never behind a proxy that would hide the real caller.
                if not local_request(self):
                    return self.respond(404,layout("찾을 수 없음","<h1>페이지를 찾을 수 없습니다.</h1><a href='/'>혜택 검색</a>"))
                if parsed.path == '/admin':
                    return self.respond(200,layout('관리자',ADMIN_BODY,'/admin'))
                import admin_data
                with pg_connect() as admin_db:
                    try:
                        import pg_embeddings
                        coverage=pg_coverage()
                    except (ImportError,psycopg.Error):
                        coverage=None
                    return self.respond(200,json.dumps(admin_data.overview(admin_db,coverage),ensure_ascii=False,default=str),'application/json; charset=utf-8')
            if parsed.path == '/api/business':
                import business_list
                with pg_connect() as business_db:
                    return self.respond(200,json.dumps(business_list.listing(business_db),ensure_ascii=False),'application/json; charset=utf-8')
            if parsed.path == '/api/housing':
                import housing_list
                with pg_connect() as housing_db:
                    return self.respond(200,json.dumps(housing_list.listing(housing_db),ensure_ascii=False),'application/json; charset=utf-8')
            if parsed.path == '/api/refresh-status':
                return self.respond(200,json.dumps(refresh_status()),'application/json; charset=utf-8')
            if parsed.path == '/api/embedding-status':
                import embedding_search
                import pg_embeddings
                progress={}
                progress_path=pg_embeddings.PROGRESS if self.use_postgres else embedding_search.PROGRESS
                if progress_path.exists():
                    progress=json.loads(progress_path.read_text(encoding='utf-8'))
                coverage=pg_coverage() if self.use_postgres else embedding_search.status()
                if self.use_postgres and progress.get('model_id')!=coverage.get('model_id'):
                    progress={}
                runtime={'query_ready':pg_embeddings.QUERY_READY.is_set()} if self.use_postgres else {}
                return self.respond(200,json.dumps({'coverage':coverage,'progress':progress,'runtime':runtime}), 'application/json; charset=utf-8')
            if parsed.path == '/api/rules':
                if set(params)!={'id'} or len(params['id'])!=1 or not 1<=len(params['id'][0])<=120:
                    raise ValueError('제도 ID만 전송할 수 있습니다.')
                from rule_packet import packet
                with pg_connect() as rule_db:
                    result=packet(rule_db,params['id'][0])
                return self.respond(200 if result else 404,json.dumps(result or {'message':'현재 제도를 찾을 수 없습니다.'},ensure_ascii=False),'application/json; charset=utf-8')
            if parsed.path == '/api/semantic':
                query=semantic_query(params)
                if self.use_postgres:
                    import pg_embeddings
                    try:
                        # The browser drops other regions locally, so it needs spare candidates. Region is
                        # never sent here; central programs are requested for the separate nationwide list.
                        result=pg_embeddings.search(query,100,national=40)
                    except RuntimeError as error:
                        print(f'Semantic request failed: {type(error).__name__}',file=sys.stderr,flush=True)
                        return self.respond(503,json.dumps({'error':'EMBEDDING_UNAVAILABLE','message':'의미 검색을 준비 중입니다. 키워드 방식으로 안내합니다.'},ensure_ascii=False),'application/json; charset=utf-8')
                    return self.respond(200,json.dumps(result,ensure_ascii=False),'application/json; charset=utf-8')
                import embedding_search
                result=embedding_search.search(query,20)
                return self.respond(200,json.dumps(result,ensure_ascii=False),'application/json; charset=utf-8')
            if parsed.path == "/account":
                # Reached only while sign-in is off; family profiles work without an account.
                body='<h1>마이페이지</h1><section class="panel"><p>계정 로그인은 아직 준비 중이에요.</p></section>'+family_body()
                return self.respond(200,layout("마이페이지",body,"/account"))
            if parsed.path == "/my":
                return self.respond(303,"",headers=(("Location","/account"),))
            if parsed.path == "/recommended":
                return self.respond(200,layout("나의 맞춤 혜택",guided_body(),"/",True))
            with closing(pg_connect() if self.use_postgres else sqlite3.connect(self.database.as_uri()+"?mode=ro",uri=True)) as db:
                if parsed.path == "/api/catalog":
                    def build():
                        records=[]
                        fields=("name","agency","category","summary","target","criteria","benefit","region","district","life_stage")
                        rows=pg_records(db) if self.use_postgres else (json.loads(raw) for raw, in db.execute("SELECT record FROM benefits ORDER BY id"))
                        if self.use_postgres:
                            import youth_catalog
                            rows=list(rows)+youth_catalog.records(db)
                        owners,gone,long_gone={},set(),set()
                        if self.use_postgres:
                            from pg_catalog import org_regions,org_rows,missing_ids,gone_ids
                            from profile_ui import REGIONS
                            owners=org_regions(org_rows(db),REGIONS)
                            gone=missing_ids(db)
                            long_gone=gone_ids(db)
                        for row in rows:
                            records.append({k:row.get(k) for k in ("id","source","review_group","detail_available")} | owners.get(row.get("id"),{}) |
                                ({"source_missing":True} if row.get("id") in gone else {}) |
                                ({"source_gone":True} if row.get("id") in long_gone else {}) |
                                catalog_fields(row["fields"].get("deadline")) | topic_fields(row) |
                                {k:row[k] for k in ("age_window","marriage","work_states","school_states") if k in row} |
                                {"fields":{k:v for k,v in row["fields"].items() if k in fields},
                                 "source_condition_codes":{k:v for k,v in row.get("source_condition_codes",{}).items() if k in ("JA0110","JA0111")}})
                        return json.dumps({"records":records},ensure_ascii=False)
                    # The same answer for everyone: built at most every few minutes, sent gzipped, revalidated by ETag.
                    return self.respond(200,catalog_cached(build),"application/json; charset=utf-8")
                if parsed.path=="/":
                    return self.respond(200,listing(db,params))
                if parsed.path=="/benefit":
                    identifier=params.get("id",[""])[0]
                    if len(identifier)>200:
                        raise ValueError("제도 ID를 확인해 주세요.")
                    if self.use_postgres:
                        from pg_catalog import missing_ids
                        record=next(pg_records(db,identifier),None)
                        if record is None and identifier.startswith("youth-center:"):
                            import youth_catalog
                            record=youth_catalog.one(db,identifier)
                        if record and identifier in missing_ids(db):
                            record={**record,'source_missing':True}
                    else:
                        raw=db.execute('SELECT record FROM benefits WHERE id=?',(identifier,)).fetchone()
                        record=json.loads(raw[0]) if raw else None
                    body=detail(record)
                    if body is not None:
                        return self.respond(200,body)
            self.respond(404,layout("찾을 수 없음","<h1>페이지를 찾을 수 없습니다.</h1><a href='/'>혜택 검색</a>"))
        except ValueError as error:
            self.respond(400,layout("검색 조건 확인",f"<h1>검색 조건을 확인해 주세요.</h1><p>{esc(error)}</p><a href='/'>혜택 검색</a>"))
        except (sqlite3.Error, psycopg.Error, OSError, ImportError) as error:
            print(f'Catalog request failed: {type(error).__name__}',file=sys.stderr,flush=True)
            self.respond(503,layout("데이터 확인 필요","<h1>검색 데이터를 읽을 수 없습니다.</h1><p>검색 목록을 준비한 뒤 다시 시도해 주세요.</p>"))


def warm_search():
    import pg_embeddings
    started=time.perf_counter()
    try:
        with pg_embeddings.MODEL_LOCK:
            with pg_connect() as db:
                pg_embeddings.prewarm_vectors(db)
            pg_embeddings.encode(['공공 지원 안내'],pg_embeddings.CONFIG['query_prompt'],
                                 pg_embeddings.CONFIG.get('query_device','cpu'))
        print(f'Search query model ready in {time.perf_counter()-started:.2f}s',flush=True)
    except Exception as error:
        print(f'Search warmup failed: {type(error).__name__}',file=sys.stderr,flush=True)


def warm_catalog(port):
    """Ask this server for the catalog once so the first visitor gets the cached copy."""
    import urllib.request
    try:
        urllib.request.urlopen(f'http://127.0.0.1:{port}/api/catalog',timeout=120).read(1)
    except Exception as error:
        print(f'Catalog warmup failed: {type(error).__name__}',file=sys.stderr,flush=True)


def log_without_console(folder=Path(__file__).resolve().parents[1]/'data/knowledge'):
    """A server started at sign-in has no console; libraries still need somewhere to print."""
    if sys.stdout is not None and sys.stderr is not None:
        return
    folder.mkdir(parents=True,exist_ok=True)
    sys.stdout=(folder/'web.stdout.log').open('w',encoding='utf-8',buffering=1)
    sys.stderr=(folder/'web.stderr.log').open('w',encoding='utf-8',buffering=1)
    (folder/'web.pid').write_text(str(os.getpid()),encoding='ascii')


def main():
    log_without_console()
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port",type=int,default=8765)
    parser.add_argument('--wait-database',type=int,default=0,help='Seconds to wait for PostgreSQL to start')
    args=parser.parse_args()
    try:
        wait_for_database(args.wait_database)
    except psycopg.Error:
        parser.error('PostgreSQL is unavailable or not migrated; check .env.postgres and run migrate_postgres.py')
    Handler.auth=auth_web.ready()
    # Prevent a second Windows server from sharing the same listening port.
    ThreadingHTTPServer.allow_reuse_address=False
    server=ThreadingHTTPServer(("127.0.0.1",args.port),Handler)
    print(f"Local: http://127.0.0.1:{server.server_port}",flush=True)
    threading.Thread(target=warm_search,name='search-warmup',daemon=True).start()
    threading.Thread(target=warm_catalog,args=(server.server_port,),name='catalog-warmup',daemon=True).start()
    try: server.serve_forever()
    except KeyboardInterrupt: pass
    finally: server.server_close()


if __name__=="__main__":
    main()
