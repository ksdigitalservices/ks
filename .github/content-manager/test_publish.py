from datetime import date
import json
from pathlib import Path
import shutil
import tempfile
import unittest

import publish

HERE=Path(__file__).resolve().parent

class PublishTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.root=Path(self.tmp.name)
        self.manager=self.root/publish.MANAGER
        self.manager.mkdir(parents=True)
        (self.manager/"queue").mkdir()
        shutil.copyfile(HERE/"article.html",self.manager/"article.html")
        (self.manager/"published.json").write_text(json.dumps([
            {"slug":"ttd-booking-checklist","title":"Existing TTD checklist","search_intent":"existing TTD checklist"},
            {"slug":"online-application-checklist","title":"Existing application checklist","search_intent":"existing application checklist"}
        ]))
        for i in range(2):
            slug="ttd-quota-release-calendar-guide" if i==0 else "second-fixture-guide"
            sections=[]
            for j in range(3):
                paragraph=(f"Fixture {i} section {j}: "+"This is synthetic test material with several words, not a real article. "*12).strip()
                sections.append({"heading":f"Section {j}","paragraphs":[paragraph]})
            item={"slug":slug,"category":"TTD","priority":i,"title":f"Synthetic fixture article {i} for tests",
                  "h1":f"Synthetic fixture headline {i}","description":"A synthetic test description that verifies the rendering logic without publishing any real information.",
                  "lead":"This synthetic material exists only to exercise the content manager validation code.",
                  "search_intent":f"fixture topic distinct number {i}","sections":sections,"sources":[{"label":"Official fixture URL","url":"https://www.tirumala.org/"}],
                  "related":[{"label":"TTD directory","url":"/services"}],"telugu":"Synthetic test text intended for validation only.",
                  "state":"ready","reviewed_on":"2026-12-29","review_by":"2027-01-18"}
            (self.manager/"queue"/(slug+".json")).write_text(json.dumps(item))
        (self.root/"index.html").write_text("---\npermalink: /\n---\n<title>Home</title>")
        (self.root/"guides.html").write_text('---\npermalink: /guides\n---\n<!doctype html><html><body><!-- GUIDE LIST START --><a href="/ttd-booking-checklist">TTD</a><a href="/online-application-checklist">Documents</a><!-- GUIDE LIST END --></body></html>')
        (self.root/"sitemap.xml").write_text('<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><url><loc>https://ksdigitalservices.in/ttd-booking-checklist</loc></url><url><loc>https://ksdigitalservices.in/online-application-checklist</loc></url></urlset>')
        for p in ("ttd-booking-checklist","online-application-checklist","all-ttd","passport-moula-ali","aadhaar-card-download-moula-ali","all-services","privacy","terms"):
            (self.root/(p+".html")).write_text("---\npermalink: /"+("services" if p=="all-services" else p)+"\n---\n<title>"+p+"</title>")
        self.today=date(2026,12,30)
    def tearDown(self):
        self.tmp.cleanup()
    def test_all_ready_pages_and_no_duplicate(self):
        slugs=[]
        for _ in range(2):
            report=publish.run(self.root,self.today)
            self.assertEqual(report["status"],"candidate")
            slugs.append(report["slug"])
            self.assertEqual(len(report["files"]),4)
            self.assertTrue((self.root/(report["slug"]+".html")).exists())
        self.assertEqual(len(set(slugs)),2)
        self.assertEqual(publish.run(self.root,self.today)["status"],"no-ready-content")
        urls=publish.sitemap_urls((self.root/"sitemap.xml").read_text())
        self.assertEqual(len(urls),len(set(urls)))
    def test_expired_queue_skips(self):
        before=(self.root/"guides.html").read_bytes()
        self.assertEqual(publish.run(self.root,date(2027,2,1))["status"],"no-ready-content")
        self.assertEqual(before,(self.root/"guides.html").read_bytes())
    def test_existing_slug_does_not_overwrite(self):
        p=self.root/"ttd-quota-release-calendar-guide.html"
        p.write_text("Existing user content")
        with self.assertRaises(ValueError): publish.run(self.root,self.today)
        self.assertEqual(p.read_text(),"Existing user content")
    def test_invalid_official_url(self):
        p=self.manager/"queue/ttd-quota-release-calendar-guide.json"
        v=json.loads(p.read_text()); v["sources"][0]["url"]="https://example.com/fake"
        p.write_text(json.dumps(v))
        with self.assertRaises(ValueError): publish.run(self.root,self.today)
    def test_missing_related_page(self):
        (self.root/"all-services.html").unlink()
        with self.assertRaises(ValueError): publish.run(self.root,self.today)
    def test_alias_collision(self):
        (self.root/"legacy.html").write_text("---\npermalink: /legacy\nredirect_from:\n  - /ttd-quota-release-calendar-guide\n---\n<title>Legacy</title>")
        with self.assertRaisesRegex(ValueError,"collision"): publish.run(self.root,self.today)
    def test_clean_permalink(self):
        self.assertTrue(publish.path_exists(self.root,"/services"))
        self.assertFalse(publish.path_exists(self.root,"/all-services.html"))
    def test_invalid_marker_no_changes(self):
        p=self.root/"guides.html"
        p.write_text("Unexpected markup")
        with self.assertRaises(ValueError): publish.run(self.root,self.today)
        self.assertEqual(p.read_text(),"Unexpected markup")

if __name__ == "__main__":
    unittest.main()
