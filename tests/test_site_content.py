import unittest
from copy import deepcopy
from site_content import defaults, validate_document, validate_section, valid_url, decode
import json

class ContentContract(unittest.TestCase):
    def test_defaults(self):
        self.assertEqual(defaults(),validate_document(defaults()))
        self.assertEqual(defaults(),decode(json.dumps(defaults())))
    def test_public_branding_and_roadmap(self):
        data=defaults()
        self.assertEqual(data["settings"]["brand"],"Majikku")
        self.assertEqual(data["settings"]["game_label"],"Our Game")
        self.assertNotIn("project dragon",json.dumps(data).casefold())
        self.assertEqual(data["milestones"],[])
        self.assertIn("coming soon",data["development"]["roadmap_note"].casefold())
        self.assertEqual(validate_section("milestones",[]),[])
    def test_untrusted_urls(self):
        for value in ["javascript:alert(1)","//evil.example/x","https://a:b@example.com", "https://good.example/\\x","/static/../secret","https://good.example/\n"]:
            with self.subTest(value=value):
                self.assertFalse(valid_url(value,True))
        self.assertTrue(valid_url("/static/studio-hero.webp",True))
        self.assertTrue(valid_url("https://example.com/art.webp",True))
    def test_duplicate_article(self):
        a={"slug":"entry","title":"Title","date":"2026-12-28","category":"News","summary":"Summary","body":"Body","image":"","image_caption":""}
        with self.assertRaises(ValueError):
            validate_section("updates",[a,a])
    def test_invalid_required(self):
        data=defaults()
        data["home"]["title"]=""
        with self.assertRaises(ValueError): validate_document(data)
    def test_extra_fields_rejected(self):
        data=defaults()
        data["home"]["raw_html"]="<script>"
        with self.assertRaises(ValueError): validate_document(data)
    def test_draft_isolation(self):
        published=defaults()
        draft=deepcopy(published)
        draft["home"]["title"]="Test draft"
        self.assertNotEqual(draft["home"]["title"],published["home"]["title"])

if __name__=="__main__": unittest.main()
