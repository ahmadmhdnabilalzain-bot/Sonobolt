"""Bounded public-page link observation after failed archive admission; stdlib only."""
from html.parser import HTMLParser
import hashlib
import json
from pathlib import Path
import signal
import urllib.request

URL = 'https://www.audiolabs-erlangen.de/resources/MIR/2024-ARTBeaT'

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise ValueError('Redirect not admitted for this observation')

class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.selected = []
    def handle_starttag(self, tag, attrs):
        if tag == 'a':
            for key, value in attrs:
                if key == 'href' and value and ('ARTBeaT_Dataset' in value or 'creativecommons.org' in value):
                    self.selected.append(value)

def expired(*args):
    raise TimeoutError('Whole public-page observation exceeded 20 seconds')

signal.signal(signal.SIGALRM, expired)
signal.setitimer(signal.ITIMER_REAL, 20)
try:
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    with opener.open(URL, timeout=15) as response:
        assert response.status == 200 and response.geturl() == URL
        data = response.read(512 * 1024 + 1)
    assert len(data) <= 512 * 1024
    path = Path('/workspaces/djai-engine/.runtime/cloud-reports/artbeat-publisher-failure-observation.html')
    with path.open('xb') as stream:
        stream.write(data)
    parser = Links()
    parser.feed(data.decode('utf-8'))
    print(json.dumps({'page': URL, 'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest(),
                      'raw_selected_hrefs': parser.selected, 'archive_acquired': False,
                      'audio_or_labels_decoded': False}))
finally:
    signal.setitimer(signal.ITIMER_REAL, 0)
