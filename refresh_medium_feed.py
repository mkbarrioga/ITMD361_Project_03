"""Refresh Marc's public Medium RSS snapshot (no account, proxy or dependencies).
Run from the project: python refresh_medium_feed.py
The Writing page remains usable offline with the last successful snapshot.
"""
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from html import escape, unescape
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit
import json
import re
import subprocess
import xml.etree.ElementTree as ET

FEED_URL = "https://medium.com/feed/@marc0p0lo"
AUTHOR = "Marc Kevin Barrioga"
NS = {"c": "http://purl.org/rss/1.0/modules/content/", "dc": "http://purl.org/dc/elements/1.1/"}
ALLOWED = {"p","h1","h2","h3","h4","h5","h6","ul","ol","li","strong","b","em","i","u","s",
           "blockquote","pre","code","br","hr","a","figure","figcaption","span","div","sup","sub"}
VOID = {"br","hr"}
DROP = {"script","style","iframe","object","video","audio","svg","math","template","noscript"}

class Sanitizer(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts, self.stack, self.drop = [], [], []
    def handle_starttag(self, tag, attrs):
        if self.drop:
            if tag in DROP: self.drop.append(tag)
            return
        if tag in DROP:
            self.drop.append(tag)
            return
        if tag not in ALLOWED:
            return
        dest = "h3" if tag == "h1" else tag
        href = ""
        if tag == "a":
            url = dict(attrs).get("href") or ""
            try:
                parsed = urlsplit(url)
                if parsed.scheme == "https" and parsed.hostname and not parsed.username and not parsed.password:
                    href = ' href="' + escape(url, quote=True) + '" target="_blank" rel="noopener noreferrer"'
            except ValueError:
                pass
        self.parts.append("<" + dest + href + ">")
        if tag not in VOID:
            self.stack.append((tag, dest))
    def handle_endtag(self, tag):
        if self.drop:
            if tag == self.drop[-1]: self.drop.pop()
            return
        if any(src == tag for src, _ in self.stack):
            while self.stack:
                src, dest = self.stack.pop()
                self.parts.append("</" + dest + ">")
                if src == tag: break
    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        self.handle_endtag(tag)
    def handle_data(self, data):
        if not self.drop: self.parts.append(escape(data, quote=False))
    def finish(self):
        self.close()
        while self.stack:
            self.parts.append("</" + self.stack.pop()[1] + ">")
        return "".join(self.parts)

def sanitize(html):
    parser = Sanitizer()
    parser.feed(html)
    return parser.finish()

def clean_title(title, body):
    # Medium sometimes truncates its RSS title while providing the complete
    # original heading as the first element. Use that heading only when it
    # is exactly the same title or genuinely extends the truncated prefix.
    match = re.match(r"^\s*<h([2-6])>(.*?)</h\1>", body, flags=re.S)
    if match:
        heading = unescape(re.sub(r"<[^>]+>", "", match.group(2))).strip()
        prefix = title.rstrip("…").rstrip(".").strip()
        if heading == title or (title.endswith(("…", "...")) and heading.startswith(prefix)):
            return heading, body[match.end():]
    return title, body

def build_feed():
    raw = subprocess.run(["curl", "-fLsS", "--max-time", "25", "--max-filesize", "2000000",
                          "--proto", "=https", "--proto-redir", "=https", FEED_URL],
                         capture_output=True, check=True).stdout
    if len(raw) > 2_000_000 or re.search(br"<!DOCTYPE|<!ENTITY", raw, re.I):
        raise ValueError("Unexpected RSS document")
    root = ET.fromstring(raw)
    if root.findtext("channel/title") != "Stories by " + AUTHOR + " on Medium":
        raise ValueError("Feed did not match the expected author")
    stories = []
    for item in root.findall("channel/item"):
        if item.findtext("dc:creator", namespaces=NS) != AUTHOR: continue
        url = urlsplit(item.findtext("link", ""))
        if url.scheme != "https" or url.netloc != "medium.com" or not url.path.startswith("/@marc0p0lo/"):
            continue
        story_id = url.path.rsplit("-", 1)[-1]
        if not re.fullmatch(r"[0-9a-f]{12}", story_id): continue
        body = item.findtext("c:encoded", default="", namespaces=NS)
        desc = item.findtext("description", default="")
        title = item.findtext("title", "").strip()
        if not title: continue
        date = parsedate_to_datetime(item.findtext("pubDate")).astimezone(timezone.utc).isoformat()
        topics = [t.text.replace("-", " ") for t in item.findall("category") if t.text]
        title, clean_body = clean_title(title, sanitize(body or desc))
        stories.append({"id": story_id, "title": title, "url": urlunsplit((url.scheme, url.netloc, url.path, "", "")),
                        "author": AUTHOR, "date": date, "topics": topics, "hasFeedBody": bool(body),
                        "html": clean_body})
    if not stories: raise ValueError("No matching public stories; existing snapshot preserved")
    stories.sort(key=lambda s: s["date"], reverse=True)
    return {"updated": datetime.now(timezone.utc).isoformat(), "source": FEED_URL, "stories": stories}

def serialize_feed(data):
    return "/* Generated from the author's public Medium RSS feed. */\nwindow.MARC_WRITING = " + json.dumps(data, ensure_ascii=True, indent=2).replace("<", "\\u003c").replace(">", "\\u003e") + ";\n"

def main():
    data = build_feed()
    path = Path(__file__).resolve().parent / "js" / "medium-feed.js"
    temp = path.with_suffix(".js.tmp")
    temp.write_text(serialize_feed(data), encoding="utf-8")
    temp.replace(path)
    print("Refreshed", len(data["stories"]), "public stories.")

if __name__ == "__main__":
    main()
