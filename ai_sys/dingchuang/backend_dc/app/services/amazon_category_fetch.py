"""亚马逊类目榜单链接抓取：从 Best Sellers 类目树逐层匹配，解析出节点 id。

思路：
- 每个站点从 https://www.amazon.<域名>/Best-Sellers/zgbs 顶层开始；
- 页面里的类目链接形如 /Best-Sellers-Home-Kitchen/zgbs/kitchen/289668，
  层级越深越带节点 id；
- 按「类目路径」的层级名一层层跟随，命中末级即得到该站点的小类目 node。

注意：
- 亚马逊对数据中心 IP 有反爬，需完整浏览器头（Accept / Accept-Language / Accept-Encoding），
  否则返回 3.8KB 的拦截页；
- 单站点被拦截后本次不再重试，避免拖慢整体；
- 结果缓存在 /tmp/az_cat_cache，默认 24 小时，重复匹配不再打亚马逊。
"""

import gzip
import hashlib
import html as htmllib
import http.cookiejar
import json
import os
import random
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import zlib

from app.services.sellersprite import MARKET_INFO

CACHE_DIR = "/tmp/az_cat_cache"
CACHE_TTL = 24 * 3600

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": (
        "text/html,application/xhtml+xml,application/xml;q=0.9,"
        "image/avif,image/webp,*/*;q=0.8"
    ),
    "Accept-Language": "en-US,en;q=0.9",
    "Accept-Encoding": "gzip, deflate",
    "Upgrade-Insecure-Requests": "1",
    "Sec-Fetch-Dest": "document",
    "Sec-Fetch-Mode": "navigate",
    "Sec-Fetch-Site": "none",
}

LINK_RE = re.compile(r'<a[^>]+href="([^"]*?zgbs/[^"]*?)"[^>]*>(.*?)</a>', re.S | re.I)
TAG_RE = re.compile(r"<[^>]+>")
NODE_RE = re.compile(r"zgbs/[^/]+/(\d{4,})")
TOKEN_RE = re.compile(r"[0-9a-z\u00c0-\uffff]+")

# 站点节流：两次请求之间至少间隔（随机浮动，避免固定节奏被识别）
THROTTLE_MIN = 2.5
THROTTLE_MAX = 4.5
_last_call = [0.0]
# 每个站点一个带 cookie 的 opener，第一次请求前先访问首页建立会话
_openers: dict[str, urllib.request.OpenerDirector] = {}
_warmed: set[str] = set()


def _host(url: str) -> str:
    return urllib.parse.urlparse(url).netloc.lower()


def _opener(host: str) -> urllib.request.OpenerDirector:
    if host not in _openers:
        jar = http.cookiejar.CookieJar()
        _openers[host] = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(jar)
        )
    return _openers[host]


def _throttle() -> None:
    gap = time.time() - _last_call[0]
    wait = random.uniform(THROTTLE_MIN, THROTTLE_MAX)
    if gap < wait:
        time.sleep(wait - gap)


def _decode(resp) -> str:
    raw = resp.read()
    encoding = (resp.headers.get("Content-Encoding") or "").lower()
    if "gzip" in encoding:
        raw = gzip.decompress(raw)
    elif "deflate" in encoding:
        try:
            raw = zlib.decompress(raw)
        except zlib.error:
            raw = zlib.decompress(raw, -zlib.MAX_WBITS)
    return raw.decode("utf-8", "ignore")


def _request(url: str, timeout: int) -> str | None:
    host = _host(url)
    opener = _opener(host)
    _throttle()
    try:
        req = urllib.request.Request(url, headers=HEADERS)
        with opener.open(req, timeout=timeout) as resp:
            text = _decode(resp)
    except (urllib.error.URLError, urllib.error.HTTPError, OSError, ValueError):
        return None
    finally:
        _last_call[0] = time.time()
    if "api-services-support" in text or len(text) < 20000:
        return None
    return text


def _warm(host: str) -> None:
    """首次访问站点前先敲首页，拿 session cookie，通过率明显更高。"""
    if host in _warmed:
        return
    _warmed.add(host)
    _throttle()
    try:
        req = urllib.request.Request("https://%s/" % host, headers=HEADERS)
        with _opener(host).open(req, timeout=15) as resp:
            resp.read(1024)
    except (urllib.error.URLError, urllib.error.HTTPError, OSError, ValueError):
        pass
    finally:
        _last_call[0] = time.time()


def _cache_file(url: str) -> str:
    os.makedirs(CACHE_DIR, exist_ok=True)
    key = hashlib.md5(url.encode("utf-8")).hexdigest()
    return os.path.join(CACHE_DIR, key + ".html")


def fetch(url: str, timeout: int = 15, use_cache: bool = True) -> str | None:
    """抓页面；成功返回 HTML，被拦截或异常返回 None。失败会退避重试一次。"""
    path = _cache_file(url)
    if use_cache and os.path.exists(path):
        if time.time() - os.path.getmtime(path) < CACHE_TTL:
            try:
                with open(path, encoding="utf-8", errors="ignore") as fh:
                    return fh.read()
            except OSError:
                pass
    host = _host(url)
    _warm(host)
    text = _request(url, timeout)
    if text is None:
        time.sleep(random.uniform(6, 12))
        text = _request(url, timeout)
    if text is None:
        return None
    try:
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
    except OSError:
        pass
    return text


def normalize(name: str | None) -> str:
    text = htmllib.unescape(name or "").replace("&", "and").replace("\u2019", "'")
    text = re.sub(r"[^0-9a-zA-Z\u0080-\uffff]+", " ", text).strip().lower()
    return re.sub(r"\s+", " ", text)


def tokens(name: str) -> set[str]:
    return set(TOKEN_RE.findall(normalize(name)))


def similarity(a: str, b: str) -> float:
    ta, tb = tokens(a), tokens(b)
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / float(len(ta | tb))


def parse_children(text: str) -> list[dict]:
    """解析页面里的类目链接：[{name, url, node}]，顶层链接没有 node。"""
    out: list[dict] = []
    seen: set[tuple[str, str]] = set()
    for href, inner in LINK_RE.findall(text or ""):
        label = re.sub(r"\s+", " ", htmllib.unescape(TAG_RE.sub(" ", inner))).strip()
        if not label or len(label) > 90:
            continue
        href = htmllib.unescape(href)
        if "/zgbs/" not in href:
            continue
        matched = NODE_RE.search(href)
        node = matched.group(1) if matched else ""
        key = (label, node or href)
        if key in seen:
            continue
        seen.add(key)
        out.append({"name": label, "url": href.split("/ref=")[0], "node": node})
    return out


def match_child(children: list[dict], segment: str) -> tuple[dict | None, str]:
    """在子类目里找与路径层级最匹配的一项。"""
    want = normalize(segment)
    for child in children:
        if normalize(child["name"]) == want:
            return child, "exact"
    for child in children:
        name = normalize(child["name"])
        if name and (name in want or want in name):
            return child, "contains"
    best, score = None, 0.0
    for child in children:
        value = similarity(child["name"], segment)
        if value > score:
            best, score = child, value
    if best is not None and score >= 0.7:
        return best, "fuzzy"
    return None, ""


def market_domain(market: str) -> str | None:
    info = MARKET_INFO.get((market or "").strip().upper())
    return info[0] if info else None


# 各站点 Best Sellers 入口路径不一样（AE/AU/IN 用 /Best-Sellers/zgbs 会 404），按顺序探测
ENTRY_PATHS = ("/Best-Sellers/zgbs", "/gp/bestsellers", "/gp/bestsellers/")
_entry_cache: dict[str, str | None] = {}


def entry_url(domain: str) -> str | None:
    """找到该站点可用的类目树入口，结果在进程内缓存。"""
    if domain in _entry_cache:
        return _entry_cache[domain]
    for path in ENTRY_PATHS:
        url = "https://www.%s%s" % (domain, path)
        text = fetch(url)
        if text and len(parse_children(text)) >= 5:
            _entry_cache[domain] = url
            return url
    _entry_cache[domain] = None
    return None


def resolve(market: str, levels: list[str]) -> dict:
    """按层级名逐层跟随，返回 {status, best, trace}。

    status: ok / blocked / no_domain / no_root
    best: 命中的最深带 node 的类目（可能是中间层级）
    """
    domain = market_domain(market)
    if not domain:
        return {"status": "no_domain", "best": None, "trace": []}
    root = entry_url(domain)
    if not root:
        return {"status": "blocked", "best": None, "trace": []}
    text = fetch(root)
    if not text:
        return {"status": "blocked", "best": None, "trace": []}
    children = parse_children(text)
    if len(children) < 5:
        return {"status": "blocked", "best": None, "trace": []}

    trace: list[dict] = []
    best = None
    for index, segment in enumerate(levels):
        hit, how = match_child(children, segment)
        if hit is None:
            trace.append({"level": index, "segment": segment, "result": "miss"})
            break
        trace.append(
            {
                "level": index,
                "segment": segment,
                "hit": hit["name"],
                "node": hit["node"],
                "how": how,
            }
        )
        if hit["node"]:
            best = {
                "level": index,
                "levels_total": len(levels),
                "node": hit["node"],
                "name": hit["name"],
                "how": how,
                "url": "https://www.%s/gp/bestsellers/%s" % (domain, hit["node"]),
            }
        page = fetch("https://www.%s%s" % (domain, hit["url"]))
        children = parse_children(page)
        if not children:
            break
    return {"status": "ok", "best": best, "trace": trace}
