import random
import requests

try:
    from curl_cffi import requests as cffi_requests
    _HAS_CFFI = True
except ImportError:
    _HAS_CFFI = False

_USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.6778.135 Mobile Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
]

def browser_headers(referer: str = "https://google.com", is_json: bool = False) -> dict:
    ua = random.choice(_USER_AGENTS)
    hdrs = {
        "User-Agent": ua,
        "Accept": "application/json, text/plain, */*" if is_json else "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "fr-FR,fr;q=0.9,en-US;q=0.8,en;q=0.7",
        "Accept-Encoding": "gzip, deflate, br",
        "Referer": referer,
        "Sec-Fetch-Dest": "empty" if is_json else "document",
        "Sec-Fetch-Mode": "cors" if is_json else "navigate",
        "Sec-Fetch-Site": "same-origin" if referer not in ("", "https://google.com") else "cross-site",
        "Cache-Control": "no-cache",
    }
    return hdrs

def stealth_get(url: str, params: dict = None, referer: str = "https://google.com", is_json: bool = False, timeout: int = 10):
    hdrs = browser_headers(referer=referer, is_json=is_json)
    if _HAS_CFFI:
        return cffi_requests.get(url, params=params, headers=hdrs, impersonate="chrome", timeout=timeout)
    return requests.get(url, params=params, headers=hdrs, timeout=timeout)
