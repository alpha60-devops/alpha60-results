#!/usr/bin/env python3
"""Build the main site's media-object search from committed annual audit pages.

Example:
  python3 scripts/build-results-search.py --source-root /home/bkoz/src \
    --year-site 2026=/path/to/alpha60-results-2026 --site /path/to/alpha60-results

Run after committing annual publication changes, before publishing the main
site. Each catalog records the exact annual revisions. No Git/network mutation.
"""
import argparse
import hashlib
import html
import json
from pathlib import Path
import re
import shutil
import subprocess


def git(repo, *args):
    return subprocess.check_output(['git', '-C', str(repo), *args])


def audit_record(text, year, path):
    fields = {}
    for label in ('Media object', 'Collection key', 'Sample dates'):
        values = re.findall(r'^\| ' + label + r' \| (.*?) \|$', text, re.M)
        if len(values) != 1:
            raise ValueError(f'{path}: expected exactly one {label} row')
        fields[label] = values[0]
    key = fields['Collection key'].strip('`')
    if not re.fullmatch(r'[a-z0-9][a-z0-9._-]*', key):
        raise ValueError(f'{path}: invalid collection key {key!r}')
    if Path(path).name != f'{key}-sample-cache-audit.md':
        raise ValueError(f'{path}: collection key differs from filename')
    window = re.fullmatch(r'(\d{4}-\d{2}-\d{2})-to-(\d{4}-\d{2}-\d{2})', fields['Sample dates'])
    if not window:
        raise ValueError(f'{path}: invalid sample dates')
    return {'title': fields['Media object'], 'key': key, 'year': year,
            'sample_start': window[1], 'sample_end': window[2],
            'url': f'https://alpha60-devops.github.io/alpha60-results-{year}/{path[:-3]}.html'}


def annual_records(repo, year, ref='main'):
    revision = git(repo, 'rev-parse', '--verify', ref + '^{commit}').decode().strip()
    paths = sorted(p for p in git(repo, 'ls-tree', '-r', '--name-only', revision,
                                'docs/itemized').decode().splitlines()
                   if p.endswith('-sample-cache-audit.md'))
    if not paths:
        raise ValueError(f'{repo}: no audit pages at {revision}')
    requests = ''.join(f'{revision}:{p}\n' for p in paths).encode()
    blobs = subprocess.check_output(['git', '-C', str(repo), 'cat-file', '--batch'], input=requests)
    position = 0
    records = []
    source_hash = hashlib.sha256()
    for path in paths:
        end = blobs.index(b'\n', position)
        oid, kind, length = blobs[position:end].split()
        if kind != b'blob':
            raise ValueError(f'{repo}: {path} is not a blob')
        position = end + 1
        content = blobs[position:position + int(length)]
        position += int(length) + 1
        source_hash.update(path.encode() + b'\0' + content + b'\0')
        records.append(audit_record(content.decode(), year, path))
    return records, {'repository': f'alpha60-devops/alpha60-results-{year}',
                     'revision': revision, 'audit_pages': len(records),
                     'audit_content_sha256': source_hash.hexdigest()}


def search_page(records, collections=()):
    lines = ['---', 'layout: default', 'title: "Search media objects"',
             'description: "Find media-object sample cache audits across annual Alpha60 results."',
             '---', '', '[Swarm Results](../index.html)', '', '# Search media objects', '',
             'Search by title or collection key. For example, **world cup** or **kung fu soccer**.', '',
             '{::nomarkdown}',
             '<link rel="stylesheet" href="../resources/media-object-search.css">',
             '<section class="media-search" aria-label="Media-object search">',
             '<form id="media-search-form" role="search" hidden>',
             '<label for="media-search-query">Media object name</label>',
             '<div class="media-search-controls">',
             '<input id="media-search-query" type="search" name="q" autocomplete="off" placeholder="e.g. world cup" aria-controls="media-search-results" aria-describedby="media-search-status">',
             '<button type="submit">Search</button>', '</div>']
    if collections:
        lines += ['<label for="media-search-collection">Collection</label>',
                  '<select name="collection" id="media-search-collection"><option value="">All collections</option>']
        for collection in collections:
            lines.append(f'<option value="{html.escape(collection["id"], quote=True)}">{html.escape(collection["title"])}</option>')
        lines += ['</select>']
    lines += ['</form>',
             '<p id="media-search-status" role="status" aria-live="polite">Browse all available audits below.</p>',
             '<ul id="media-search-results" class="media-search-results" hidden></ul>',
             '<button id="media-search-more" type="button" hidden>Show more results</button>',
             '<div id="media-search-fallback">',
             '<p>Browse by year. Each link opens the sample cache audit for that media object.</p>']
    if collections:
        lines += ['<p>Historical windows and their data downloads appear in the collection rosters. ' +
                  ' · '.join(f'<a href="{html.escape(c["homepage"], quote=True)}">{html.escape(c["title"])}</a>'
                             for c in collections) + '</p>']
    for year in sorted({r['year'] for r in records}, reverse=True):
        rows = [r for r in records if r['year'] == year]
        lines += [f'<details open><summary>{year} — {len(rows)} audits</summary>', '<ul>']
        for row in rows:
            lines.append(f'<li><a href="{html.escape(row["url"], quote=True)}">'
                         f'{html.escape(row["title"])} — {html.escape(row["key"])}</a></li>')
        lines += ['</ul>', '</details>']
    lines += ['</div>', '</section>',
              '<script defer src="../resources/media-object-search.js" data-catalog="../resources/media-object-search.json"></script>',
              '{:/}', '']
    return '\n'.join(lines)


def join_collections(site, records):
    lock = site / '_data/collection_releases.json'
    if not lock.exists():
        return []
    collections = json.loads(lock.read_bytes())['collections']
    audits = {r['url']: r for r in records}
    for collection in collections:
        for member in collection['members']:
            if not member['audit_url']:
                continue
            record = audits.get(member['audit_url'])
            if not record or (record['key'], record['sample_start'], record['sample_end']) != (
                    member['annual_key'], member['start'], member['end']):
                raise ValueError(f'{collection["id"]}: refresh the membership for {member["sample"]}')
            memberships = record.setdefault('collections', [])
            if collection['id'] not in memberships:
                memberships.append(collection['id'])
    return [{k: c[k] for k in ('id', 'title', 'homepage')} for c in collections]


def build(source_root, site, overrides, years):
    records, sources = [], []
    for year in years:
        repo = overrides.get(year, source_root / f'alpha60-results-{year}')
        rows, source = annual_records(repo, year)
        records.extend(rows)
        sources.append(source)
    records.sort(key=lambda r: (r['title'].casefold(), r['key'], -r['year']))
    urls = [r['url'] for r in records]
    if len(set(urls)) != len(urls):
        raise ValueError('duplicate audit URLs')
    collections = join_collections(site, records)
    catalog = {'schema': 'alpha60-media-object-search/1', 'sources': sources,
               'audit_pages': len(records), 'distinct_keys': len({r['key'] for r in records}),
               'records': records}
    if collections:
        catalog['collections'] = collections
    resources = site / 'resources'
    resources.mkdir(parents=True, exist_ok=True)
    (site / 'docs').mkdir(parents=True, exist_ok=True)
    (resources / 'media-object-search.json').write_text(json.dumps(catalog, ensure_ascii=False, indent=2) + '\n')
    if collections:
        backlinks = {'collections': {c['id']: {'title': c['title'], 'url': c['homepage']} for c in collections},
                     'audits': {r['url']: r['collections'] for r in records if r.get('collections')}}
        (resources / 'collection-audits.json').write_text(json.dumps(backlinks, ensure_ascii=False, indent=2) + '\n')
        shutil.copyfile(Path(__file__).with_name('collection-audit-links.js'), resources / 'collection-audit-links.js')
    (site / 'docs/media-object-search.md').write_text(search_page(records, collections))
    for name in ['media-object-search.js', 'media-object-search.css']:
        shutil.copyfile(Path(__file__).with_name(name), resources / name)
    index = site / 'index.md'
    text = index.read_text()
    link = '- [Search media objects](docs/media-object-search.html)'
    text = re.sub(re.escape(link) + r'\n\n?', '', text)
    marker = '## Results, Commentary\n'
    if text.count(marker) != 1:
        raise ValueError('main index must have one Results, Commentary section')
    index.write_text(text.replace(marker, marker + link + '\n\n'))
    return catalog


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root', type=Path, required=True)
    parser.add_argument('--site', type=Path, required=True)
    parser.add_argument('--year-site', action='append', default=[], metavar='YEAR=PATH')
    parser.add_argument('--years', default=','.join(map(str, range(2017, 2027))))
    args = parser.parse_args()
    overrides = {int(v.split('=', 1)[0]): Path(v.split('=', 1)[1]) for v in args.year_site}
    catalog = build(args.source_root, args.site, overrides, [int(y) for y in args.years.split(',')])
    print(json.dumps({k:v for k,v in catalog.items() if k != 'records'}, indent=2))


if __name__ == '__main__':
    main()
