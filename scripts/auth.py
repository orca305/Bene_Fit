"""Kakao sign-in and server sessions. Off unless .env.auth is complete. No profile data is stored.

init      write .env.auth with a new secret key, leaving the Kakao values for you to fill in
list      show members and their status
approve   let a pending member sign in
block     end a member's sessions and refuse further sign-ins
delete    physically delete a member, their sign-in and sessions
"""
import argparse
import hashlib
import hmac
import json
import secrets
import sys
import threading
import time
from urllib.error import URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen

from pg_db import ROOT, connect

SETTINGS = ROOT / '.env.auth'
KEYS = ('KAKAO_REST_API_KEY', 'KAKAO_CLIENT_SECRET', 'KAKAO_REDIRECT_URI', 'AUTH_SECRET_KEY', 'AUTH_DATABASE')
AUTHORIZE_URL = 'https://kauth.kakao.com/oauth/authorize'
TOKEN_URL = 'https://kauth.kakao.com/oauth/token'
USER_URL = 'https://kapi.kakao.com/v2/user/me'
SESSION_SECONDS = 14 * 24 * 3600
IDLE_SECONDS = 3 * 24 * 3600
# Anyone with a Kakao account can reach the sign-in page, so unapproved accounts are capped.
PENDING_LIMIT = 20


class AuthError(Exception):
    """A sign-in step failed. The message is safe to show; provider responses are never included."""


def load(path=SETTINGS):
    """Settings, or None when sign-in is not configured. A partly wrong file is an error."""
    if not path.exists():
        return None
    values = {}
    for line in path.read_text(encoding='utf-8-sig').splitlines():
        if line.strip() and not line.lstrip().startswith('#'):
            name, sep, value = line.partition('=')
            if not sep or name.strip() not in KEYS:
                raise ValueError('Invalid .env.auth entry')
            values[name.strip()] = value.strip()
    if not values.get('KAKAO_REST_API_KEY') or not values.get('KAKAO_REDIRECT_URI'):
        return None
    if len(values.get('AUTH_SECRET_KEY', '')) < 64:
        raise ValueError('AUTH_SECRET_KEY needs at least 64 characters; create the file with: auth.py init')
    address = urlsplit(values['KAKAO_REDIRECT_URI'])
    local = address.hostname in ('127.0.0.1', 'localhost')
    if address.path != '/auth/kakao/callback' or not (address.scheme == 'https' or address.scheme == 'http' and local):
        raise ValueError('KAKAO_REDIRECT_URI must end in /auth/kakao/callback and use https outside this PC')
    return values


def digest(token):
    return hashlib.sha256(token.encode('utf-8')).hexdigest()


def keyed(settings, purpose, value):
    return hmac.new(settings['AUTH_SECRET_KEY'].encode('utf-8'), f'{purpose}:{value}'.encode('utf-8'),
                    hashlib.sha256).hexdigest()


def authorize_url(settings, state):
    return AUTHORIZE_URL + '?' + urlencode({'response_type':'code', 'client_id':settings['KAKAO_REST_API_KEY'],
        'redirect_uri':settings['KAKAO_REDIRECT_URI'], 'state':state})


def request_json(url, data=None, token=None):
    headers = {'Accept':'application/json'}
    if token:
        headers['Authorization'] = 'Bearer ' + token
    if data is not None:
        headers['Content-Type'] = 'application/x-www-form-urlencoded;charset=utf-8'
        data = urlencode(data).encode('ascii')
    try:
        with urlopen(Request(url, data=data, headers=headers), timeout=10) as response:
            return json.loads(response.read(65536).decode('utf-8'))
    except (URLError, OSError, ValueError):
        raise AuthError('카카오 로그인 확인에 실패했습니다.') from None


def kakao_user(settings, code, call=request_json):
    """Exchange the one-time code for the user's number. The access token is used once and dropped."""
    data = {'grant_type':'authorization_code', 'client_id':settings['KAKAO_REST_API_KEY'],
            'redirect_uri':settings['KAKAO_REDIRECT_URI'], 'code':code}
    if settings.get('KAKAO_CLIENT_SECRET'):
        data['client_secret'] = settings['KAKAO_CLIENT_SECRET']
    token = call(TOKEN_URL, data=data)
    token = token.get('access_token') if isinstance(token, dict) else None
    if not isinstance(token, str) or not token:
        raise AuthError('카카오 로그인 확인에 실패했습니다.')
    user = call(USER_URL, token=token)
    number = user.get('id') if isinstance(user, dict) else None
    if type(number) is not int or number <= 0:
        raise AuthError('카카오 로그인 확인에 실패했습니다.')
    return str(number)


def sign_in(db, settings, subject):
    """Returns (status, member id, session token). Only an active member receives a token."""
    subject = keyed(settings, 'kakao', subject)
    with db.transaction():
        # Serializes first sign-ins so one person cannot create two members or pass the pending cap.
        db.execute('SELECT pg_advisory_xact_lock(661127,9)')
        db.execute('DELETE FROM bene_fit_member.member_session WHERE expire_dttm<=now()')
        row = db.execute("""SELECT m.id,m.stat_cd FROM bene_fit_member.member_credential c
            JOIN bene_fit_member.member m ON m.id=c.member_id
            WHERE c.provider_cd='kakao' AND c.subj_hash=%s""", (subject,)).fetchone()
        if not row:
            waiting = db.execute("SELECT count(*) FROM bene_fit_member.member WHERE stat_cd='pending'").fetchone()[0]
            if waiting >= PENDING_LIMIT:
                raise AuthError('지금은 새 가입 신청을 받을 수 없습니다. 운영자에게 알려 주세요.')
            row = db.execute('INSERT INTO bene_fit_member.member DEFAULT VALUES RETURNING id,stat_cd').fetchone()
            db.execute("""INSERT INTO bene_fit_member.member_credential(member_id,provider_cd,subj_hash)
                VALUES (%s,'kakao',%s)""", (row[0], subject))
        member, status = row
        if status != 'active':
            return status, str(member), None
        token = secrets.token_urlsafe(32)
        db.execute("""INSERT INTO bene_fit_member.member_session(member_id,token_hash,expire_dttm)
            VALUES (%s,%s,now()+make_interval(secs=>%s))""", (member, digest(token), SESSION_SECONDS))
    return status, str(member), token


def session(db, token):
    """The signed-in member id, or None. Idle and expired sessions and inactive members do not count."""
    if not token or len(token) > 200:
        return None
    row = db.execute("""UPDATE bene_fit_member.member_session s SET last_seen_dttm=now()
        FROM bene_fit_member.member m WHERE m.id=s.member_id AND m.stat_cd='active' AND s.token_hash=%s
        AND s.expire_dttm>now() AND s.last_seen_dttm>now()-make_interval(secs=>%s) RETURNING m.id""",
        (digest(token), IDLE_SECONDS)).fetchone()
    return str(row[0]) if row else None


def sign_out(db, token):
    db.execute('DELETE FROM bene_fit_member.member_session WHERE token_hash=%s', (digest(token),))


def delete_member(db, member):
    with db.transaction():
        db.execute('DELETE FROM bene_fit_member.member_session WHERE member_id=%s', (member,))
        db.execute('DELETE FROM bene_fit_member.member_credential WHERE member_id=%s', (member,))
        return db.execute('DELETE FROM bene_fit_member.member WHERE id=%s', (member,)).rowcount


def set_status(db, member, status):
    with db.transaction():
        changed = db.execute('UPDATE bene_fit_member.member SET stat_cd=%s WHERE id=%s', (status, member)).rowcount
        if status != 'active':
            db.execute('DELETE FROM bene_fit_member.member_session WHERE member_id=%s', (member,))
        return changed


class Limiter:
    """In-memory attempts per client address. Resets when the server restarts."""
    def __init__(self, limit=10, seconds=60, clock=time.monotonic):
        self.limit, self.seconds, self.clock = limit, seconds, clock
        self.seen, self.lock = {}, threading.Lock()

    def allow(self, key):
        with self.lock:
            now = self.clock()
            self.seen = {k:recent for k, v in self.seen.items() if (recent := [t for t in v if now-t < self.seconds])}
            attempts = self.seen.setdefault(key, [])
            if len(attempts) >= self.limit:
                return False
            attempts.append(now)
            return True


def initialize(path=SETTINGS):
    # Exclusive creation: an existing key must never be replaced, or every stored sign-in stops matching.
    with path.open('x', encoding='utf-8', newline='\n') as stream:
        stream.write('# Sign-in settings. Keep this file out of Git and back it up separately.\n'
                     'KAKAO_REST_API_KEY=\nKAKAO_CLIENT_SECRET=\n'
                     'KAKAO_REDIRECT_URI=http://127.0.0.1:8765/auth/kakao/callback\n'
                     f'AUTH_SECRET_KEY={secrets.token_hex(32)}\n')


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('command', choices=('init', 'list', 'approve', 'block', 'delete'))
    parser.add_argument('member', nargs='?', type=int, help='Member number')
    parser.add_argument('--database', help='Use another database, for example a restored rehearsal copy')
    args = parser.parse_args()
    if args.command == 'init':
        if SETTINGS.exists():
            parser.error('.env.auth already exists; it is not overwritten')
        initialize()
        print('Created .env.auth. Fill in the Kakao values; the secret key is already set.')
        return
    if (args.command == 'list') != (args.member is None):
        parser.error('approve, block and delete need a member ID; list takes none')
    database = args.database or (load() or {}).get('AUTH_DATABASE')
    with connect(database=database) as db:
        if args.command == 'list':
            for member, status, joined in db.execute(
                    'SELECT id,stat_cd,rgst_dttm FROM bene_fit_member.member ORDER BY rgst_dttm'):
                print(member, status, joined.isoformat())
            return
        if args.command == 'delete':
            changed = delete_member(db, args.member)
        else:
            changed = set_status(db, args.member, 'active' if args.command == 'approve' else 'blocked')
        if not changed:
            parser.error('No such member')
        print('Done')


if __name__ == '__main__':
    main()
