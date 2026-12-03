#!/usr/bin/env python3
"""Regenerate the package list and the javadoc pages of the vk2gpz Maven repository.

Run from anywhere: python3 tools/update_site.py
- unpacks each version's *-javadoc.jar into javadoc/<artifact>/<version>/
- writes javadoc/<artifact>/index.html (redirects to the latest version) and javadoc/index.html
- rewrites the package table between the <!-- packages:start --> and <!-- packages:end --> markers
  in README.md and index.html

Only the standard library is used. GitHub Actions runs this on every push (.github/workflows/update-site.yml).
"""
import html
import pathlib
import re
import shutil
import xml.etree.ElementTree as ET
import zipfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
SITE = 'https://repo.vk2gpz.com'
JAVADOC = ROOT / 'javadoc'
START, END = '<!-- packages:start -->', '<!-- packages:end -->'


def text(el, path):
    found = el.find(path)
    return found.text.strip() if found is not None and found.text else ''


def pom_description(pom):
    try:
        root = ET.parse(pom).getroot()
    except (ET.ParseError, OSError):
        return ''
    ns = {'m': 'http://maven.apache.org/POM/4.0.0'}
    return ' '.join((root.findtext('m:description', '', ns) or '').split())


def version_key(v):
    return [(0, int(p), '') if p.isdigit() else (1, 0, p) for p in re.split(r'[.\-]', v)]


def scan():
    """One entry per artifact: group, artifact, repo (releases/snapshots), versions, latest, description."""
    packages = []
    for repo in ('releases', 'snapshots'):
        base = ROOT / repo
        if not base.is_dir():
            continue
        for meta in sorted(base.rglob('maven-metadata.xml')):
            root = ET.parse(meta).getroot()
            group, artifact = text(root, 'groupId'), text(root, 'artifactId')
            if not artifact or root.find('versioning/versions') is None:
                continue  # a per-version snapshot metadata file
            versions = sorted({v.text.strip() for v in root.iterfind('versioning/versions/version')
                               if (meta.parent / v.text.strip()).is_dir()}, key=version_key)
            if not versions:
                continue
            latest = text(root, 'versioning/release') or versions[-1]
            if latest not in versions:
                latest = versions[-1]
            vdir = meta.parent / latest
            poms = sorted(vdir.glob(f'{artifact}-*.pom'))
            packages.append(dict(group=group, artifact=artifact, repo=repo, dir=meta.parent,
                                 versions=versions, latest=latest,
                                 description=pom_description(poms[-1]) if poms else ''))
    return sorted(packages, key=lambda p: (p['repo'] != 'releases', p['artifact']))


def javadoc_jar(pkg, version):
    jars = sorted((pkg['dir'] / version).glob(f"{pkg['artifact']}-*-javadoc.jar"))
    return jars[-1] if jars else None  # for snapshots: the newest timestamped build


def unpack(jar, dest):
    tmp = dest.with_name(dest.name + '.tmp')
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True)
    with zipfile.ZipFile(jar) as z:
        for info in z.infolist():
            target = (tmp / info.filename).resolve()
            if not target.is_relative_to(tmp.resolve()) or info.filename.startswith('META-INF/'):
                continue
            if info.is_dir():
                target.mkdir(parents=True, exist_ok=True)
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(z.read(info))
    shutil.rmtree(dest, ignore_errors=True)
    tmp.rename(dest)


def redirect(path, url):
    path.write_text(f'<!doctype html><meta charset="utf-8"><title>Redirecting</title>'
                    f'<meta http-equiv="refresh" content="0; url={url}"><link rel="canonical" href="{url}">'
                    f'<a href="{url}">{url}</a>\n')


def build_javadoc(packages):
    """Unpacks javadoc jars; returns {artifact: [versions with javadoc]}. Releases are unpacked once,
    snapshots every run. Folders of versions that no longer exist are removed."""
    available = {}
    keep = set()
    for pkg in packages:
        a = pkg['artifact']
        for v in pkg['versions']:
            jar = javadoc_jar(pkg, v)
            if not jar:
                continue
            dest = JAVADOC / a / v
            stamp = dest / '.source-jar'
            if not (dest.is_dir() and stamp.exists() and stamp.read_text() == jar.name):
                unpack(jar, dest)
                stamp.write_text(jar.name)
            available.setdefault(a, []).append(v)
            keep.add(dest)
        if a in available:
            v = pkg['latest'] if pkg['latest'] in available[a] else available[a][-1]
            redirect(JAVADOC / a / 'index.html', f'{v}/index.html')
    if JAVADOC.is_dir():  # drop javadoc of versions or artifacts no longer in the repo
        for d in JAVADOC.iterdir():
            if d.is_dir() and d.name not in available:
                shutil.rmtree(d)
            elif d.is_dir():
                for v in d.iterdir():
                    if v.is_dir() and v not in keep:
                        shutil.rmtree(v)
    return available


def markdown_table(packages, docs):
    rows = ['| Package | Latest | Description | Javadoc | All versions |', '|---|---|---|---|---|']
    for p in packages:
        a = p['artifact']
        coord = f"`{p['group']}:{a}:{p['latest']}`"
        jd = f'[latest]({SITE}/javadoc/{a}/)' if a in docs else '—'
        allv = ', '.join(f'[{v}]({SITE}/javadoc/{a}/{v}/)' if v in docs.get(a, []) else v
                         for v in reversed(p['versions']))
        desc = p['description'].replace('|', '\\|')
        latest = p['latest'] + (' (snapshot)' if p['repo'] == 'snapshots' else '')
        rows.append(f'| **{a}**<br>{coord} | {latest} | {desc} | {jd} | {allv} |')
    return '\n'.join(rows)


def html_table(packages, docs, prefix):
    e = html.escape
    rows = ['<table>', '<tr><th>Package</th><th>Latest</th><th>Description</th><th>Javadoc</th></tr>']
    for p in packages:
        a = p['artifact']
        versions = ' '.join(f'<a href="{prefix}{e(a)}/{e(v)}/">{e(v)}</a>' if v in docs.get(a, []) else e(v)
                            for v in reversed(p['versions']))
        rows.append(f"<tr><td><b>{e(a)}</b><br><code>{e(p['group'])}:{e(a)}:{e(p['latest'])}</code></td>"
                    f"<td>{e(p['latest'])}{' (snapshot)' if p['repo'] == 'snapshots' else ''}</td>"
                    f"<td>{e(p['description'])}</td><td>{versions or '—'}</td></tr>")
    rows.append('</table>')
    return '\n'.join(rows)


def replace_between(path, content):
    s = path.read_text()
    if START not in s or END not in s:
        raise SystemExit(f'{path.name}: missing {START} / {END} markers')
    head, rest = s.split(START, 1)
    tail = rest.split(END, 1)[1]
    new = f'{head}{START}\n{content}\n{END}{tail}'
    if new != s:
        path.write_text(new)


STYLE = ('body{font:16px/1.5 system-ui,sans-serif;max-width:64rem;margin:3rem auto;padding:0 1rem}'
         'code{background:#8881;padding:.1em .3em;border-radius:4px;font-size:.85em}'
         'table{border-collapse:collapse;width:100%}th,td{border-bottom:1px solid #8884;padding:.4em;'
         'text-align:left;vertical-align:top}')


def main():
    packages = scan()
    JAVADOC.mkdir(exist_ok=True)
    docs = build_javadoc(packages)
    (JAVADOC / 'index.html').write_text(
        '<!doctype html>\n<html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">\n'
        f'<title>Javadoc · vk2gpz Maven repository</title>\n<style>{STYLE}</style>\n</head><body>\n'
        '<h1>Javadoc</h1>\n<p><a href="../">← vk2gpz Maven repository</a></p>\n'
        f'{html_table(packages, docs, "")}\n</body></html>\n')
    replace_between(ROOT / 'README.md', markdown_table(packages, docs))
    replace_between(ROOT / 'index.html', html_table(packages, docs, 'javadoc/'))
    print(f'{len(packages)} packages, javadoc for {sum(map(len, docs.values()))} versions')


if __name__ == '__main__':
    main()
