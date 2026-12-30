"""Builds "ReDrafted Setup.exe", the one file to send to people. Run: python share/build.py
It packs the app, the Python it runs on and its libraries. It never packs a key, a memory or a log, and it stops if it finds private words.
Words of your own that must never be in it go in share/private-words.txt, one on each line. Git ignores that file."""
import json, os, py_compile, re, shutil, subprocess, sys, sysconfig, tempfile, zipfile
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT, PY = os.path.dirname(HERE), sys.base_prefix
with open(os.path.join(ROOT, 'update.py'), encoding='utf-8') as f:
    VERSION = re.search(r"^VERSION = '([\d.]+)'", f.read(), re.M)[1]
SITE, NAME = sysconfig.get_paths()['purelib'], 'ReDrafted'
CSC = r'C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe'
APP = ['app.py', 'checks.py', 'engine.py', 'fill.py', 'keyfile.py', 'mail.py', 'prompts.py', 'rewrites.py', 'translate.py', 'uia.py', 'update.py', 'win.py', 'words.py', 'ui']
LIBS = ['webview', 'clr_loader', 'pythonnet', 'cffi', 'pycparser', 'proxy_tools', 'clr.py', 'bottle.py', 'typing_extensions.py', '_cffi_backend.cp312-win_amd64.pyd']
PYD = ['_asyncio', '_bz2', '_ctypes', '_decimal', '_elementtree', '_hashlib', '_lzma', '_multiprocessing', '_overlapped', '_queue', '_socket', '_ssl', '_uuid', '_wmi', '_zoneinfo', 'pyexpat', 'select', 'unicodedata']
DLL = ['libcrypto-3.dll', 'libssl-3.dll', 'libffi-8.dll']
NO_LIB = {'site-packages', 'test', 'tests', 'idlelib', 'tkinter', 'turtledemo', 'ensurepip', 'lib2to3', '__pycache__', 'sqlite3', 'venv', 'turtle.py', 'pydoc_data', 'curses', 'dbm'}
SKIP = shutil.ignore_patterns('__pycache__', '*.pdb', '*.xml', '*.jar', '_pyinstaller', 'android*', 'cocoa*', 'gtk*', 'qt*', 'cef*')


def licences():
    out = [f'{NAME} {VERSION}\n\nIt includes the software and fonts below. Each keeps its own licence.\n']
    for title, path in [(NAME, os.path.join(ROOT, 'LICENSE')), ('Python', os.path.join(PY, 'LICENSE.txt'))] + [(d.split('.dist')[0], os.path.join(SITE, d, 'licenses', 'LICENSE')) for d in sorted(os.listdir(SITE))
                        if re.match(r'(?:pywebview|pythonnet|clr_loader|cffi|pycparser|bottle|typing_extensions)-[\d.]+\.dist-info$', d)]:
        with open(path, encoding='utf-8') as f:
            out.append(f'\n{"=" * 78}\n{title}\n{"=" * 78}\n{f.read().strip()}\n')
    with open(os.path.join(HERE, 'other-licences.txt'), encoding='utf-8') as f:
        out.append('\n' + f.read())
    return ''.join(out)


def stage(to):
    app, py = os.path.join(to, 'app'), os.path.join(to, 'python')
    os.makedirs(app), os.makedirs(os.path.join(py, 'lib'))
    for n in APP:
        src = os.path.join(ROOT, n)
        shutil.copytree(src, os.path.join(app, n), ignore=SKIP) if os.path.isdir(src) else shutil.copy(src, app)
    shutil.copy(os.path.join(PY, 'pythonw.exe'), os.path.join(py, NAME + '.exe'))    # still signed by the Python Software Foundation
    for n in ['python3.dll', 'python312.dll', 'vcruntime140.dll', 'vcruntime140_1.dll'] + [os.path.join('DLLs', x) for x in DLL + [p + '.pyd' for p in PYD]]:
        shutil.copy(os.path.join(PY, n), py)
    for n in LIBS:
        src = os.path.join(SITE, n)
        shutil.copytree(src, os.path.join(py, 'lib', n), ignore=SKIP) if os.path.isdir(src) else shutil.copy(src, os.path.join(py, 'lib'))
    with zipfile.ZipFile(os.path.join(py, 'python312.zip'), 'w', zipfile.ZIP_DEFLATED) as z, tempfile.TemporaryDirectory() as tmp:
        for folder, dirs, files in os.walk(os.path.join(PY, 'Lib')):
            dirs[:] = [d for d in dirs if d not in NO_LIB]
            for f in files:
                if f.endswith('.py') and f not in NO_LIB:
                    name = os.path.relpath(os.path.join(folder, f), os.path.join(PY, 'Lib')).replace('\\', '/')
                    z.write(py_compile.compile(os.path.join(folder, f), os.path.join(tmp, 'x.pyc'), dfile=name, doraise=True), name + 'c')
    with open(os.path.join(py, 'python312._pth'), 'w') as f:        # only what is in this folder: a Python on the PC is neither needed nor touched
        f.write('python312.zip\n.\nlib\n..\\app\n')
    with open(os.path.join(to, 'licences.txt'), 'w', encoding='utf-8') as f:
        f.write(licences())


def starts(folder, tmp):
    """Load everything with the packed Python. A library that is missing, or taken from this PC, stops the build here and not on someone's desk."""
    test, report = os.path.join(tmp, 'try.py'), os.path.join(tmp, 'try.txt')
    with open(test, 'w') as f:
        f.write("import sys, traceback\nout = 'ok'\ntry:\n    import app, ssl, webview.platforms.winforms\n    ssl.create_default_context()\n"
                "    far = [m.__file__ for m in list(sys.modules.values()) if ':' in (getattr(m, '__file__', None) or '') and m.__name__ != '__main__' and not m.__file__.lower().startswith((sys.argv[2].lower(), 'c:\\\\windows\\\\'))]\n"
                "    out = 'taken from this PC: ' + str(far) if far else 'ok'\nexcept BaseException:\n    out = traceback.format_exc()\nopen(sys.argv[1], 'w').write(out)\n")
    subprocess.run([os.path.join(folder, 'python', NAME + '.exe'), '-B', test, report, folder], env={**os.environ, 'REWRITE_STATE': tmp}, timeout=60)
    with open(report) as f:
        return f.read()


def private(folder):
    """Anything of the owner in the files. The app's own files are also checked for every name in the memory."""
    sys.path.insert(0, ROOT)
    import engine
    memory = engine.Memory(os.path.join(ROOT, 'memory.json')) if os.path.exists(os.path.join(ROOT, 'memory.json')) else None
    gemini = engine.Gemini()
    try:
        gemini.load_keys()
    except engine.NoKey:
        pass
    always = {*gemini.keys, 'Users\\' + os.environ['USERNAME'], 'Users/' + os.environ['USERNAME']}
    if os.path.exists(os.path.join(HERE, 'private-words.txt')):
        with open(os.path.join(HERE, 'private-words.txt'), encoding='utf-8') as f:
            always |= {w.strip() for w in f if w.strip()}
    names = (set(memory.names()) if memory else set()) - {'Mosallamy'}      # the maker's name is part of the app
    found = []
    for base, _, files in os.walk(folder):
        for f in files:
            with open(os.path.join(base, f), 'rb') as h:
                data = h.read()
            own = os.sep + 'app' + os.sep in base + os.sep
            for word in always | (names if own else set()):
                if any(re.search(rb'(?<![A-Za-z])' + re.escape(word.encode(c)) + rb'(?![a-z])', data) for c in ('utf-8', 'utf-16-le')):
                    found.append((os.path.relpath(os.path.join(base, f), folder), 'a key' if word in gemini.keys else word))
            if f in ('mine.py', 'memory.json', 'gemini.key') or f.endswith(('.log', '.bak')):
                found.append((f, 'must not be here'))
    return found, len(names)


def with_arabic(source):
    """The setup window gets its Arabic from the table the app uses."""
    sys.path.insert(0, ROOT)
    import words
    texts = {json.loads(f'"{x}"') for x in re.findall(r'(?:\bT|new Stop)\("((?:[^"\\]|\\.)*)"', source)}
    return source.replace('/*@WORDS@*/', ', '.join('{ %s, %s }' % (json.dumps(x, ensure_ascii=False), json.dumps(words.AR[x], ensure_ascii=False)) for x in sorted(texts)))


def compile_(out, source, *more):
    r = subprocess.run([CSC, '/nologo', '/target:winexe', '/platform:x64', '/optimize+', '/codepage:65001', '/out:' + out, '/win32icon:' + os.path.join(ROOT, 'ui', 'mark.ico'), '/win32manifest:' + os.path.join(HERE, 'setup.manifest'),
                        '/r:System.dll', '/r:System.Core.dll', '/r:System.Drawing.dll', '/r:System.Windows.Forms.dll', '/r:System.IO.Compression.dll', '/r:System.IO.Compression.FileSystem.dll', *more, source], capture_output=True, text=True)
    if r.returncode:
        sys.exit(r.stdout)


def main():
    out = os.path.join(HERE, NAME + ' Setup.exe')
    with tempfile.TemporaryDirectory() as tmp:
        folder, source, payload = os.path.join(tmp, 'files'), os.path.join(tmp, 'setup.cs'), os.path.join(tmp, 'payload.zip')
        stage(folder)
        with open(os.path.join(HERE, 'setup.cs'), encoding='utf-8') as f, open(source, 'w', encoding='utf-8') as g:
            g.write(with_arabic(f.read().replace('@VERSION@', VERSION)))
        compile_(os.path.join(folder, f'Remove {NAME}.exe'), source, '/define:REMOVE')
        said = starts(folder, tmp)
        if said != 'ok':
            sys.exit('NOT BUILT, the packed app does not load:\n' + said)
        found, names = private(folder)
        if found:
            sys.exit('NOT BUILT, private words found:\n' + '\n'.join(f'  {a}: {b}' for a, b in found))
        with zipfile.ZipFile(payload, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
            for base, _, files in os.walk(folder):
                for f in files:
                    z.write(os.path.join(base, f), os.path.relpath(os.path.join(base, f), folder))
        compile_(out, source, f'/resource:{payload},payload.zip')
        size = sum(os.path.getsize(os.path.join(b, f)) for b, _, fs in os.walk(folder) for f in fs)
    print(f'{out}\nversion {VERSION}, {os.path.getsize(out) / 1e6:.1f} MB, {size / 1e6:.0f} MB installed. No private words found ({names} names checked).')


if __name__ == '__main__':
    main()
