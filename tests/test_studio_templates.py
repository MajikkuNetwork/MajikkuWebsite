"""Render the shared public template with realistic defaults and CMS content."""
import unittest
from pathlib import Path
from jinja2 import Environment, FileSystemLoader, StrictUndefined, select_autoescape
from site_content import defaults

ROOT=Path(__file__).resolve().parents[1]

class StudioRendering(unittest.TestCase):
    def setUp(self):
        self.template=Environment(loader=FileSystemLoader(str(ROOT/"templates")),
            autoescape=select_autoescape(["html"]),undefined=StrictUndefined).get_template("studio_site.html")
    def render(self,page,content=None,article=None,preview=False):
        content=content or defaults()
        def site_link(target,slug=None):
            if preview:
                return "/website/preview/"+target+("/"+slug if slug else "")
            return {"home":"/","game":"/our-game","development":"/development",
                    "studio":"/about","community":"/community","article":"/development/"+(slug or "")}[target]
        return self.template.render(c=content,page=page,article=article,page_title="Majikku",
            site_link=site_link,asset_url=lambda v:v,preview=preview,url_for=lambda endpoint,**kw: "/static/"+kw["filename"] if endpoint=="static" else "/website")
    def test_public_pages(self):
        for page in ["home","game","development","studio","community"]:
            with self.subTest(page=page):
                html=self.render(page)
                self.assertNotIn("project dragon",html.casefold())
                self.assertNotIn("project-dragon",html.casefold())
                self.assertIn('href="/our-game"',html)
                self.assertIn("Majikku",html)
        self.assertIn("Creating worlds worth exploring.",self.render("home"))
        self.assertIn("Our upcoming fantasy RPG",self.render("home"))
    def test_roadmap_empty_and_populated(self):
        html=self.render("development")
        self.assertIn("Roadmap coming soon!",html)
        self.assertNotIn('class="roadmap"',html)
        content=defaults()
        content["milestones"]=[{"title":"Prototype","status":"Planned","body":"Testing"}]
        html=self.render("development",content)
        self.assertIn('class="roadmap"',html)
        self.assertIn("Prototype",html)
    def test_html_escaping_and_preview(self):
        content=defaults()
        content["home"]["title"]="<script>alert(1)</script>"
        html=self.render("home",content,preview=True)
        self.assertNotIn("<script>",html)
        self.assertIn("&lt;script&gt;",html)
        self.assertIn("Draft preview",html)
        self.assertIn("noindex,nofollow",html)
    def test_article(self):
        article={"slug":"first-update","title":"First update","date":"2026-12-28","category":"News",
                 "summary":"Summary","body":"Article body","image":"","image_caption":""}
        content=defaults()
        content["updates"]=[article]
        self.assertIn('href="/development/first-update"',self.render("development",content))
        self.assertIn("Article body",self.render("article",content,article))

if __name__=="__main__":unittest.main()
