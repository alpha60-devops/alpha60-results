#!/usr/bin/env python3
"""Pin collection manifests once their public GitHub Pages files match their Git release."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import re
import time
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

UI_FILES = ('annual-results-graph.css', 'collection-results.css', 'izzi-weekly-graph-hover.js')


def download(url):
    headers = {'User-Agent': 'alpha60-collection-release-check'}
    if url.startswith('https://api.github.com/') and os.getenv('GITHUB_TOKEN'):
        headers['Authorization'] = 'Bearer ' + os.environ['GITHUB_TOKEN']
    for attempt in range(3):
        try:
            with urlopen(Request(url, headers=headers), timeout=40) as response:
                return response.read()
        except (HTTPError, URLError, TimeoutError) as error:
            if attempt == 2 or isinstance(error, HTTPError) and error.code not in (429, 500, 502, 503, 504):
                raise
            time.sleep(2 ** attempt)


def release_entry(source, revision, raw):
    manifest = json.loads(raw)
    slug, repo = source['id'], source['repository']
    subpath = source.get('path', '')
    if subpath and subpath != 'collections/' + slug:
        raise ValueError(f'Invalid collection subdirectory for {repo}')
    prefix = subpath + '/' if subpath else ''
    home = f'https://alpha60-devops.github.io/{repo}/{prefix}'
    if (manifest.get('schema') != 'alpha60-collection-results/1' or manifest['id'] != slug
            or manifest['homepage'] != home or manifest['repository'] != 'alpha60-devops/' + repo
            or not re.fullmatch(r'\d{4}-\d\d-\d\d', manifest['release'])
            or not re.fullmatch(r'[0-9a-f]{40}', revision)):
        raise ValueError(f'Invalid release identity for {repo}')
    samples = manifest['samples']
    if not samples or manifest['sample_count'] != len({s['sample'] for s in samples}) or len(samples) != manifest['sample_count']:
        raise ValueError(f'Invalid sample roster for {repo}')
    signed = hashlib.sha256(raw).hexdigest()
    fields = ('id','title','scope','homepage','start','end','sample_count','weekly_observations','study','release')
    result = {k: manifest[k] for k in fields}
    result.update(repository='alpha60-devops/' + repo, revision=revision, manifest_sha256=signed,
                  ui_files={name: manifest['files'][name] for name in UI_FILES},
                  manifest_url=f'https://raw.githubusercontent.com/alpha60-devops/{repo}/{revision}/{prefix}collection-manifest.json',
                  members=[{k:s[k] for k in ('sample','annual_key','audit_url','start','end')} for s in samples])
    return result


def published(source, previous):
    repo = source['repository']
    if not re.fullmatch(r'alpha60-[a-z0-9-]+', repo):
        raise ValueError('Invalid repository slug')
    api = 'https://api.github.com/repos/alpha60-devops/' + repo
    metadata = json.loads(download(api))
    if metadata['visibility'] != 'public' or not metadata['has_pages']:
        raise ValueError(f'{repo} is not publicly published')
    revision = json.loads(download(api+'/commits/'+metadata['default_branch']))['sha']
    path = source.get('path', '')
    if path and path != 'collections/' + source['id']:
        raise ValueError(f'Invalid collection subdirectory for {repo}')
    prefix = path + '/' if path else ''
    raw = download(f'https://raw.githubusercontent.com/alpha60-devops/{repo}/{revision}/{prefix}collection-manifest.json')
    entry = release_entry(source, revision, raw)
    home = entry['homepage']
    if download(home+'collection-manifest.json') != raw:
        raise ValueError(f'{repo} is awaiting its Pages deployment')
    release = 'releases/' + entry['release'] + '/'
    if download(home+release+'manifest.json') != raw:
        raise ValueError(f'{repo} dated manifest differs')
    def check_file(item):
        name, expected = item
        if not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9._-]*', name):
            raise ValueError(f'Invalid release file name for {repo}')
        if hashlib.sha256(download(home+release+name)).hexdigest() != expected:
            raise ValueError(f'{repo} published checksum differs for {name}')

    files = json.loads(raw)['files']
    if not {'roster.csv', 'weekly.csv', 'featured-weekly.svg', 'countries.csv'} <= files.keys():
        raise ValueError(f'{repo} lacks the required release files')
    with ThreadPoolExecutor(max_workers=6) as workers:
        list(workers.map(check_file, files.items()))
    if previous and previous['repository'] == entry['repository']:
        if previous['manifest_sha256'] == entry['manifest_sha256']:
            entry.update(revision=previous['revision'], manifest_url=previous['manifest_url'])
            return entry
        if previous['release'] >= entry['release']:
            raise ValueError(f'{repo} needs a new dated release for changed results')
    return entry


def pin_ui_versions(site, entries):
    versions = {}
    for path in sorted((site / 'resources/collection-ui').glob('*/manifest.json')):
        files = json.loads(path.read_bytes())['files']
        for name in UI_FILES:
            if hashlib.sha256((path.parent/name).read_bytes()).hexdigest() != files[name]:
                raise ValueError(f'Shared UI checksum differs for {path.parent.name}/{name}')
        versions[path.parent.name] = {name: files[name] for name in UI_FILES}
    for entry in entries:
        version = next((v for v, hashes in versions.items() if hashes == entry['ui_files']), None)
        if not version:
            raise ValueError(f"{entry['title']} requires an independently published chart UI version")
        entry['ui_version'] = version


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--site',type=Path,required=True)
    args=parser.parse_args()
    source_path=args.site/'_data/collection_sources.json'
    lock=args.site/'_data/collection_releases.json'
    sources=json.loads(source_path.read_bytes())
    if len({s['id'] for s in sources}) != len(sources):
        raise ValueError('Duplicate collection in registry')
    prior={c['id']:c for c in json.loads(lock.read_bytes())['collections']} if lock.exists() else {}
    entries=[published(s,prior.get(s['id'])) for s in sources]
    pin_ui_versions(args.site, entries)
    output=json.dumps({'schema':'alpha60-collection-directory/1','collections':entries},indent=2,ensure_ascii=False)+'\n'
    tmp=lock.with_suffix('.tmp')
    tmp.write_text(output)
    tmp.replace(lock)
    for entry in entries:
        print(entry['title'],entry['release'],entry['revision'])


if __name__=='__main__':
    main()
