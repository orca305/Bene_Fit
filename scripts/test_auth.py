"""Sign-in settings and provider checks; --native DATABASE runs the whole HTTP flow on a restored copy.

The native check applies 009 and every sign-in inside one transaction that is rolled back. Kakao is
replaced by a fake: no network requests and no real account.
"""
import contextlib
import re
import sys
import tempfile
import threading
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlsplit

import auth
import auth_web
from pg_db import ROOT

SECRET = 'a' * 64


def rejects(action, kind=ValueError):
    try:
        action()
    except kind:
        return
    raise AssertionError('Expected ' + kind.__name__)


def unit():
    with tempfile.TemporaryDirectory() as temp:
        path = Path(temp)/'settings'
        assert auth.load(path) is None
        auth.initialize(path)
        assert auth.load(path) is None
        rejects(lambda: auth.initialize(path), FileExistsError)
        base = {'KAKAO_REST_API_KEY':'key', 'AUTH_SECRET_KEY':SECRET,
                'KAKAO_REDIRECT_URI':'http://127.0.0.1:8765/auth/kakao/callback'}
        def write(**changes):
            path.write_text(''.join(f'{k}={v}\n' for k, v in (base | changes).items()), encoding='utf-8')
            return auth.load(path)
        assert write()['KAKAO_REST_API_KEY'] == 'key'
        assert write(KAKAO_REDIRECT_URI='https://example.test/auth/kakao/callback')
        for changes in ({'AUTH_SECRET_KEY':'short'}, {'KAKAO_REDIRECT_URI':'http://example.test/auth/kakao/callback'},
                        {'KAKAO_REDIRECT_URI':'https://example.test/other'}, {'UNKNOWN':'1'}):
            rejects(lambda: write(**changes))
    settings = base | {'KAKAO_CLIENT_SECRET':'shh'}
    query = parse_qs(urlsplit(auth.authorize_url(settings, 'st')).query)
    assert query == {'response_type':['code'], 'client_id':['key'], 'state':['st'],
                     'redirect_uri':[base['KAKAO_REDIRECT_URI']]}
    calls = []
    def provider(url, data=None, token=None):
        calls.append((url, data, token))
        return {'access_token':'t'} if url == auth.TOKEN_URL else {'id':123456}
    assert auth.kakao_user(settings, 'code', provider) == '123456'
    assert calls[0][1]['client_secret'] == 'shh' and calls[1][2] == 't'
    for reply in ({}, {'access_token':''}, []):
        rejects(lambda: auth.kakao_user(settings, 'c', lambda *a, **k: reply), auth.AuthError)
    for user in ({'id':'123'}, {'id':True}, {'id':-1}, {}):
        rejects(lambda: auth.kakao_user(settings, 'c',
                lambda url, **k: {'access_token':'t'} if url == auth.TOKEN_URL else user), auth.AuthError)
    assert auth.keyed(settings, 'kakao', '1') != auth.keyed(settings, 'csrf', '1')
    assert auth.keyed(settings, 'kakao', '1') != auth.keyed(settings | {'AUTH_SECRET_KEY':'b'*64}, 'kakao', '1')
    clock = [0]
    limiter = auth.Limiter(2, 60, lambda: clock[0])
    assert [limiter.allow('a'), limiter.allow('a'), limiter.allow('a'), limiter.allow('b')] == [True, True, False, True]
    clock[0] = 61
    assert limiter.allow('a')
    secure = auth_web.Auth(base | {'KAKAO_REDIRECT_URI':'https://example.test/auth/kakao/callback'})
    assert 'Secure' in secure.cookie('n', 'v', '/', 1)
    assert 'Secure' not in auth_web.Auth(base).cookie('n', 'v', '/', 1)
    print('Sign-in settings, provider replies, keyed hashes, limiter and cookie flags: PASS')


def native(database):
    from pg_db import connect
    from serve_catalog import Handler
    if not database.startswith('bene_fit_restorecheck_'):
        raise SystemExit('The native check runs only on a bene_fit_restorecheck_ database')
    migration = (ROOT/'database/009_member_auth.sql').read_text(encoding='utf-8')
    subject = {'id':777000111}

    def provider(url, data=None, token=None):
        if data and data.get('code') == 'broken':
            raise auth.AuthError('카카오 로그인 확인에 실패했습니다.')
        return {'access_token':'t'} if url == auth.TOKEN_URL else dict(subject)

    with connect(database=database) as db:
        assert not db.execute("SELECT to_regnamespace('bene_fit_member')").fetchone()[0], 'Schema already present'
        with db.transaction(force_rollback=True):
            db.execute(migration)
            db.execute(migration)
            server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
            host = f'127.0.0.1:{server.server_port}'
            settings = {'KAKAO_REST_API_KEY':'key', 'AUTH_SECRET_KEY':SECRET,
                        'KAKAO_REDIRECT_URI':f'http://{host}/auth/kakao/callback'}
            service = auth_web.Auth(settings, open_db=lambda: contextlib.nullcontext(db), call=provider)
            service.limiter = auth.Limiter(1000)
            previous, Handler.auth = Handler.auth, service
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                flow(db, service, host, subject)
            finally:
                Handler.auth = previous
                server.shutdown(); server.server_close(); thread.join()
        assert not db.execute("SELECT to_regnamespace('bene_fit_member')").fetchone()[0]
    print('Native sign-in flow, approval, sessions, CSRF, deletion and rollback: PASS')


def flow(db, service, host, subject):
    origin = 'http://' + host

    def request(method, path, cookies=None, form=None, headers=None):
        client = HTTPConnection(host, timeout=30)
        send = dict(headers or {})
        if cookies:
            send['Cookie'] = '; '.join(f'{k}={v}' for k, v in cookies.items())
        body = None
        if form is not None:
            body = urlencode(form)
            send.setdefault('Content-Type', 'application/x-www-form-urlencoded')
        client.request(method, path, body, send)
        response = client.getresponse()
        result = response.status, response.read().decode('utf-8'), response.headers
        client.close()
        return result

    def given(headers, name):
        for value in headers.get_all('Set-Cookie') or []:
            if value.startswith(name+'='):
                return value.split(';')[0].split('=', 1)[1], value
        return None, ''

    def count(table):
        return db.execute(f'SELECT count(*) FROM bene_fit_member.{table}').fetchone()[0]

    def sign(code='ok'):
        status, _, headers = request('GET', '/auth/kakao/start')
        state, cookie = given(headers, 'bf_state')
        assert status == 303 and state and all(x in cookie for x in ('HttpOnly', 'SameSite=Lax', 'Path=/auth'))
        target = urlsplit(headers['Location'])
        assert target.netloc == 'kauth.kakao.com' and parse_qs(target.query)['state'] == [state]
        return request('GET', '/auth/kakao/callback?'+urlencode({'code':code, 'state':state}), {'bf_state':state})

    status, body, headers = request('GET', '/account')
    assert status == 200 and '/auth/kakao/start' in body and headers['Referrer-Policy'] == 'same-origin'
    assert 'href="/account"' in body
    assert request('GET', '/account', headers={'Host':'evil.test'})[0] == 400
    # A callback that this browser did not start creates nothing.
    for cookies, state in (({}, 'x'), ({'bf_state':'a'}, 'b'), ({'bf_state':'a'}, '')):
        assert request('GET', f'/auth/kakao/callback?code=ok&state={state}', cookies)[0] == 400
    assert sign('')[0] == 400 and count('member') == 0
    status, body, _ = sign('broken')
    assert status == 502 and count('member') == 0
    status, body, headers = sign()
    member = re.search(r'승인 번호: (\d+)', body)[1]
    assert status == 403 and given(headers, 'bf_session')[0] is None
    assert (count('member'), count('member_credential'), count('member_session')) == (1, 1, 0)
    stored = db.execute('SELECT subj_hash FROM bene_fit_member.member_credential').fetchone()[0]
    assert str(subject['id']) not in stored and stored == auth.keyed(service.settings, 'kakao', str(subject['id']))
    assert sign()[0] == 403 and count('member') == 1
    assert auth.set_status(db, member, 'active') == 1

    def signed_in():
        status, _, headers = sign()
        token, cookie = given(headers, 'bf_session')
        assert status == 303 and headers['Location'] == '/account' and token
        assert all(x in cookie for x in ('HttpOnly', 'SameSite=Lax', 'Path=/'))
        status, body, _ = request('GET', '/account', {'bf_session':token})
        assert status == 200 and '/auth/logout' in body
        return token, re.search(r'name="csrf" value="([0-9a-f]{64})"', body)[1]

    token, csrf = signed_in()
    assert db.execute('SELECT token_hash FROM bene_fit_member.member_session').fetchone()[0] == auth.digest(token)
    cookies, good = {'bf_session':token}, {'Origin':origin}
    for path in auth_web.POSTS:
        assert request('POST', path, cookies, {'csrf':csrf, 'confirm':'yes'})[0] == 403
        assert request('POST', path, cookies, {'csrf':csrf}, {'Origin':'http://evil.test'})[0] == 403
        assert request('POST', path, cookies, {'csrf':'0'*64, 'confirm':'yes'}, good)[0] == 403
        assert request('POST', path, {}, {'csrf':csrf, 'confirm':'yes'}, good)[0] == 403
        assert request('POST', path, cookies, {'csrf':csrf}, good | {'Content-Type':'text/plain'})[0] == 415
    assert count('member_session') == 1 and count('member') == 1
    status, _, headers = request('POST', '/auth/logout', cookies, {'csrf':csrf}, good)
    assert status == 303 and 'Max-Age=0' in given(headers, 'bf_session')[1] and count('member_session') == 0
    assert '/auth/kakao/start' in request('GET', '/account', cookies)[1]

    for column in ("expire_dttm=now()-interval '1 second'",
                   f"last_seen_dttm=now()-make_interval(secs=>{auth.IDLE_SECONDS+1})"):
        token, _ = signed_in()
        db.execute('UPDATE bene_fit_member.member_session SET '+column+' WHERE token_hash=%s', (auth.digest(token),))
        assert auth.session(db, token) is None
    token, _ = signed_in()
    assert auth.set_status(db, member, 'blocked') == 1 and count('member_session') == 0
    assert auth.session(db, token) is None and sign()[0] == 403
    auth.set_status(db, member, 'active')

    token, csrf = signed_in()
    cookies = {'bf_session':token}
    assert request('POST', '/account/delete', cookies, {'csrf':csrf}, good)[0] == 400 and count('member') == 1
    status, body, _ = request('POST', '/account/delete', cookies, {'csrf':csrf, 'confirm':'yes'}, good)
    assert status == 200 and '삭제했습니다' in body
    assert (count('member'), count('member_credential'), count('member_session')) == (0, 0, 0)

    for number in range(auth.PENDING_LIMIT):
        assert auth.sign_in(db, service.settings, str(1000+number))[0] == 'pending'
    rejects(lambda: auth.sign_in(db, service.settings, '9999'), auth.AuthError)
    assert count('member') == auth.PENDING_LIMIT
    service.limiter = auth.Limiter(1)
    assert request('GET', '/auth/kakao/start')[0] == 303 and request('GET', '/auth/kakao/start')[0] == 429


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    unit()
    if '--native' in sys.argv:
        native(sys.argv[sys.argv.index('--native')+1])
