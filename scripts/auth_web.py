"""Sign-in pages and cookies for the local web server. Business rules are in auth.py."""
import hmac
import html
import secrets
import sys
from http.cookies import CookieError, SimpleCookie
from urllib.parse import parse_qs, urlsplit

import psycopg

import auth
from guided_ui import family_body
from pg_db import connect

STATE_COOKIE, SESSION_COOKIE = 'bf_state', 'bf_session'
POSTS = ('/auth/logout', '/account/delete')
# The callback address carries a one-time code. "no-referrer" would also blank the Origin of our forms.
PRIVATE = (('Referrer-Policy', 'same-origin'),)


class Auth:
    def __init__(self, settings, open_db=None, call=auth.request_json):
        self.settings, self.call = settings, call
        self.open_db = open_db or (lambda: connect(database=settings.get('AUTH_DATABASE')))
        self.limiter = auth.Limiter()
        address = urlsplit(settings['KAKAO_REDIRECT_URI'])
        self.host, self.origin = address.netloc, f'{address.scheme}://{address.netloc}'
        self.secure = address.scheme == 'https'

    def cookie(self, name, value, path, age):
        parts = [f'{name}={value}', f'Path={path}', f'Max-Age={age}', 'HttpOnly', 'SameSite=Lax']
        return '; '.join(parts + (['Secure'] if self.secure else []))


def ready():
    """The configured sign-in, or None so the site stays as it is without accounts."""
    try:
        settings = auth.load()
        if not settings:
            return None
        value = Auth(settings)
        with value.open_db() as db:
            if not db.execute("SELECT to_regclass('bene_fit_member.member_session')").fetchone()[0]:
                raise ValueError('database/009_member_auth.sql is not applied')
        return value
    except (ValueError, psycopg.Error) as error:
        reason = str(error) if isinstance(error, ValueError) else type(error).__name__
        print(f'Sign-in is off: {reason}', file=sys.stderr, flush=True)
        return None


def cookie_value(handler, name):
    try:
        item = SimpleCookie(handler.headers.get('Cookie', '')).get(name)
    except CookieError:
        return ''
    return item.value if item else ''


def page(handler, layout, status, body, cookies=()):
    return handler.respond(status, layout('계정', body, '/account'), cookies=cookies, headers=PRIVATE)


def redirect(handler, location, cookies=()):
    return handler.respond(303, '', cookies=cookies, headers=(('Location', location), *PRIVATE))


def message(text):
    return f'<h1>계정</h1><section class="panel"><p>{html.escape(text)}</p><a href="/account">계정 화면으로</a></section>'


def account_body(service, token, member):
    if not member:
        return ('<h1>계정</h1><section class="panel"><p>로그인하지 않아도 모든 검색을 이용할 수 있습니다. '
                '지금은 로그인해도 가족 정보나 검색 조건을 서버에 저장하지 않습니다.</p>'
                '<p>저장하는 것: 카카오 회원번호를 알아볼 수 없게 바꾼 값, 가입 상태, 로그인 유지 정보.</p>'
                '<a class="link-button" href="/auth/kakao/start">카카오로 로그인</a></section>')
    csrf = auth.keyed(service.settings, 'csrf', token)
    hidden = f'<input type="hidden" name="csrf" value="{csrf}">'
    return ('<h1>계정</h1><section class="panel"><p>로그인했습니다.</p>'
            f'<form method="post" action="/auth/logout">{hidden}<button type="submit">로그아웃</button></form></section>'
            '<section class="panel"><h2>계정 삭제</h2><p>로그인 정보를 바로 지웁니다. 되돌릴 수 없습니다.</p>'
            f'<form method="post" action="/account/delete">{hidden}'
            '<label class="storage-option"><input type="checkbox" name="confirm" value="yes" required> 삭제하겠습니다</label>'
            '<button type="submit" class="secondary">계정 삭제</button></form></section>')


def get(handler, service, layout, path, query):
    """Handle an account GET. Returns False when the path belongs to the rest of the site."""
    if path not in ('/account', '/auth/kakao/start', '/auth/kakao/callback'):
        return False
    if handler.headers.get('Host') != service.host:
        page(handler, layout, 400, message('설정한 주소로 접속해 주세요: ' + service.origin))
        return True
    try:
        if path == '/account':
            token = cookie_value(handler, SESSION_COOKIE)
            with service.open_db() as db:
                member = auth.session(db, token)
            page(handler, layout, 200, account_body(service, token, member) + family_body())
        elif not service.limiter.allow(handler.client_address[0]):
            page(handler, layout, 429, message('로그인 시도가 많습니다. 잠시 뒤 다시 해 주세요.'))
        elif path == '/auth/kakao/start':
            state = secrets.token_urlsafe(32)
            redirect(handler, auth.authorize_url(service.settings, state),
                     [service.cookie(STATE_COOKIE, state, '/auth', 600)])
        else:
            callback(handler, service, layout, query)
    except auth.AuthError as error:
        page(handler, layout, 502, message(str(error)), [service.cookie(STATE_COOKIE, '', '/auth', 0)])
    except psycopg.Error as error:
        print(f'Account request failed: {type(error).__name__}', file=sys.stderr, flush=True)
        page(handler, layout, 503, message('계정 기능을 지금 사용할 수 없습니다.'))
    return True


def callback(handler, service, layout, query):
    params = parse_qs(query, max_num_fields=8)
    clear = service.cookie(STATE_COOKIE, '', '/auth', 0)
    expected, state = cookie_value(handler, STATE_COOKIE), params.get('state', [''])[0]
    code = params.get('code', [''])[0]
    # The state must match the cookie of the browser that started this sign-in.
    if not expected or not hmac.compare_digest(expected.encode(), state.encode()):
        return page(handler, layout, 400, message('로그인 요청을 확인할 수 없습니다. 처음부터 다시 해 주세요.'), [clear])
    if not 1 <= len(code) <= 2000:
        return page(handler, layout, 400, message('로그인을 취소했거나 완료하지 못했습니다.'), [clear])
    subject = auth.kakao_user(service.settings, code, service.call)
    with service.open_db() as db:
        status, member, token = auth.sign_in(db, service.settings, subject)
    if token:
        return redirect(handler, '/account', [clear,
            service.cookie(SESSION_COOKIE, token, '/', auth.SESSION_SECONDS)])
    text = ('가입 신청을 받았습니다. 운영자가 승인하면 로그인할 수 있습니다. 승인 번호: ' + member
            if status == 'pending' else '이 계정은 사용할 수 없습니다.')
    return page(handler, layout, 403, message(text), [clear])


def post(handler, service, layout):
    """Handle an account POST. The caller has matched the path against POSTS."""
    if handler.headers.get('Host') != service.host or handler.headers.get('Origin') != service.origin:
        return page(handler, layout, 403, message('같은 사이트에서만 요청할 수 있습니다.'))
    if handler.headers.get('Content-Type', '').split(';')[0].strip().lower() != 'application/x-www-form-urlencoded':
        return page(handler, layout, 415, message('요청 형식을 확인해 주세요.'))
    try:
        length = int(handler.headers.get('Content-Length', '0'))
        if not 1 <= length <= 1024:
            return page(handler, layout, 413, message('요청 크기를 확인해 주세요.'))
        form = parse_qs(handler.rfile.read(length).decode('ascii'), max_num_fields=4)
        token = cookie_value(handler, SESSION_COOKIE)
        expected = auth.keyed(service.settings, 'csrf', token)
        if not token or not hmac.compare_digest(expected.encode(), form.get('csrf', [''])[0].encode()):
            return page(handler, layout, 403, message('요청을 확인할 수 없습니다. 계정 화면에서 다시 해 주세요.'))
        clear = service.cookie(SESSION_COOKIE, '', '/', 0)
        with service.open_db() as db:
            member = auth.session(db, token)
            if not member:
                return redirect(handler, '/account', [clear])
            if handler.path == '/auth/logout':
                auth.sign_out(db, token)
                return redirect(handler, '/account', [clear])
            if form.get('confirm') != ['yes']:
                return page(handler, layout, 400, message('삭제 확인을 선택해 주세요.'))
            auth.delete_member(db, member)
        return page(handler, layout, 200, message('계정을 삭제했습니다.'), [clear])
    except (ValueError, UnicodeError):
        return page(handler, layout, 400, message('요청 형식을 확인해 주세요.'))
    except psycopg.Error as error:
        print(f'Account request failed: {type(error).__name__}', file=sys.stderr, flush=True)
        return page(handler, layout, 503, message('계정 기능을 지금 사용할 수 없습니다.'))
