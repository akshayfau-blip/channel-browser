"""Build channels.json for the TV page from iptv-org playlists.

- Malayalam: every channel that works.
- Tamil, Hindi, English: a short hand-picked list of popular channels per category
  (PICKS below). The first working stream for each name is used, so if a channel
  dies, it simply drops out until iptv-org fixes it.

Usage: python update_channels.py channels.json
"""
import concurrent.futures as cf
import json
import re
import sys
import urllib.request

import streamcheck

BASE = "https://iptv-org.github.io/iptv"
UA = "Mozilla/5.0 (SMART-TV; Linux; Tizen 8.0) AppleWebKit/537.36 (KHTML, like Gecko) Version/8.0 TV Safari/537.36"
SOURCES = ["mal", "tam", "hin", "eng"]

# language -> category -> channel names in order of preference (top 3-5 that play)
PICKS = {
    "Tamil": {
        "Entertainment": ["Colors Tamil HD", "Kalaignar TV", "Polimer TV", "Raj TV", "Vasanth TV", "DD Tamil HD"],
        "Movies": ["Raj Digital Plus", "Suriyan TV", "NH Tamil Gold", "Thalaa TV"],
        "Music": ["Isai Aruvi", "Peppers TV", "Raj Musix Tamil", "Sana Plus"],
        "Kids": ["Chithiram", "WOW Kidz Tamil"],
        "Religious": ["Aastha Tamil", "Sankara TV", "Madha TV", "SVBC 2"],
    },
    "Hindi": {
        "Entertainment": ["Colors", "DD National HD", "Shemaroo TV", "Dangal TV", "MTV (India)", "Shemaroo Umang"],
        "Movies": ["Zee Cinema HD", "Sony Max", "Colors Cineplex", "Goldmines", "Zee Cine Classic", "Shemaroo Josh"],
        "Music": ["9XM", "Zoom (India)", "YRF Music", "Music India", "Mastiii"],
        "Kids": ["Green Gold TV", "WOW Kidz", "Epic Kids Digital"],
        "Religious": ["Aastha HD", "Aastha", "Sanskar TV", "Hare Krsna TV", "Satsang TV"],
        "Sports": ["DD Sports", "Kabaddi 24x7"],
    },
    "English": {
        "News": ["NDTV 24x7", "India Today", "Times Now", "Mirror Now", "CNN News 18", "Republic TV", "Al Jazeera English",
                 "BBC News South Asia", "CNN International", "Sky News", "DW English", "France 24 English", "CNA (Singapore)",
                 "NBC News NOW", "ABC News Live", "CBS News 24/7", "Euronews English", "TRT World", "Reuters TV"],
        "Business": ["CNBC TV18", "NDTV Profit", "ET Now", "Bloomberg TV Asia", "Yahoo! Finance", "CNBC UK"],
        "Movies": ["MovieSphere", "Sony Movies (United States)", "Paramount Movie Channel", "Pluto TV Action Movies",
                   "Pluto TV Thrillers", "Pluto TV Drama Movies", "Pluto TV Romance", "Pluto TV Family Movie Club",
                   "Hallmark Movies & More", "Pluto TV Staff Picks", "24 Hour Free Movies", "Star Trek Movies", "GREAT! movies"],
        "Shows": ["Entertainment Tonight", "CSI: Crime Scene Investigation", "NCIS: Los Angeles", "Baywatch", "Doctor Who Classic",
                  "Midsomer Murders", "Mythbusters", "Bar Rescue", "Fear Factor", "Deal or No Deal", "Frasier", "Hell's Kitchen"],
        "Comedy": ["Just for Laughs Gags", "Mr Bean Live Action", "Comedy Central Pluto TV", "Pluto TV Comedy",
                   "Kevin Hart's LOL! Network", "AFV", "FailArmy", "SNL Vault", "Cheers + Frasier"],
        "Documentary": ["BBC Earth US", "Love Nature HD", "WildEarth", "Pluto TV History", "Pluto TV Science", "Curiosity NOW EN",
                        "MagellanTV Now", "Documentary+", "DocuBay TV", "Smithsonian Channel Selects", "Popular Science",
                        "WaterBear", "INWILD", "CNA Originals"],
        "Kids": ["Moonbug Kids", "Baby Shark TV", "Peppa Pig", "Tom And Jerry", "SpongeBob SquarePants", "Cartoon Network Asia HD",
                 "LEGO Kids TV", "Nick Jr. Pluto TV", "Mr Bean Animated", "Garfield and Friends", "Super Simple Songs", "Smurf TV"],
        "Music": ["Vevo Pop", "MTV Biggest Pop", "Yo! MTV", "Stingray Hit List", "Stingray Nothin' But 90s",
                  "Stingray Everything '80s", "Qello Concerts by Stingray", "Trace Urban HD", "Stingray Classic Rock",
                  "Stingray Smooth Jazz", "Stingray Naturescape"],
        "Sports": ["Red Bull TV", "FIFA+", "DD Sports HD", "Cricket Gold", "Tennis Channel", "NFL Channel", "PGA Tour",
                   "Eurosport 1 UK", "World Poker Tour", "Rally TV", "Bellator MMA", "CBS Sports HQ"],
        "Food & Travel": ["Tastemade", "Gordon Ramsay's Hell's Kitchen", "The Jamie Oliver Channel", "America's Test Kitchen",
                          "Travelxp HD", "Gusto TV", "bon appetit", "Top Gear", "NDTV Good Times"],
    },
}
PER_CATEGORY = {"English": 12}  # others default to 5


def fetch(url, timeout=12, limit=None):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Origin": "https://example.github.io"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.status, r.read(limit) if limit else r.read()


def clean(name):
    return re.sub(r"\s*\[[^\]]*\]", "", re.sub(r"\s*\(\d+[pi]\)", "", name)).strip()


def parse(text):
    out, cur = [], None
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("#EXTINF"):
            attrs = dict(re.findall(r'([\w-]+)="([^"]*)"', line))
            cur = {"name": line.rsplit(",", 1)[-1].strip(), "logo": attrs.get("tvg-logo", ""),
                   "group": (attrs.get("group-title") or "General").split(";")[0]}
        elif line and not line.startswith("#") and cur:
            cur["url"] = line
            out.append(cur)
            cur = None
    return out


import os
BLOCKED_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "blocked.txt")
BLOCKED = set()
if os.path.exists(BLOCKED_FILE):
    BLOCKED = {l.strip() for l in open(BLOCKED_FILE, encoding="utf-8") if l.strip() and not l.startswith("#")}


def works(url):
    if url in BLOCKED:
        return False
    # Pluto TV links (jmp2.uk) pass the check but do not play from India
    return url.startswith("https://") and "jmp2.uk/" not in url and streamcheck.check(url)[0]


def main(out_path):
    lists = {code: parse(fetch(f"{BASE}/languages/{code}.m3u", 30)[1].decode("utf-8", "replace")) for code in SOURCES}

    # Malayalam: everything
    chosen = [dict(c, lang="Malayalam") for c in lists["mal"]]
    mal_urls = {c["url"] for c in chosen}

    # Others: candidates for each picked name, any source list, https first
    by_name = {}
    for code in SOURCES:
        for c in lists[code]:
            by_name.setdefault(clean(c["name"]).lower(), []).append(c)
    wanted = []
    for lang, cats in PICKS.items():
        for cat, names in cats.items():
            for rank, n in enumerate(names):
                cands = sorted(by_name.get(n.lower(), []), key=lambda c: not c["url"].startswith("https"))
                wanted.append((lang, cat, rank, n, [c for c in cands if c["url"] not in mal_urls]))

    all_urls = {c["url"] for c in chosen} | {c["url"] for w in wanted for c in w[4]}
    with cf.ThreadPoolExecutor(32) as ex:
        ok = dict(zip(all_urls, ex.map(works, all_urls)))

    out = [{k: c[k] for k in ("name", "logo", "group", "lang", "url")} for c in chosen if ok[c["url"]]]
    counts = {}
    for lang, cat, rank, n, cands in wanted:
        if counts.get((lang, cat), 0) >= PER_CATEGORY.get(lang, 5):
            continue
        hit = next((c for c in cands if ok[c["url"]]), None)
        if hit:
            counts[(lang, cat)] = counts.get((lang, cat), 0) + 1
            out.append({"name": hit["name"], "logo": hit["logo"], "group": cat, "lang": lang, "url": hit["url"], "rank": rank})
        else:
            print(f"  not available: {lang} / {cat} / {n}")

    for lang in ["Malayalam"] + list(PICKS):
        print(f"{lang}: {sum(c['lang'] == lang for c in out)} channels")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "channels.json")
