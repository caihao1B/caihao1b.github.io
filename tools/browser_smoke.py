#!/usr/bin/env python3
"""Optional Playwright checks. Default: HTTP preview; --inline: authored files embedded locally.
Install Playwright and its Chromium only when browser automation is desired; not needed to view/edit the site.
"""
from __future__ import annotations
import argparse
import base64
from datetime import datetime, timezone
import json
import mimetypes
from pathlib import Path
import re
import sys
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]

def inline_document(name: str) -> str:
    """Embed authored assets without URL navigation or modifying browser policies."""
    html = (ROOT / name).read_text(encoding='utf-8')
    def css(match):
        return '<style>'+(ROOT/match.group(1)).read_text(encoding='utf-8')+'</style>'
    html = re.sub(r'<link\s+rel="stylesheet"\s+href="([^"]+)"\s*/?>', css, html)
    scripts: list[str] = []
    def js(match):
        scripts.append((ROOT/match.group(1)).read_text(encoding='utf-8')); return ''
    html = re.sub(r'<script\b[^>]*\bsrc="([^"]+)"[^>]*>\s*</script>', js, html)
    def media(match):
        tag = match.group(0)
        def value(attr):
            ref = attr.group(2)
            if urlsplit(ref).scheme: return attr.group(0)
            path = ROOT/ref
            mime = mimetypes.guess_type(path.name)[0] or 'application/octet-stream'
            encoded = base64.b64encode(path.read_bytes()).decode('ascii')
            return f'{attr.group(1)}="data:{mime};base64,{encoded}"'
        return re.sub(r'(src|poster)="([^"]+)"', value, tag)
    html = re.sub(r'<(?:img|source|video)\b[^>]*>', media, html)
    return html.replace('</body>', ''.join('<script>'+s+'</script>' for s in scripts)+'</body>')

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base-url', default='http://127.0.0.1:8000')
    parser.add_argument('--inline', action='store_true')
    parser.add_argument('--executable', help='Optional local Chromium executable')
    parser.add_argument('--output', type=Path, default=ROOT/'reports/concise-browser-checks.json')
    parser.add_argument('--screenshots', type=Path, default=ROOT/'reports/screenshots')
    args = parser.parse_args()
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print('Playwright is optional and not installed. Run check_site.py for dependency-free checks.', file=sys.stderr)
        return 2
    checks: list[dict] = []
    def check(name, fn):
        try:
            value = fn()
            checks.append({'name':name,'passed':True,'details':value})
            print('PASS '+name, flush=True)
        except Exception as exc:
            checks.append({'name':name,'passed':False,'error':str(exc)})
            print('FAIL '+name+': '+str(exc), flush=True)
    def require(condition, msg):
        if not condition: raise AssertionError(msg)
    def seek(page, selector, val):
        page.locator(selector).evaluate('(el,v)=>{el.value=v;el.dispatchEvent(new Event("input",{bubbles:true}));}', val)
    args.screenshots.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        kwargs = {'headless':True}
        if args.executable: kwargs['executable_path'] = args.executable
        browser = p.chromium.launch(**kwargs)
        context = browser.new_context(viewport={'width':1440,'height':1000}, device_scale_factor=1)
        def load(name):
            page = context.new_page(); errors: list[str] = []
            page.on('pageerror', lambda err: errors.append(str(err)))
            if args.inline: page.set_content(inline_document(name), wait_until='load', timeout=20000)
            else: page.goto(args.base_url.rstrip('/')+'/'+name, wait_until='load', timeout=20000)
            page.set_default_timeout(5000)
            page.wait_for_timeout(150)
            return page, errors
        for width, height in [(1440,1000),(390,844)]:
            for filename in ['index.html','projects.html','ccpp.html','grassland-slam.html']:
                def layout(filename=filename,width=width,height=height):
                    context.set_default_timeout(5000)
                    pg, errors = load(filename); pg.set_viewport_size({'width':width,'height':height}); pg.wait_for_timeout(180)
                    info = pg.evaluate('''()=>({width:innerWidth,scrollWidth:document.documentElement.scrollWidth,
                        tables:document.querySelectorAll('table').length,images:[...document.images].every(x=>x.complete&&x.naturalWidth>0)})''')
                    require(not errors, str(errors)); require(info['tables']==0, 'Visible project document has tables')
                    require(info['scrollWidth']<=width+1, f'Horizontal overflow: {info}')
                    require(info['images'], 'Broken image')
                    if width < 500:
                        pg.locator('.menu-btn').click()
                        require(pg.locator('.menu-btn').get_attribute('aria-expanded')=='true','Mobile navigation failed')
                        pg.locator('.menu-btn').click()
                    pg.screenshot(path=str(args.screenshots/(filename.replace('.html','')+f'_{width}.png')), full_page=True)
                    pg.close(); return info
                check(f'{filename}: {width}px layout, images, no tables, no errors', layout)
        pg, errors = load('ccpp.html')
        def cases():
            ids = pg.locator('#caseSelect option').evaluate_all('(els)=>els.map(x=>x.value)')
            require(len(ids)==10, str(ids))
            for value in ids:
                pg.select_option('#caseSelect', value)
                require(pg.evaluate('CCPPReplay.state.data.id')==value, value)
                require(pg.evaluate('Number.isFinite(CCPP_CURRENT_POSE.x)&&Number.isFinite(CCPP_CURRENT_POSE.y)'), 'Invalid pose '+value)
            pg.select_option('#caseSelect','square_ga')
            return {'cases':ids}
        check('CCPP: all ten preserved cases initialize', cases)
        def stages():
            for mode in ['grid','order','curve']:
                pg.locator(f'[data-stage="{mode}"]').click()
                require(pg.evaluate('CCPPReplay.state.stage')==mode, mode)
            pg.locator('#playButton').click(); pg.wait_for_timeout(300)
            require(pg.evaluate('CCPPReplay.state.t')>0, 'Playback did not advance')
            pg.locator('#playButton').click()
            require(not pg.evaluate('CCPPReplay.state.playing'), 'Pause did not stop')
            seek(pg,'#timeSlider',float(pg.locator('#timeSlider').get_attribute('max'))/2)
            require(pg.evaluate('CCPPReplay.state.t')>0,'Seek failed')
            pg.locator('#resetButton').click()
            require(pg.evaluate('CCPPReplay.state.t')==0,'Reset failed')
            return {'modes':3,'playPauseSeekReset':True}
        check('CCPP: views and playback controls', stages)
        def curves():
            pg.locator('#loopButton').click(); require(pg.evaluate('!!CCPPReplay.state.focus'),'No loop focus')
            pg.locator('#fullButton').click(); require(pg.evaluate('!CCPPReplay.state.focus'),'Full view failed')
            pg.locator('.inline-options summary').click(); pg.locator('#curveButton').click()
            require(pg.evaluate('!!CCPPReplay.state.focus'),'No curve focus')
            pg.locator('#labelsCheck').check();pg.locator('#rawCheck').check()
            pg.locator('#fullButton').click()
            return {'loopFocus':True,'curveFocus':True,'overlays':True}
        check('CCPP: focused turns and optional overlays', curves)
        def videos():
            pg.wait_for_function('Array.from(document.querySelectorAll("video")).every(v=>v.readyState>=1)', timeout=8000)
            return pg.locator('video').evaluate_all('(els)=>els.map(v=>({duration:v.duration,width:v.videoWidth,height:v.videoHeight,error:v.error}))')
        check('CCPP: both preserved videos load metadata', videos)
        check('CCPP: no JavaScript exceptions during interactions', lambda: require(not errors,str(errors)))
        pg.close()
        pg, errors = load('grassland-slam.html')
        def localization():
            require(pg.locator('main h1').inner_text() == '草坪激光 SLAM 与多传感器融合', 'Project title')
            pg.locator('a[href="#geometry"]').click()
            require(pg.locator('#geometry img').evaluate('(img) => img.complete && img.naturalWidth > 0'), 'Method comparison figure')
            require(pg.locator('#estimation img').evaluate('(img) => img.complete && img.naturalWidth > 0'), 'Holdout figure')
            require(pg.locator('#revisit').count() == 1 and pg.locator('#method svg').count() == 4, 'Localization methods')
            pg.locator('#geometry summary').click()
            require(pg.locator('#geometry details').evaluate('(el) => el.open'), 'Scoring details')
            require(pg.locator('#observations video').count() == 3, 'Three grassland observation channels')
            require(pg.locator('#sequence video').count() == 2, 'Two trajectory evaluation clips')
            clips = pg.locator('main video')
            for clip in clips.all():
                clip.evaluate('(v) => { v.muted = true; return v.play(); }')
                pg.wait_for_function('(v) => v.currentTime > 0.05', arg=clip.element_handle(), timeout=8000)
                clip.evaluate('(v) => { v.pause(); v.currentTime = Math.min(4, v.duration / 2); }')
                pg.wait_for_function('(v) => !v.seeking && v.readyState >= 2 && v.paused && v.currentTime > 1',
                                     arg=clip.element_handle(), timeout=8000)
            require(not errors, str(errors))
            return {'methodIcons': 4, 'figures': 2, 'clipsPlayedAndSeeked': clips.count(), 'scoringDetails': True}
        check('SLAM: method diagrams, measured clips, playback, seeking and evaluation details', localization)
        pg.close()
        for width in (1440,390):
            def midpoint(width=width):
                pg, errors = load('grassland-slam.html')
                try:
                    pg.set_viewport_size({'width': width, 'height': 844})
                    clips = pg.locator('#observations video')
                    results = []
                    for clip in clips.all():
                        handle = clip.element_handle()
                        pg.wait_for_function('(v) => Number.isFinite(v.duration) && v.duration > 0', arg=handle)
                        clip.evaluate('(v) => { v.muted = true; v.currentTime = v.duration / 2; }')
                        pg.wait_for_function('(v) => !v.seeking && Math.abs(v.currentTime - v.duration / 2) < 0.1 && v.readyState >= 2', arg=handle)
                        clip.evaluate('(v) => v.play()')
                        pg.wait_for_function('(v) => v.currentTime > v.duration / 2 + 0.2', arg=handle)
                        results.append(clip.evaluate('(v) => { v.pause(); return {seconds: v.currentTime, width: v.videoWidth}; }'))
                    require(len(results) == 3 and not errors, str(errors or results))
                    return results
                finally:
                    pg.close()
            check(f'SLAM: {width}px three observation players seek directly to midpoint and play', midpoint)
        context.close(); browser.close()
    report={'version':'concise-v2','generatedAt':datetime.now(timezone.utc).isoformat(),
            'transport':'inline authored HTML/CSS/JS/media, no URL navigation' if args.inline else 'HTTP navigation to '+args.base_url,
            'browser':'Chromium','limitations':'Not a live GitHub Pages or Windows App deployment test. No new Java simulation runs.',
            'checks':checks,'passed':all(c['passed'] for c in checks)}
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(f"{sum(c['passed'] for c in checks)}/{len(checks)} checks passed. {args.output}")
    return 0 if report['passed'] else 1
if __name__=='__main__': sys.exit(main())
