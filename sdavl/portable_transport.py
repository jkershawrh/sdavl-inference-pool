# Bounded HTTP transport adapted from Fabric proxy_inference.py at 5c2232a.
# Kept locally so this repository has no producer runtime dependency.
"""Optional, explicitly configured OpenAI-compatible proxy comparison adapter."""
import json
import os
import re
import stat
import time
import urllib.error
import urllib.parse
import urllib.request


class ProxyIdentityChanged(ValueError):
    """The catalog or reported response identity no longer matches the plan."""


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ValueError('Proxy inference redirects are forbidden')


def validate_profile(profile):
    fields = {'id', 'api_base', 'model', 'system_fingerprint', 'max_tokens', 'timeout_seconds'}
    if not isinstance(profile, dict) or set(profile) != fields:
        raise ValueError('Invalid proxy profile fields')
    for key in ('id', 'model', 'system_fingerprint', 'api_base'):
        value = profile[key]
        if not isinstance(value, str) or not value or value != value.strip() or len(value) > 512:
            raise ValueError('Invalid proxy profile identifier')
    url = urllib.parse.urlsplit(profile['api_base'])
    if (url.scheme != 'https' or not url.hostname or url.username is not None
            or url.password is not None or url.port not in (None, 443)
            or url.path != '/v1' or url.query or url.fragment
            or '?' in profile['api_base'] or '#' in profile['api_base']
            or any(c.isspace() or ord(c) < 32 for c in profile['api_base'])):
        raise ValueError('Invalid HTTPS proxy base')
    if (type(profile['max_tokens']) is not int or not 1 <= profile['max_tokens'] <= 128
            or type(profile['timeout_seconds']) is not int
            or not 1 <= profile['timeout_seconds'] <= 30):
        raise ValueError('Invalid bounded proxy budget')


def credentials(profile):
    validate_profile(profile)
    if os.environ.get('WORKFLOW_API_BASE') != profile['api_base']:
        raise ValueError('Proxy destination does not match runtime configuration')
    path = os.environ.get('WORKFLOW_KEY_FILE')
    if not path:
        raise ValueError('Private proxy credential file required')
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, 'rb') as stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
                raise ValueError('Proxy credential must be an owner-private regular file')
            raw = stream.read(1025)
    except OSError:
        raise ValueError('Cannot read private proxy credential file') from None
    if len(raw) > 1024:
        raise ValueError('Invalid proxy credential format')
    try:
        key = raw.decode('ascii').strip()
    except UnicodeDecodeError:
        raise ValueError('Invalid proxy credential format') from None
    if not re.fullmatch(r'[A-Za-z0-9_.-]{1,512}', key):
        raise ValueError('Invalid proxy credential format')
    return key


def request(profile, path, body=None):
    if path not in {'/models', '/chat/completions'} or ((path == '/chat/completions') != (body is not None)):
        raise ValueError('Unsupported proxy endpoint or method')
    key = credentials(profile)
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    req = urllib.request.Request(profile['api_base'] + path,
        data=json.dumps(body).encode() if body is not None else None,
        headers={'Content-Type': 'application/json', 'Authorization': 'Bearer ' + key})
    try:
        with opener.open(req, timeout=profile['timeout_seconds']) as response:
            payload = response.read(2_000_001)
    except urllib.error.HTTPError as error:
        raise ValueError('Proxy HTTP status ' + str(error.code)) from None
    except urllib.error.URLError:
        raise ValueError('Proxy transport failed') from None
    if len(payload) > 2_000_000:
        raise ValueError('Response exceeds proxy limit')
    result = json.loads(payload)
    if not isinstance(result, dict):
        raise ValueError('Invalid proxy response object')
    return result

