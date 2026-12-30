"""New versions, from the project's releases on GitHub. Nothing about the user is sent, and nothing is downloaded before they press Update.
The file must be the one GitHub lists (size and SHA-256). That proves it arrived whole; who may publish one is up to the GitHub account."""
import glob, hashlib, json, os, re, shutil, subprocess, tempfile, time, urllib.request

from engine import HERE, STATE, Problem, log
from words import known, say

VERSION = '2.1'                                          # the only place it is written; share/build.py reads it here
REPO = 'mosallamyzz-pixel/ReDrafted'
PAGE = f'https://github.com/{REPO}/releases/latest'
API, FILES = f'https://api.github.com/repos/{REPO}/releases/latest', f'https://github.com/{REPO}/releases/download/'
SETUP, MOST = 'ReDrafted.Setup.exe', 200 << 20
FILE = os.path.join(STATE, 'update.json')                # later: the version that was put off, and when; went: the version being installed
REASON = os.path.join(STATE, 'setup.txt')                # what a silent setup leaves behind when it fails
FOLDER = 'ReDrafted-update-'
WAIT = 3 * 86400


def installed():
    """Only a copy the setup file put here can be updated by one."""
    return os.path.exists(os.path.join(os.path.dirname(HERE), 'Remove ReDrafted.exe'))


def newer(new, old):
    a, b = ([int(n) for n in v.split('.')] for v in (new, old))
    size = max(len(a), len(b))
    return a + [0] * (size - len(a)) > b + [0] * (size - len(b))


def bullets(body, lang='en'):
    """The list under "What is new" in the release notes, or their first line when there is none. In Arabic the one under "الجديد", when there is one."""
    head = r"[#*\s]*(?:ما )?الجديد[*:\s]*" if lang == 'ar' else r"[#*\s]*what(?: is|['’]s) new[*:\s]*"
    lines, out, inside = [l.strip() for l in (body or '').splitlines()], [], False
    for l in lines:
        item = re.match(r'[-*•]\s+(.+)', l)
        if inside and item:
            out.append(item[1])
        elif inside and l:
            break
        elif re.fullmatch(head, l, re.I):
            inside = True
    if lang == 'ar' and not out:
        return bullets(body)
    return [re.sub(r'\*\*|`', '', l)[:200] for l in (out or [l for l in lines if l][:1])[:8]]


def read(release):
    """What to offer from GitHub's answer, or None when there is nothing newer or anything about it is odd."""
    if not isinstance(release, dict) or release.get('draft') or release.get('prerelease'):
        return None
    tag = str(release.get('tag_name'))
    if not re.fullmatch(r'v\d{1,4}(\.\d{1,4}){1,3}', tag) or not newer(tag[1:], VERSION):
        return None
    for a in release.get('assets') or []:
        digest = re.fullmatch(r'sha256:([0-9a-f]{64})', str(a.get('digest')))
        if a.get('name') == SETUP and a.get('browser_download_url') == FILES + tag + '/' + SETUP and digest and isinstance(a.get('size'), int) and 0 < a['size'] <= MOST:
            return dict(version=tag[1:], notes=bullets(release.get('body')), arabic=bullets(release.get('body'), 'ar'), url=a['browser_download_url'], size=a['size'], sha=digest[1])
    return None


def latest(open_=urllib.request.urlopen):
    with open_(urllib.request.Request(API, headers={'user-agent': 'ReDrafted', 'Accept': 'application/vnd.github+json'}), timeout=20) as r:
        return read(json.loads(r.read(4 << 20)))


def download(info, tell=lambda percent: None, stop=lambda: False, open_=urllib.request.urlopen):
    """The path of the checked setup file, or None when it was stopped."""
    folder = tempfile.mkdtemp(prefix=FOLDER)
    path, sha, got, told = os.path.join(folder, SETUP), hashlib.sha256(), 0, -1
    try:
        with open_(urllib.request.Request(info['url'], headers={'user-agent': 'ReDrafted'}), timeout=30) as r, open(path, 'wb') as f:
            if not r.url.startswith('https://'):
                raise Problem(say('The download led to an unsafe address, so it was stopped.'))
            while got <= info['size'] and (part := r.read(1 << 16)):
                if stop():
                    return None
                f.write(part)
                sha.update(part)
                got += len(part)
                percent = min(100, got * 100 // info['size'])
                if percent >= told + 5 or percent == 100 != told:
                    told = percent
                    tell(percent)
    except OSError as e:
        log.info('download: %s', e)
        raise Problem(say('The download did not work. Check your connection, then try again.'))
    if got != info['size'] or sha.hexdigest() != info['sha']:
        os.remove(path)
        raise Problem(say('The file did not arrive whole, so nothing was installed. Try again.'))
    return path


def install(path, version):
    """Start the setup without its window. It closes this program, replaces it and starts it again."""
    note(went=version)
    if os.path.exists(REASON):
        os.remove(REASON)
    env = {k: v for k, v in os.environ.items() if k != 'REWRITE_TRY'}
    return subprocess.Popen([path, '/silent'], cwd=tempfile.gettempdir(), env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def reason():
    """Why the setup gave up, in its own words when they are meant for people."""
    try:
        with open(REASON, encoding='utf-8-sig') as f:
            first = f.readline().strip()
    except OSError:
        first = ''
    if first:
        log.info('setup: %s', first)
    return known(first[6:]) if first.startswith('Stop: ') else say('The setup could not finish.')


def tidy():
    for folder in glob.glob(os.path.join(tempfile.gettempdir(), FOLDER + '*')):
        shutil.rmtree(folder, ignore_errors=True)


def noted():
    try:
        with open(FILE, encoding='utf-8') as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def note(**what):
    with open(FILE + '.tmp', 'w', encoding='utf-8') as f:
        json.dump({**noted(), **what}, f)
    os.replace(FILE + '.tmp', FILE)


def put_off(version):
    later = noted().get('later')
    return isinstance(later, list) and later[:1] == [version] and 0 <= time.time() - later[1] < WAIT
