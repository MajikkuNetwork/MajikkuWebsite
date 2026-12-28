"""Versioned, shared public content contract. Keep identical in both repositories."""
from copy import deepcopy
from datetime import date
from urllib.parse import urlsplit
import json
import re

# (key, label, max length, kind, required)
def field(key, label, length=160, kind="text", required=True):
    return (key, label, length, kind, required)

SECTIONS = {
    "settings": ("Brand & navigation", False, [
        field("brand", "Studio name", 80), field("site_description", "Search description", 300, "textarea"),
        field("game_label", "Game navigation label", 40), field("development_label", "Development navigation label", 40),
        field("studio_label", "Studio navigation label", 40), field("community_label", "Community navigation label", 40),
        field("discord_url", "Discord invite", 500, "url"), field("contact_email", "Contact email", 150, "email"),
        field("footer", "Footer text", 300, "textarea")]),
    "home": ("Homepage", False, [
        field("eyebrow", "Status / eyebrow", 100), field("title", "Hero title", 110), field("tagline", "Hero tagline", 160),
        field("description", "Hero description", 700, "textarea"), field("hero_image", "Hero image URL or /static/ path", 500, "image", False),
        field("image_caption", "Image attribution / caption", 200, "text", False),
        field("game_button", "Game button label", 50), field("dev_button", "Development button label", 50),
        field("intro_title", "Studio introduction heading", 120), field("intro_body", "Studio introduction", 1200, "textarea")]),
    "game": ("Game overview", False, [
        field("title", "Game title", 110), field("status", "Development status", 100), field("tagline", "Tagline", 160),
        field("description", "Overview", 2400, "textarea"), field("world_title", "World heading", 120),
        field("world_body", "World & lore overview", 2400, "textarea"), field("image", "Game image", 500, "image", False),
        field("image_caption", "Image caption / credit", 180, "text", False)]),
    "features": ("Gameplay features", True, [
        field("title", "Feature title", 100), field("body", "Description", 1000, "textarea")]),
    "development": ("Development page", False, [
        field("title", "Page title", 120), field("description", "Development introduction", 1200, "textarea"),
        field("roadmap_title", "Roadmap heading", 120), field("roadmap_note", "Roadmap qualification", 500, "textarea")]),
    "milestones": ("Roadmap milestones", True, [
        field("title", "Milestone", 120), field("status", "Status", 60), field("body", "Description", 1000, "textarea")]),
    "updates": ("News & development diaries", True, [
        field("slug", "URL slug (lowercase words separated by hyphens)", 80, "slug"),
        field("title", "Title", 160), field("date", "Date (YYYY-MM-DD)", 10, "date"),
        field("category", "Category", 60), field("summary", "Summary", 500, "textarea"),
        field("body", "Full article", 12000, "textarea"), field("image", "Image URL", 500, "image", False),
        field("image_caption", "Image caption / credit", 200, "text", False)]),
    "media": ("Media gallery", True, [
        field("title", "Title", 120), field("image", "Image URL", 500, "image"),
        field("caption", "Caption / credit", 300, "textarea")]),
    "studio": ("About the studio", False, [
        field("title", "Heading", 120), field("description", "About the studio", 2400, "textarea"),
        field("team_title", "Team heading", 120), field("team_note", "Team introduction", 600, "textarea")]),
    "team": ("Public team profiles", True, [
        field("name", "Public display name", 100), field("role", "Role", 100),
        field("bio", "Public biography", 600, "textarea", False), field("image", "Approved portrait URL", 500, "image", False)]),
    "community": ("Community & recruitment", False, [
        field("title", "Heading", 120), field("description", "Community introduction", 1600, "textarea"),
        field("recruitment_title", "Recruitment heading", 120), field("recruitment_body", "Recruitment information", 1600, "textarea"),
        field("recruitment_url", "Application link (optional)", 500, "url", False),
        field("recruitment_button", "Application button label", 60, "text", False)]),
    "links": ("Community links", True, [
        field("label", "Link title", 80), field("url", "HTTPS URL", 500, "url")]),
}
DEFAULT_CONTENT = {
    "settings": {
        "brand": "Majikku",
        "site_description": "Majikku is an independent game development team creating original worlds and experiences. Our first fantasy action RPG is in early development.",
        "game_label": "Our Game", "development_label": "Development",
        "studio_label": "About Us", "community_label": "Community",
        "discord_url": "https://discord.com/invite/yMDBmnQCYd",
        "contact_email": "support@majikku.org",
        "footer": "Independent game development. Creating worlds worth exploring."},
    "home": {
        "eyebrow": "MAJIKKU",
        "title": "Creating worlds worth exploring.",
        "tagline": "Independent game development",
        "description": "We are an independent game development team dedicated to crafting immersive worlds, meaningful gameplay, and memorable experiences.",
        "hero_image": "/static/studio-hero.webp",
        "image_caption": "Illustrative concept art · Not in-game footage",
        "game_button": "Explore our game", "dev_button": "Follow development",
        "intro_title": "Our vision",
        "intro_body": "We believe great games invite players to discover, experiment and make their own stories. Our distributed team is working together to build original experiences, one thoughtful step at a time."},
    "game": {
        "title": "Our upcoming fantasy RPG",
        "status": "Early development · Unannounced title",
        "tagline": "A new world. Your own adventure.",
        "description": "Our first game is an original standalone third-person fantasy action RPG in early development. Our design focuses on exploration, expressive combat and meaningful character progression. We will share further details as development progresses.",
        "world_title": "A world shaped by elemental power",
        "world_body": "We are exploring distinct character origins, original regions, and a story that unfolds through chapters. The world and its inhabitants are still being developed.",
        "image": "", "image_caption": ""},
    "features": [
        {"title": "Elemental combat", "body": "Our design explores weapon attacks and elemental abilities that allow different approaches to combat."},
        {"title": "Meaningful progression", "body": "Choose an origin, develop skills and build a character around your preferred playstyle."},
        {"title": "Exploration & story", "body": "Discover original locations, stories, quests and encounters as the world grows."},
        {"title": "Solo-first adventure", "body": "Designed around offline solo play, with optional cooperative play a development goal subject to prototyping."}],
    "development": {
        "title": "Behind the development",
        "description": "Follow our journey through approved development diaries, news and updates as we build our first original game.",
        "roadmap_title": "Roadmap",
        "roadmap_note": "Roadmap coming soon! We will share public milestones when we are ready."},
    "milestones": [],
    "updates": [],
    "media": [],
    "studio": {
        "title": "Meet Majikku",
        "description": "Majikku is a distributed independent game development team working together to create original worlds and memorable gameplay. We are focused on building a strong foundation for our first game.",
        "team_title": "The people behind the project",
        "team_note": "Our public team profiles will be shared as they are approved."},
    "team": [],
    "community": {
        "title": "Be part of the journey",
        "description": "Join the Majikku community to follow development, connect with the team and be part of our journey.",
        "recruitment_title": "Contribute to Majikku",
        "recruitment_body": "Follow our community channels for future opportunities to contribute. Open positions and application details will be announced when available.",
        "recruitment_url": "", "recruitment_button": "View opportunities"},
    "links": [],
}
MAX_ROWS = 40
MAX_BYTES = 450_000
def defaults():
    return deepcopy(DEFAULT_CONTENT)

def valid_url(value, image=False):
    if any(ord(c)<33 or ord(c)==127 for c in value) or "\\" in value:
        return False
    if image and re.fullmatch(r"/static/[A-Za-z0-9_./-]+", value):
        return all(part not in (".","..","") for part in value[1:].split("/"))
    try:
        p=urlsplit(value)
        return p.scheme=="https" and bool(p.hostname) and p.username is None and p.password is None
    except ValueError:
        return False

def validate_section(key, value):
    label, repeated, fields = SECTIONS[key]
    rows = value if repeated else [value]
    if not isinstance(rows,list) or len(rows)>MAX_ROWS:
        raise ValueError(f"{label}: at most {MAX_ROWS} entries.")
    result=[]
    for row in rows:
        if not isinstance(row,dict) or set(row)!={f[0] for f in fields}:
            raise ValueError(f"{label}: invalid fields.")
        item={}
        for name,field_label,limit,kind,required in fields:
            v=row[name]
            if not isinstance(v,str):
                raise ValueError(f"{field_label}: expected text.")
            v=v.strip()
            if (required and not v) or len(v)>limit or "\x00" in v:
                raise ValueError(f"{field_label}: {'required, ' if required else ''}maximum {limit} characters.")
            if v:
                if kind in ("url","image") and not valid_url(v,kind=="image"):
                    raise ValueError(f"{field_label}: use a valid HTTPS URL" + (" or /static/ image path." if kind=="image" else "."))
                if kind=="email" and not re.fullmatch(r"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}",v):
                    raise ValueError("Invalid contact email.")
                if kind=="slug" and not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*",v):
                    raise ValueError("Use a lowercase URL slug.")
                if kind=="date":
                    try:
                        if date.fromisoformat(v).isoformat()!=v: raise ValueError()
                    except ValueError: raise ValueError("Use YYYY-MM-DD.")
            item[name]=v
        result.append(item)
    if key=="updates" and len({r["slug"] for r in result})!=len(result):
        raise ValueError("Article URL slugs must be unique.")
    return result if repeated else result[0]

def validate_document(document):
    if not isinstance(document,dict) or set(document)!=set(SECTIONS):
        raise ValueError("Invalid content document.")
    result={key:validate_section(key,document[key]) for key in SECTIONS}
    if len(json.dumps(result,ensure_ascii=False).encode())>MAX_BYTES:
        raise ValueError("Website content exceeds the storage limit.")
    return result

def decode(raw):
    return validate_document(json.loads(raw))
