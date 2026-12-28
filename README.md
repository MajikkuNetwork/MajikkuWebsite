# Majikku — Studio website

Independent studio website for Majikku and its unannounced fantasy RPG. This branch updates the public homepage and adds the game, development, article, studio and community pages. The legacy staff-only development endpoints and historical announcement database are preserved; public visitors can use the new studio pages without login.

## Content management

The Staff Hub keeps drafts and revision history in its private database. Create the separate cPanel database `majikkuo_public` and apply the Staff Hub migration `migrations/website_publication.sql` there. Give a separate MySQL user SELECT only on that public-content database. Give the Staff Hub database user SELECT and UPDATE there, in addition to its existing private-database privileges. Both databases must be on the same MySQL server to support atomic publication. Never grant the public reader access to the staff database. Keep this credential distinct from both existing apps' database credentials.

Add to the public application's existing .env:
```dotenv
STAFF_ONLY_MODE=true
WEBSITE_CMS_HOST=localhost
WEBSITE_CMS_PORT=3306
WEBSITE_CMS_DB=majikkuo_public
WEBSITE_CMS_READ_USER=majikkuo_webreader
WEBSITE_CMS_READ_PASSWORD=REPLACE_WITH_THE_NEW_USER_PASSWORD
```

Restart Passenger after deployment: `mkdir -p tmp && touch tmp/restart.txt`. Do not commit credentials. With no read user configured the bundled content displays but staff changes do not propagate. With the reader configured, an unavailable/invalid publication returns 503 rather than displaying a stale or unapproved snapshot. The initial NULL publication displays the bundled starter content until an authorized staff member publishes it.

Test /, /our-game, /development, /about and /community as a signed-out visitor. Open an article after publishing one. Test old restricted endpoints, links, and structured draft / publish / restore flow through the staff app. Public rendering escapes CMS text; raw HTML and direct uploads are intentionally not supported. The hero is generated illustrative concept art, not gameplay. Existing legal documents and legacy announcements have not been rewritten or migrated; review those separately.

The shared content contract `site_content.py` and public-rendering template must stay synchronized with MajikkuStaffWebsite.
