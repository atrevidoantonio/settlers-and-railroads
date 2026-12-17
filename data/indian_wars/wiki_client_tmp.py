import hashlib, json, time, urllib.parse, urllib.request, urllib.error
from pathlib import Path

CACHE_DIRECTORY = Path('/tmp/heitman_rebuild_s3/api_cache')
USER_AGENT = {'User-Agent': 'HeitmanEngagementResearch/0.3 (academic research; contact ageis)'}
MINIMUM_INTERVAL_SECONDS = 2.5
last_request_time = [0.0]


def get_json(base_url, parameters, use_cache=True):
    parameters = dict(parameters, format='json')
    url = base_url + '?' + urllib.parse.urlencode(sorted(parameters.items()))
    cache_path = CACHE_DIRECTORY / (hashlib.sha1(url.encode()).hexdigest() + '.json')
    if use_cache and cache_path.exists():
        return json.loads(cache_path.read_text())
    for attempt in range(6):
        wait = MINIMUM_INTERVAL_SECONDS - (time.time() - last_request_time[0])
        if wait > 0:
            time.sleep(wait)
        last_request_time[0] = time.time()
        try:
            response = urllib.request.urlopen(urllib.request.Request(url, headers=USER_AGENT), timeout=40)
            payload = json.load(response)
            cache_path.write_text(json.dumps(payload))
            return payload
        except urllib.error.HTTPError as error:
            if error.code in (429, 503):
                retry_after = error.headers.get('Retry-After')
                time.sleep(min(float(retry_after) if retry_after and retry_after.isdigit() else 10 * (attempt + 1), 45))
                continue
            raise
        except (urllib.error.URLError, TimeoutError):
            time.sleep(3 * (attempt + 1))
    raise RuntimeError('rate limited: ' + url)


def wikipedia(**parameters):
    return get_json('https://en.wikipedia.org/w/api.php', parameters)


def wikidata(**parameters):
    return get_json('https://www.wikidata.org/w/api.php', parameters)
