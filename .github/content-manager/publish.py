#!/usr/bin/env python3
"""Render one reviewed guide; never write operational or existing article files."""
from __future__ import annotations

import argparse
from datetime import date, datetime
from html import escape
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import re
from string import Template
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo
import xml.etree.ElementTree as ET

BASE = "https://ksdigitalservices.in"
MANAGER = Path(".github/content-manager")
START, END = "<!-- GUIDE LIST START -->", "<!-- GUIDE LIST END -->"
SLUG_RE = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*\Z")
NS = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
ALLOWED_HOSTS = ("tirumala.org", "gov.in", "nic.in", "passportindia.gov.in", "uidai.gov.in", "incometax.gov.in")
CATEGORIES = {"TTD": "Tirumala", "Internet center": "Internet center"}

def require(condition, message):
    if not condition:
        raise ValueError(message)

def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))

def json_text(value):
    return json.dumps(value, ensure_ascii=False, indent=2) + "\n"

def safe_url(url):
    p = urlsplit(url)
    return (p.scheme == "https" and not p.username and not p.password and p.port in (None, 443)
            and p.hostname is not None and any(p.hostname == h or p.hostname.endswith("." + h) for h in ALLOWED_HOSTS))

def site_routes(root):
    """Read production Jekyll front matter; legacy aliases are reserved, not canonical."""
    canonical, aliases = set(), set()
    for page in root.rglob("*.html"):
        relative = page.relative_to(root)
        if any(part.startswith((".", "_")) for part in relative.parts):
            continue
        body = page.read_text(encoding="utf-8", errors="replace")
        fm = re.match(r"\A---\s*\n(.*?)\n---\s*(?:\n|$)", body, re.S)
        if fm:
            front = fm.group(1)
            perm = re.search(r"^permalink:\s*(/[^\n]*?)\s*$", front, re.M)
            if perm:
                canonical.add(perm.group(1))
            else:
                canonical.add("/" + relative.as_posix())
            alias = re.search(r"^redirect_from:\s*\n((?:[ \t]+-\s*/[^\n]+\n?)+)", front, re.M)
            if alias:
                aliases.update(x.strip() for x in re.findall(r"^[ \t]+-\s*(/[^\n]+)", alias.group(1), re.M))
        else:
            canonical.add("/" + relative.as_posix())
        if page.name == "index.html" and not (fm and perm):
            canonical.add("/" + (relative.parent.as_posix().strip(".") + "/" if relative.parent != Path(".") else ""))
    return canonical, aliases

def path_exists(root, url):
    p = urlsplit(url)
    if p.scheme or p.netloc or not p.path.startswith("/") or ".." in p.path.split("/"):
        return False
    return p.path in site_routes(root)[0]

def sitemap_urls(body):
    r = ET.fromstring(body)
    require(r.tag == "{" + NS["s"] + "}urlset", "Sitemap is not a URL set")
    return [x.text for x in r.findall("s:url/s:loc", NS)]

def read_queue(root, today):
    result = []
    for p in sorted((root / MANAGER / "queue").glob("*.json")):
        item = read_json(p)
        require(isinstance(item, dict), f"{p.name}: expected object")
        require(item.get("slug") == p.stem and SLUG_RE.fullmatch(p.stem), f"{p.name}: invalid slug")
        if item.get("state") != "ready":
            continue
        reviewed, expiry = map(date.fromisoformat, (item["reviewed_on"], item["review_by"]))
        require(reviewed <= expiry, f"{p.name}: invalid review range")
        if not reviewed <= today <= expiry:
            print(f"Skip {p.stem}: review window not current")
            continue
        result.append(item)
    return sorted(result, key=lambda i: (i.get("priority", 100), i["slug"]))

def norm(s):
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()

def validate_item(item, root):
    slug = item["slug"]
    require(SLUG_RE.fullmatch(slug), "Invalid slug")
    require(item["category"] in CATEGORIES, "Unknown category")
    for key, low, high in (("title", 15, 110), ("h1", 12, 100), ("description", 65, 200),
                           ("lead", 50, 450), ("search_intent", 8, 180)):
        val = item.get(key)
        require(isinstance(val, str) and low <= len(val) <= high, f"{slug}: invalid {key}")
    sections = item["sections"]
    require(isinstance(sections, list) and len(sections) >= 3, "Need at least three useful sections")
    texts = []
    for section in sections:
        require(isinstance(section.get("heading"), str) and bool(section["heading"].strip()), "Missing section heading")
        paragraphs = section.get("paragraphs", [])
        bullets = section.get("bullets", [])
        require(isinstance(paragraphs, list) and isinstance(bullets, list) and all(isinstance(x,str) and x.strip() for x in paragraphs + bullets) and paragraphs + bullets, "Empty or invalid section")
        texts.extend(paragraphs + bullets)
    require(len(" ".join(texts).split()) >= 250, "Guide is too thin (minimum 250 substantive words)")
    require(len(set(norm(t) for t in texts)) == len(texts), "Repeated content blocks")
    sources = item["sources"]
    require(isinstance(sources,list) and len(sources)>=1, "No official sources")
    for source in sources:
        require(isinstance(source.get("label"), str) and safe_url(source["url"]), "Invalid official source URL")
    links = item["related"]
    require(isinstance(links,list) and 1 <= len(links) <= 6, "Need contextual internal links")
    for link in links:
        require(isinstance(link.get("label"),str) and path_exists(root,link["url"]),f"Missing internal link: {link.get('url')}")
    require(isinstance(item.get("telugu"),str) and len(item["telugu"])>=30, "Missing Telugu summary")

class PageCheck(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.h1 = self.title = self.canonical = self.description = self.viewport = 0
        self.img_without_alt = []
        self.links = []
        self.headings = []
        self.in_schema = False
        self.schema = ""
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in ("h1","h2","h3","h4","h5","h6"):
            self.headings.append(int(tag[1]))
        if tag=="h1": self.h1 += 1
        if tag=="title": self.title += 1
        if tag=="link" and a.get("rel")=="canonical":
            self.canonical += 1
            self.canonical_url = a.get("href")
        if tag=="meta" and a.get("name")=="description" and a.get("content"): self.description += 1
        if tag=="meta" and a.get("name")=="viewport": self.viewport += 1
        if tag=="img" and "alt" not in a: self.img_without_alt.append(a.get("src",""))
        if tag=="a" and "href" in a: self.links.append(a["href"])
        if tag=="script" and a.get("type")=="application/ld+json": self.in_schema = True
    def handle_endtag(self, tag):
        if tag=="script": self.in_schema = False
    def handle_data(self, data):
        if self.in_schema: self.schema += data

def validate_page(root, html, slug):
    require(html.startswith(f"---\npermalink: /{slug}\n---\n"), "Missing Jekyll clean permalink")
    p = PageCheck()
    p.feed(html); p.close()
    require(p.h1 == p.title == p.description == p.canonical == p.viewport == 1, "Page metadata/H1 check failed")
    require(p.canonical_url == f"{BASE}/{slug}", "Canonical mismatch")
    require(not p.img_without_alt, "Image missing alt")
    require(p.headings[0] == 1 and all(b <= a+1 for a,b in zip(p.headings,p.headings[1:])), "Heading hierarchy invalid")
    schema = json.loads(p.schema)
    require(schema["mainEntityOfPage"] == p.canonical_url and schema["@type"] == "Article", "Invalid article structured data")
    for url in p.links:
        if url.startswith("/") and not url.startswith("//"):
            require(path_exists(root,url),f"Invalid local link: {url}")
        elif not (safe_url(url) or url.startswith(("https://wa.me/917893845696", "tel:+917893845696", "#"))):
            raise ValueError("Unexpected external link")

def render(item, today, template):
    slug=item["slug"]
    published=today.isoformat()
    schema={"@context":"https://schema.org","@type":"Article","headline":item["h1"],
            "description":item["description"],"datePublished":published,"dateModified":published,
            "author":{"@type":"Organization","name":"KS Digital Services","url":BASE},
            "publisher":{"@type":"Organization","name":"KS Digital Services"},"mainEntityOfPage":f"{BASE}/{slug}","inLanguage":"en"}
    blocks=[]
    for section in item["sections"]:
        p="".join("<p>"+escape(x)+"</p>" for x in section.get("paragraphs",[]))
        b=section.get("bullets",[])
        li="<ul>"+"".join("<li>"+escape(x)+"</li>" for x in b)+"</ul>" if b else ""
        blocks.append("<section class=\"panel\"><h2>"+escape(section["heading"])+"</h2>"+p+li+"</section>")
    references="".join(f'<li><a href="{escape(s["url"],quote=True)}">{escape(s["label"])}</a></li>' for s in item["sources"])
    related="".join(f'<li><a href="{escape(s["url"],quote=True)}">{escape(s["label"])}</a></li>' for s in item["related"])
    return template.substitute(
        slug=slug, title=escape(item["title"],quote=True), description=escape(item["description"],quote=True),
        h1=escape(item["h1"]), lead=escape(item["lead"]), canonical=BASE+"/"+slug,
        date=published, display_date=today.strftime("%d %B %Y"), reviewed=escape(item["reviewed_on"]),
        schema=json.dumps(schema,ensure_ascii=False).replace("<","\\u003c"),
        sections="\n".join(blocks), references=references, related=related,telugu=escape(item["telugu"]))

def probe_sources(item):
    for source in item["sources"]:
        try:
            req=Request(source["url"],headers={"User-Agent":"KS-Digital-Services-link-check/1.0"})
            with urlopen(req,timeout=12) as resp:
                require(safe_url(resp.geturl()),"Redirect outside official domain")
                print(f"Official source: HTTP {resp.status} {source['url']}")
        except Exception as exc:
            # Portal rate limiting / transient unavailability isn't a factual verification.
            print(f"::warning::Official source link could not be confirmed ({type(exc).__name__}): {source['url']}")

def run(root,today,probe=False):
    registry_path=root/MANAGER/"published.json"
    registry=read_json(registry_path)
    require(isinstance(registry,list),"Registry must be a list")
    guides_path=root/"guides.html"; sitemap_path=root/"sitemap.xml"
    guides=guides_path.read_text(encoding="utf-8"); sitemap=sitemap_path.read_text(encoding="utf-8")
    require(guides.count(START)==guides.count(END)==1 and guides.index(START)<guides.index(END),"Unexpected guides list markers")
    urls=sitemap_urls(sitemap)
    slugs={x["slug"] for x in registry}
    require(len(slugs)==len(registry),"Registry has duplicate slugs")
    for i in registry:
        require((root/(i["slug"]+".html")).is_file() and BASE+"/"+i["slug"] in urls and f'href="/{i["slug"]}"' in guides, f"Published registry inconsistent: {i['slug']}")
    for item in read_queue(root,today):
        slug=item["slug"]; dest=root/(slug+".html"); url=BASE+"/"+slug
        present=(dest.exists(),url in urls,f'href="/{slug}"' in guides,slug in slugs)
        if any(present):
            require(all(present),"Inconsistent or existing slug requires review: "+slug)
            continue
        canonical_routes, redirect_aliases = site_routes(root)
        require("/"+slug not in canonical_routes | redirect_aliases and "/"+slug+"/" not in canonical_routes | redirect_aliases and "/"+slug+".html" not in redirect_aliases, "Route or redirect alias collision: "+slug)
        validate_item(item,root)
        require(all(norm(x["title"])!=norm(item["title"]) and norm(x.get("search_intent",""))!=norm(item["search_intent"]) for x in registry),"Duplicate title or search intent")
        for page in root.glob("*.html"):
            title_match=re.search(r"<title[^>]*>(.*?)</title>",page.read_text(encoding="utf-8",errors="replace"),re.I|re.S)
            if title_match:
                require(norm(title_match.group(1))!=norm(item["title"]),"Duplicate title in existing page")
        template=Template((root/MANAGER/"article.html").read_text(encoding="utf-8"))
        rendered=render(item,today,template)
        validate_page(root,rendered,slug)
        card=('<article class="guide"><span class="tag">'+CATEGORIES[item["category"]]+' · '+today.strftime("%d %b %Y")+
              '</span><h2>'+escape(item["h1"])+'</h2><p>'+escape(item["description"])+'</p><a href="/'+slug+
              '">Read the guide</a></article>')
        new_guides=guides.replace(START,START+"\n"+card,1)
        require(sitemap.count("</urlset>")==1,"Sitemap closing tag unexpected")
        new_sitemap=sitemap.replace("</urlset>",f'<url><loc>{url}</loc><lastmod>{today.isoformat()}</lastmod></url>\n</urlset>',1)
        require(sitemap_urls(new_sitemap)==urls+[url],"Sitemap update validation failed")
        if probe: probe_sources(item)
        # Writes occur only after all deterministic checks pass. Never overwrite existing articles.
        dest.write_text(rendered,encoding="utf-8")
        guides_path.write_text(new_guides,encoding="utf-8")
        sitemap_path.write_text(new_sitemap,encoding="utf-8")
        registry.append({"slug":slug,"title":item["title"],"search_intent":item["search_intent"],"category":item["category"],"published_on":today.isoformat()})
        registry_path.write_text(json_text(registry),encoding="utf-8")
        return {"status":"candidate","date":today.isoformat(),"slug":slug,"title":item["title"],"search_intent":item["search_intent"],"url":url,"files":[dest.name,"guides.html","sitemap.xml",str(MANAGER/"published.json")],"sources":[s["url"] for s in item["sources"]]}
    return {"status":"no-ready-content","date":today.isoformat(),"files":[]}

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--root",type=Path,default=Path("."))
    parser.add_argument("--date",type=date.fromisoformat,default=datetime.now(ZoneInfo(os.environ.get("TZ","Asia/Kolkata"))).date())
    parser.add_argument("--report",type=Path,required=True)
    parser.add_argument("--probe-sources",action="store_true")
    args=parser.parse_args()
    result=run(args.root,args.date,args.probe_sources)
    args.report.write_text(json_text(result),encoding="utf-8")
    print(json_text(result))

if __name__=="__main__":
    main()
