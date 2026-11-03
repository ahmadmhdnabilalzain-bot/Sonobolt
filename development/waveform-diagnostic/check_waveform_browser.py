"""Cloud-only observable checks for the offline diagnostic viewer.

This is a browser/layout test. It does not certify analysis or listening quality.
"""
import argparse
import hashlib
import json
from pathlib import Path
from urllib.parse import unquote, urlparse


def identity(path):
    raw = path.read_bytes()
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def check(viewer, output):
    from playwright.sync_api import sync_playwright

    viewer = Path(viewer).resolve(strict=True)
    export = viewer.parent
    assert viewer.name == 'viewer' and viewer.is_dir()
    output = Path(output)
    output.mkdir(exist_ok=False)
    protected = {p: identity(p) for p in (viewer/'index.html', viewer/'viewer.js',
                 viewer/'DATA.json', viewer/'VIEW-MANIFEST.json', export/'full.mp3', export/'full.wav')}
    errors, requests, screenshots, observations = [], [], {}, {}
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page(viewport={'width':1440, 'height':1000}, device_scale_factor=1)
            page.on('pageerror', lambda error: errors.append(str(error)))
            page.on('console', lambda message: errors.append(message.text) if message.type == 'error' else None)
            page.on('request', lambda request: requests.append(request.url))

            def permit_owned_file(route):
                parsed = urlparse(route.request.url)
                if parsed.scheme == 'file':
                    path = Path(unquote(parsed.path)).resolve()
                    if path == export or export in path.parents:
                        route.continue_()
                        return
                errors.append('blocked unexpected request: ' + route.request.url)
                route.abort()

            page.route('**/*', permit_owned_file)
            page.goto((viewer/'index.html').as_uri(), wait_until='load', timeout=60000)
            page.locator('#output-tab').click()
            canvas = page.locator('#output-amplitude')
            canvas.wait_for(state='visible')

            def bounds():
                return canvas.evaluate("e=>({start:Number(e.dataset.startFrame),end:Number(e.dataset.endFrame),bin:Number(e.dataset.binFrames),width:e.width,height:e.height})")

            def painted(locator):
                return locator.evaluate("""e=>{const x=e.getContext('2d').getImageData(0,0,e.width,e.height).data;
                  const colors=new Set(); let opaque=0; for(let i=0;i<x.length;i+=16){if(x[i+3])opaque++;
                  colors.add(x[i]+','+x[i+1]+','+x[i+2]+','+x[i+3]);}return {colors:colors.size,opaque};}""")

            overview = bounds()
            assert overview['start'] == 0 and overview['end'] > 0 and overview['bin'] > 0
            assert overview['width'] > 200 and overview['height'] > 20
            amplitude_paint = painted(canvas)
            assert amplitude_paint['colors'] > 8 and amplitude_paint['opaque'] > 100
            page.screenshot(path=str(output/'output-overview.png'), full_page=True)
            screenshots['output-overview.png'] = identity(output/'output-overview.png')

            page.locator('#zoom-in').click()
            page.locator('#zoom-in').click()
            zoom = bounds()
            assert 0 < zoom['end']-zoom['start'] < overview['end']-overview['start']
            assert zoom['bin'] <= overview['bin']
            page.locator('#later').click()
            moved = bounds()
            assert moved['start'] > zoom['start'] and moved['end'] <= overview['end']
            assert 'output' in page.locator('#window').inner_text().lower()
            page.screenshot(path=str(output/'output-detail.png'), full_page=True)
            screenshots['output-detail.png'] = identity(output/'output-detail.png')

            page.locator('#source-tab').click()
            source = page.locator('#source-amplitude')
            source.wait_for(state='visible')
            assert source.get_attribute('data-clock') == 'source'
            assert 'source' in page.locator('#window').inner_text().lower()
            stem_canvases = page.locator("canvas[data-clock='source'][data-kind='activity']")
            activity_count = stem_canvases.count()
            assert activity_count >= 4
            spectrum = page.locator("canvas[data-clock='source'][data-kind='spectrum']")
            assert spectrum.count() == 1
            spectrum_paint = painted(spectrum)
            assert spectrum_paint['colors'] > 16 and spectrum_paint['opaque'] > 100
            page.screenshot(path=str(output/'source-stems-spectrum.png'), full_page=True)
            screenshots['source-stems-spectrum.png'] = identity(output/'source-stems-spectrum.png')

            page.locator('#output-tab').click()
            page.locator('#overview').click()
            page.wait_for_function("(()=>{const a=document.querySelector('#player');return a&&a.readyState>=1&&Number.isFinite(a.duration)&&a.duration>0;})()", timeout=45000)
            duration = page.locator('#player').evaluate('a=>a.duration')
            page.locator('#player').evaluate('a=>{a.currentTime=10;}')
            page.wait_for_function("document.querySelector('#player').currentTime>=9.9")
            assert page.locator('#player').evaluate('a=>a.error') is None
            overflow = page.evaluate('document.documentElement.scrollWidth > window.innerWidth')
            assert overflow is False
            browser_version = browser.version
            browser.close()

        for url in requests:
            parsed = urlparse(url)
            assert parsed.scheme == 'file', url
            path = Path(unquote(parsed.path)).resolve()
            assert path == export or export in path.parents, url
        assert errors == [], errors
        assert all(identity(path) == pin for path,pin in protected.items())
        observations = {'output_overview':overview,'output_zoom':zoom,'output_pan':moved,
            'amplitude_paint':amplitude_paint,'spectrogram_paint':spectrum_paint,
            'source_stem_activity_lanes':activity_count,
            'audio_metadata_duration_seconds':duration,'audio_seek_test_seconds':10,
            'horizontal_overflow':overflow,'browser_version':browser_version}
        status = 'passed_offline_browser_interactions'
    except Exception as error:
        status = 'failed_offline_browser_interactions'
        observations['exception'] = type(error).__name__ + ': ' + str(error)
        raise
    finally:
        (output/'BROWSER-REVIEW.json').write_text(json.dumps({'status':status,
            'observations':observations,'console_or_page_errors':errors,
            'requests':requests,'screenshots':screenshots,
            'audio_or_viewer_modified':not all(path.is_file() and identity(path)==pin for path,pin in protected.items()),'professional_review':False,
            'rekordbox_parity_claimed':False},indent=2)+'\n',encoding='utf8')


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--viewer',required=True)
    p.add_argument('--output',required=True)
    args = p.parse_args()
    check(args.viewer,args.output)
