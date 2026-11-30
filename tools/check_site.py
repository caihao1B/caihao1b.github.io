#!/usr/bin/env python3
"""Validate the static portfolio without installing any dependencies."""
from __future__ import annotations
import argparse
from collections import Counter
from datetime import datetime, timezone
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import sys
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ('index.html', 'projects.html', 'ccpp.html', 'grassland-slam.html', 'ros2.html')
MODULES = ('planning', 'perception', 'decision', 'control', 'system')

class Page(HTMLParser):
    def __init__(self, content: str):
        super().__init__(convert_charrefs=True)
        self.ids: list[str] = []
        self.references: list[str] = []
        self.links: list[str] = []
        self.images: dict[str, str] = {}
        self.linked_images: dict[str, str] = {}
        self.anchor_href = ''
        self.video_count = 0
        self.scripts: list[str] = []
        self.tables = 0
        self.section_stack: list[str] = []
        self.headings: list[tuple[str, str]] = []
        self.heading_text: list[str] | None = None
        self.section_for_id: dict[str, tuple[str, ...]] = {}
        self.module_images: dict[str, list[str]] = {}
        self.feed(content)
    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        data = dict(attrs)
        if tag == 'section':
            self.section_stack.append(data.get('id') or '')
        if data.get('id'):
            self.ids.append(data['id'])
            self.section_for_id[data['id']] = tuple(self.section_stack)
        if tag == 'h2':
            self.heading_text = []
        if tag == 'table': self.tables += 1
        if tag == 'a':
            self.anchor_href = data.get('href') or ''
            self.links.append(self.anchor_href)
        if tag == 'img' and data.get('src'):
            self.images[data['src']] = (data.get('alt') or '').strip()
            for section in self.section_stack:
                self.module_images.setdefault(section, []).append(data['src'])
            if self.anchor_href: self.linked_images[data['src']] = self.anchor_href
        if tag == 'video': self.video_count += 1
        for attr in ('href', 'src', 'poster'):
            if data.get(attr): self.references.append(data[attr])
        if tag == 'script' and data.get('src'): self.scripts.append(data['src'])
    def handle_endtag(self, tag: str):
        if tag == 'a': self.anchor_href = ''
        if tag == 'section' and self.section_stack:
            self.section_stack.pop()
        if tag == 'h2' and self.heading_text is not None:
            module = next((key for key in reversed(self.section_stack) if key in MODULES), '')
            self.headings.append((module, ''.join(self.heading_text).strip()))
            self.heading_text = None
    def handle_data(self, data: str):
        if self.heading_text is not None:
            self.heading_text.append(data)

def validate() -> dict:
    checks = []
    pages: dict[Path, Page] = {}
    def page(path: Path) -> Page:
        if path not in pages: pages[path] = Page(path.read_text(encoding='utf-8'))
        return pages[path]
    def record(name, ok, details):
        checks.append(dict(name=name, passed=bool(ok), details=details))
    for filename in (*PUBLIC, 'START_HERE.html', 'farm-carrier.html'):
        path = ROOT / filename
        if not path.is_file():
            record(filename + ': exists', False, 'Missing file'); continue
        doc = page(path)
        duplicates = [key for key, n in Counter(doc.ids).items() if n > 1]
        record(filename + ': unique IDs', not duplicates, duplicates)
        failures = []
        for ref in doc.references:
            url = urlsplit(ref)
            if url.scheme or url.netloc: continue
            target = (path.parent / unquote(url.path)).resolve() if url.path else path
            if not target.is_relative_to(ROOT):
                failures.append(ref + ' escapes project root'); continue
            if not target.is_file():
                failures.append(ref + ' missing local file'); continue
            if url.fragment and target.suffix == '.html' and unquote(url.fragment) not in page(target).ids:
                failures.append(ref + ' missing anchor')
        record(filename + ': local references', not failures, failures)
        if filename in PUBLIC: record(filename + ': no tables', doc.tables == 0, {'tableCount': doc.tables})
    for html, script in [('ccpp.html', 'assets/replay.js')]:
        hooks = set(re.findall(r"\$\(['\"]([^'\"]+)['\"]\)", (ROOT/script).read_text(encoding='utf-8')))
        missing = sorted(hooks - set(page(ROOT/html).ids))
        record(html + ': required JavaScript hooks', not missing, {'missing': missing, 'checked': len(hooks)})
    slam = page(ROOT/'grassland-slam.html')
    for entry in ('geometry', 'estimation', 'revisit', 'transfer'):
        record('SLAM technical section: ' + entry, entry in slam.ids, entry)
    record('Second project card leads to SLAM',
           page(ROOT/'index.html').linked_images.get('assets/grassland-slam/c1-feature-motion.jpg') == 'grassland-slam.html',
           'assets/grassland-slam/c1-feature-motion.jpg')
    for name in PUBLIC:
        links = page(ROOT/name).links
        record(name + ': current project navigation', 'grassland-slam.html' in links and 'farm-carrier.html' not in links, name)
    record('Previous project address links to current project',
           'grassland-slam.html' in page(ROOT/'farm-carrier.html').links, 'farm-carrier.html')
    ros = page(ROOT/'ros2.html')
    record('ROS navigation: one technical heading per module',
           sorted(module for module, title in ros.headings if title) == sorted(MODULES)
           and len(ros.headings) == len(MODULES), ros.headings)
    missing_links = sorted(module for module in MODULES if '#' + module not in ros.links)
    record('ROS navigation: module navigation', not missing_links, missing_links)
    for alias, module in {'coverage': 'planning', 'mapping': 'perception', 'patrol': 'decision'}.items():
        containers = ros.section_for_id.get(alias, ())
        record('ROS navigation: legacy #' + alias + ' belongs to #' + module, module in containers, containers)
    repository = 'https://github.com/caihao1B/ROS2-Navigation'
    record('ROS navigation: engineering source link',
           any(link.rstrip('/') == repository for link in ros.links), repository)
    exhibit = 'assets/field-navigation/'
    for module, figure in {'planning': 'field-map.svg', 'perception': 'slam-map.png',
                           'decision': 'obstacle-policy.svg', 'control': 'mowing-control.svg'}.items():
        illustrations = ros.module_images.get(module, [])
        record('ROS navigation: illustrated ' + module, exhibit + figure in illustrations
               and bool(ros.images.get(exhibit + figure)), illustrations)
    record('ROS navigation: system overview figure', bool(ros.images.get(exhibit + 'navigation-system.svg')),
           exhibit + 'navigation-system.svg')
    recordings = [ref for ref in ros.references
                  if Path(urlsplit(ref).path).suffix.lower() in {'.mp4', '.webm', '.mov', '.m4v', '.ogv'}]
    legacy_scripts = {'assets/dino-showcase.js', 'assets/arm-lab.js', 'assets/ros2.js', 'assets/ros2-concise.js'}
    linked_legacy_scripts = sorted(legacy_scripts.intersection(ros.scripts))
    record('ROS navigation: static presentation',
           not ros.video_count and not recordings and not linked_legacy_scripts,
           {'videoElements': ros.video_count, 'recordingReferences': recordings, 'legacyScripts': linked_legacy_scripts})
    for filename in ('index.html', 'projects.html'):
        entry = page(ROOT/filename)
        cover = exhibit + 'navigation-system.svg'
        expected = 'ros2.html' if filename == 'index.html' else 'ros2.html#system'
        record(filename + ': navigation architecture cover and destination',
               bool(entry.images.get(cover)) and entry.linked_images.get(cover) == expected,
               entry.linked_images.get(cover))
    for filename in PUBLIC:
        record(filename + ': ROS project reachable', 'ros2.html' in (ROOT/filename).read_text(encoding='utf-8'), filename)
    for filename in ['.nojekyll','AGENTS.md','README.md','preview_server.py','START_PREVIEW.cmd',
                     'assets/data/cases.js','assets/data/farm-replays.js','assets/data/farm-decision-model.js',
                     'assets/videos/heading_loop.mp4','assets/videos/forward_uturn.mp4',
                     'assets/downloads/farm-carrier-system-v1.0.zip','docs/EDIT_WITH_CODEX_ZH.md',
                     'assets/merged.css']:
        record('Required file: '+filename, (ROOT/filename).is_file(), filename)
    return {'version':'grassland-slam','generatedAt':datetime.now(timezone.utc).isoformat(),
            'scope':'Static local links, anchors, IDs, hooks and required assets; not a browser/runtime verification.',
            'checks':checks, 'passed': all(c['passed'] for c in checks)}

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=ROOT/'reports/field-navigation-static-checks.json')
    args = parser.parse_args()
    report = validate()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    for check in report['checks']:
        print(('PASS' if check['passed'] else 'FAIL')+' '+check['name'])
        if not check['passed']: print(check['details'])
    print(f"{sum(c['passed'] for c in report['checks'])}/{len(report['checks'])} checks passed; {args.output}")
    return 0 if report['passed'] else 1
if __name__ == '__main__': sys.exit(main())
