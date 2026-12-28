import os
import mysql.connector
from flask import abort, current_app, render_template, url_for
from site_content import defaults, decode

def public_content():
    """Only query the single published snapshot, using separate SELECT-only credentials."""
    user = os.getenv("WEBSITE_CMS_READ_USER", "")
    if not user:
        return defaults()
    try:
        database = os.getenv("WEBSITE_CMS_DB", "majikkuo_public")
        if not database or database.casefold() == "majikkuo_staff":
            raise ValueError("Configure the separate public content database")
        cn = mysql.connector.connect(host=os.getenv("WEBSITE_CMS_HOST", "localhost"),
            port=int(os.getenv("WEBSITE_CMS_PORT", "3306")), user=user,
            password=os.environ["WEBSITE_CMS_READ_PASSWORD"],
            database=database, connection_timeout=5)
        try:
            cur = cn.cursor()
            cur.execute("SELECT content FROM website_publication WHERE id=1")
            row = cur.fetchone()
            cur.close()
            if not row:
                raise ValueError("No publication")
            return defaults() if row[0] is None else decode(row[0])
        finally:
            cn.close()
    except (mysql.connector.Error, ValueError, KeyError):
        current_app.logger.exception("Website published content unavailable")
        abort(503)

def render_site(content, page, slug=None, *, preview=False):
    if page not in {"home","game","development","studio","community","article"}:
        abort(404)
    article=next((a for a in content["updates"] if a["slug"]==slug),None) if page=="article" else None
    if page=="article" and article is None:
        abort(404)
    titles={"home":content["home"]["title"],"game":content["game"]["title"],
        "development":content["development"]["title"],"studio":content["studio"]["title"],
        "community":content["community"]["title"],"article":article["title"] if article else ""}
    def site_link(target, article_slug=None):
        if preview:
            return url_for("website_preview",page=target,slug=article_slug) if article_slug else url_for("website_preview",page=target)
        return url_for("studio_article",slug=article_slug) if target=="article" else url_for({"home":"home","game":"studio_game","development":"studio_development","studio":"studio_about","community":"studio_community"}[target])
    def asset_url(value):
        if preview and value.startswith("/static/") and value!="/static/studio-hero.webp":
            return "https://majikku.org"+value
        return value
    return render_template("studio_site.html",c=content,page=page,article=article,
        page_title=titles[page],site_link=site_link,asset_url=asset_url,preview=preview)
