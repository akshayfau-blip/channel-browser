"""Deep check of an HLS stream the way a web player (hls.js) would load it.

master playlist -> first variant playlist -> one media segment.
Each step must return 200 and allow cross-origin access (CORS),
otherwise a browser page can't play it.
"""
import urllib.request
from urllib.parse import urljoin

UA = "Mozilla/5.0 (SMART-TV; Linux; Tizen 8.0) AppleWebKit/537.36 (KHTML, like Gecko) Version/8.0 TV Safari/537.36"
ORIGIN = "https://example.github.io"


def _get(url, limit, timeout):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Origin": ORIGIN})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        cors = r.headers.get("Access-Control-Allow-Origin")
        return r.status, r.geturl(), cors, r.read(limit)


def _uris(text):
    return [l.strip() for l in text.splitlines() if l.strip() and not l.startswith("#")]


def check(url, timeout=10):
    """Return (ok, reason)."""
    try:
        st, final, cors, body = _get(url, 300000, timeout)
        text = body.decode("utf-8", "replace")
        if st != 200 or "#EXTM3U" not in text:
            return False, "playlist not found"
        if not cors:
            return False, "blocks web players (no CORS)"
        if "#EXT-X-STREAM-INF" in text:
            variants = _uris(text)
            if not variants:
                return False, "empty master playlist"
            vurl = urljoin(final, variants[0])
            st, final, cors, body = _get(vurl, 300000, timeout)
            text = body.decode("utf-8", "replace")
            if st != 200 or "#EXTM3U" not in text:
                return False, "variant playlist missing"
            if not cors:
                return False, "variant blocks web players (no CORS)"
        segs = _uris(text)
        if not segs:
            return False, "no video segments"
        st, _, cors, body = _get(urljoin(final, segs[-1]), 65536, timeout)
        if st != 200 or len(body) < 1000:
            return False, "video segment missing"
        if not cors:
            return False, "segments block web players (no CORS)"
        return True, "ok"
    except Exception as e:
        return False, type(e).__name__ + ": " + str(e)[:80]
