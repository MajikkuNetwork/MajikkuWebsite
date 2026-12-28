from flask import Flask, redirect, request, render_template, session, url_for, jsonify, send_from_directory
import requests
import os
import time
import mysql.connector 
from dotenv import load_dotenv
import secrets
import hashlib
import base64
from urllib.parse import urlencode
from functools import wraps

# Load sensitive info from .env file
load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", os.urandom(24))

# --- CONFIGURATION ---
CLIENT_ID = os.getenv("CLIENT_ID")
CLIENT_SECRET = os.getenv("CLIENT_SECRET")
BOT_TOKEN = os.getenv("BOT_TOKEN")
GUILD_ID = os.getenv("GUILD_ID")

# Development branch defaults to restricted access.
STAFF_ONLY_MODE = os.getenv("STAFF_ONLY_MODE", "true").strip().lower() not in {"0", "false", "no", "off"}
HYTALE_LOGIN_ENABLED = os.getenv("HYTALE_LOGIN_ENABLED", "false").strip().lower() in {"1", "true", "yes", "on"}
STORE_ENABLED = os.getenv("STORE_ENABLED", "false").strip().lower() in {"1", "true", "yes", "on"}

# Shared Majikku identity/game database.
GENERAL_DB = os.getenv("MYSQL_GENERAL_DB", "majikkuo_general")

# Webhooks
DISCORD_WEBHOOK_URL = os.getenv("DISCORD_WEBHOOK_URL") 
APPEALS_WEBHOOK_URL = os.getenv("APPEALS_WEBHOOK_URL") 

REDIRECT_URI = os.getenv("REDIRECT_URI")
API_ENDPOINT = 'https://discord.com/api/v10'
# --- HYTALE OAUTH ---
HYTALE_CLIENT_ID = os.getenv("HYTALE_CLIENT_ID")
HYTALE_CLIENT_SECRET = os.getenv("HYTALE_CLIENT_SECRET")
HYTALE_REDIRECT_URI = os.getenv(
    "HYTALE_REDIRECT_URI",
    "https://majikku.org/auth/hytale/callback"
)

HYTALE_ISSUER = "https://connect.accounts.hytale.com"
HYTALE_AUTH_URL = f"{HYTALE_ISSUER}/oauth2/auth"
HYTALE_TOKEN_URL = f"{HYTALE_ISSUER}/oauth2/token"
HYTALE_USERINFO_URL = f"{HYTALE_ISSUER}/userinfo"

HYTALE_SCOPES = [
    "openid",
    "hytale:profile",
    "account:game_ownership"
]

# --- ROLE IDS / WEBSITE PERMISSIONS ---
# These defaults match the Majikku Discord roles. Every value can be overridden in .env.
ROLE_IDS = {
    "owner": os.getenv("ROLE_OWNER", "1207778262378487918"),
    "sysadmin": os.getenv("ROLE_SYSADMIN", "1489438232042016999"),
    "staffmanager": os.getenv("ROLE_STAFF_MANAGER", "1207778271811346482"),
    "admin": os.getenv("ROLE_ADMIN", "1207778264819572836"),
    "lead": os.getenv("ROLE_LEAD", "1452499232849268767"),
    "leaddev": os.getenv("ROLE_LEAD_DEV", "1207778273166098502"),
    "leadcoord": os.getenv("ROLE_LEAD_COORD", "1207778273791184927"),
    "eventcoord": os.getenv("ROLE_EVENT_COORD", "1392535922331095051"),
    "socialcoord": os.getenv("ROLE_SOCIAL_COORD", "1392535907965341806"),
    "leadstory": os.getenv("ROLE_LEAD_STORY", "1452004814375616765"),
    "story": os.getenv("ROLE_STORY", "1452004927441342616"),
    "wikieditor": os.getenv("ROLE_WIKI_EDITOR", "1454631225309401269"),
    "dev": os.getenv("ROLE_DEV", "1207778264190292052"),
    "jrdev": os.getenv("ROLE_JR_DEV", "1392535924918714408"),
    "srmod": os.getenv("ROLE_SR_MOD", "1207778265008439467"),
    "mod": os.getenv("ROLE_MOD", "1207778265931055204"),
    "helper": os.getenv("ROLE_HELPER", "1207778266572918904"),
}

ALL_WEBSITE_PERMISSIONS = {
    "admin.access", "lookup.players", "lookup.reports", "lookup.applications",
    "lookup.appeals", "lookup.punishments", "content.announcements",
    "content.events", "wiki.edit", "wiki.publish", "wiki.review",
    "staff.view", "audit.view", "admin.settings", "admin.permissions"
}

ROLE_PERMISSIONS = {
    "owner": ALL_WEBSITE_PERMISSIONS,
    "sysadmin": ALL_WEBSITE_PERMISSIONS,
    "admin": ALL_WEBSITE_PERMISSIONS,
    "lead": {"admin.access","lookup.players","lookup.reports","lookup.applications","lookup.appeals","lookup.punishments","staff.view","audit.view"},
    "staffmanager": {"admin.access","lookup.players","lookup.reports","lookup.applications","lookup.appeals","lookup.punishments","staff.view","audit.view"},
    "srmod": {"admin.access","lookup.players","lookup.reports","lookup.applications","lookup.appeals","lookup.punishments"},
    "mod": {"admin.access","lookup.players","lookup.reports","lookup.appeals","lookup.punishments"},
    "helper": {"admin.access","lookup.players","lookup.reports"},
    "leadcoord": {"admin.access","lookup.applications","content.announcements","content.events"},
    "eventcoord": {"admin.access","content.events"},
    "socialcoord": {"admin.access","content.announcements"},
    "leadstory": {"admin.access","wiki.edit","wiki.publish","wiki.review"},
    "story": {"admin.access","wiki.edit"},
    "wikieditor": {"admin.access","wiki.edit"},
    "leaddev": {"admin.access","lookup.players","audit.view"},
    "dev": {"admin.access"},
    "jrdev": {"admin.access"},
}

# --- INITIAL DATA ---
INITIAL_WIKI_DATA = {
    "getting-started": {"title": "Getting Started", "category": "General", "content": "<h3>Welcome!</h3>"},
    "races": {"title": "Races", "category": "Lore", "content": "<h3>The Kweebecs</h3>"}
}

LEGAL_DATA = {
    "tos": {
        "title": "Terms of Service",
        "content": """
            <p><strong>Last Updated:</strong> 12/23/2026</p>

            <h3>1. Acceptance of Terms</h3>
            <p>By accessing or using Majikku Network ("Majikku," "we," "our," or "us"), including our game servers, website, Discord community, online store, and other associated services (collectively, the "Services"), you agree to be bound by these Terms of Service.</p>
            <p>These Terms should be read alongside our <a href="/legal/privacy">Privacy Policy</a>, <a href="/legal/refund">Refund Policy</a>, <a href="/rules">Community Rules</a>, and any additional policies applicable to specific Services.</p>
            <p>If you do not agree to these Terms, you may not access or use the Services.</p>

            <h3>2. Eligibility and Age Requirements</h3>
            <p>You must be at least 13 years of age, or the applicable minimum age required in your jurisdiction, whichever is higher, to access Majikku Network.</p>
            <p>If you are under the age of legal majority in your jurisdiction, you must obtain permission from a parent or legal guardian where required by applicable law.</p>
            <p>Users under the age of legal majority must obtain appropriate parental or guardian authorization before completing purchases.</p>
            <p>Users must also satisfy any applicable age and eligibility requirements imposed by Hytale, Discord, and other third-party platforms used to access our Services.</p>

            <h3>3. Account Registration and Responsibility</h3>
            <p>Certain features of Majikku Network may require authentication through Discord, Hytale, or other supported authentication providers.</p>
            <p>You are responsible for:</p>
            <ul>
                <li>Maintaining the security of your accounts and authentication credentials.</li>
                <li>Providing accurate information when required.</li>
                <li>Protecting your linked accounts against unauthorized access.</li>
                <li>Promptly notifying Majikku Network of suspected account compromises.</li>
                <li>Ensuring that your use of the Services complies with these Terms.</li>
            </ul>
            <p>Users must not impersonate other individuals, misrepresent their identity, or access accounts without authorization.</p>
            <p>Account owners may be held responsible for activity conducted through their accounts, subject to reasonable consideration of unauthorized access and applicable law.</p>

            <h3>4. User Conduct and Community Rules</h3>
            <p>All users must comply with Majikku Network's official <a href="/rules">Community Rules</a> and any additional rules applicable to specific game modes, events, or Services.</p>
            <p>Users agree <strong>NOT</strong> to:</p>
            <ul>
                <li>Use cheats, exploits, unauthorized modifications, or third-party software to gain an unfair advantage.</li>
                <li>Harass, threaten, discriminate against, or abuse other players or staff members.</li>
                <li>Engage in bullying, targeted harassment, or malicious behavior.</li>
                <li>Publish or distribute another individual's private information without authorization.</li>
                <li>Attempt to crash, overload, disrupt, or interfere with our infrastructure.</li>
                <li>Exploit vulnerabilities or intentionally bypass security measures.</li>
                <li>Engage in fraudulent transactions, scams, or deceptive activities.</li>
                <li>Impersonate staff members, administrators, or other users.</li>
                <li>Evade account restrictions, punishments, or bans.</li>
                <li>Abuse reporting, appeal, application, or support systems.</li>
                <li>Distribute malicious software, harmful links, or unauthorized advertisements.</li>
                <li>Engage in conduct that violates applicable laws or regulations.</li>
            </ul>
            <p>Suspected vulnerabilities and exploits should be reported through our official reporting or support channels rather than used for personal advantage.</p>

            <h3>5. Moderation and Enforcement</h3>
            <p>Majikku Network reserves the right to investigate suspected violations of these Terms, community rules, and applicable policies.</p>
            <p>Authorized staff members may take appropriate enforcement actions, including:</p>
            <ul>
                <li>Verbal or recorded warnings.</li>
                <li>Temporary or permanent communication restrictions.</li>
                <li>Removal of improperly obtained items or benefits.</li>
                <li>Temporary or permanent gameplay restrictions.</li>
                <li>Temporary or permanent account suspensions.</li>
                <li>Restrictions across associated Majikku Network Services.</li>
            </ul>
            <p>Enforcement decisions may consider the severity of the violation, previous moderation history, available evidence, and risks to the community or infrastructure.</p>
            <p>Immediate restrictions may be imposed without prior notice when reasonably necessary to protect users, staff, or the Services.</p>

            <h3>6. Punishment Appeals</h3>
            <p>Eligible moderation actions may be appealed through Majikku Network's official punishment appeal system.</p>
            <p><strong>Ban Appeals:</strong> Appeals are reviewed at the discretion of authorized moderation personnel, Senior Moderators, and the Leadership Team.</p>
            <p>Submitting an appeal does not guarantee that a punishment will be reduced or overturned.</p>
            <p>Certain severe violations, including confirmed payment fraud, significant security threats, or repeated serious misconduct, may result in restrictions designated as non-appealable.</p>
            <p>Majikku Network reserves the right to reject abusive, fraudulent, repetitive, or intentionally misleading appeals.</p>
            <p>Nothing in this section restricts rights or remedies available under applicable law.</p>

            <h3>7. Reports, Applications, and Support Submissions</h3>
            <p>Users may submit player reports, bug reports, punishment appeals, staff applications, content creator applications, and other support requests through authorized channels.</p>
            <p>Users agree to provide information that is accurate to the best of their knowledge and must not knowingly submit false evidence or misleading claims.</p>
            <p>Submitting a report, application, or request does not guarantee a particular outcome, response time, or acceptance.</p>
            <p>Information submitted through these systems may be reviewed and retained by authorized staff members in accordance with our <a href="/legal/privacy">Privacy Policy</a>.</p>

            <h3>8. Digital Goods and Purchases</h3>
            <p>Majikku Network may offer digital goods and services through its official online store or other authorized purchasing platforms.</p>
            <p>All purchases are subject to our <a href="/legal/refund">Refund Policy</a> and any applicable third-party payment provider terms.</p>
            <p>Purchasing digital content grants a limited, non-exclusive, non-transferable, and revocable license to access the purchased content within the Services.</p>
            <p>Digital goods, ranks, virtual currencies, and gameplay benefits:</p>
            <ul>
                <li>Do not constitute personal property or ownership of Majikku Network.</li>
                <li>Have no real-world monetary value outside the Services.</li>
                <li>May not be sold, transferred, or exchanged for real-world currency without express authorization.</li>
                <li>Remain subject to community rules, moderation policies, and applicable gameplay restrictions.</li>
            </ul>
            <p>Purchases do not grant immunity from moderation or preferential treatment in enforcement decisions.</p>

            <h3>9. Virtual Items and Gameplay Progression</h3>
            <p>Player progression, characters, inventories, statistics, virtual currencies, guilds, and other gameplay-related data exist as part of the Services.</p>
            <p>Majikku Network reserves the right to modify gameplay mechanics, rebalance content, correct errors, remove improperly obtained items, and perform necessary data adjustments.</p>
            <p>Server resets, rollbacks, updates, technical failures, or maintenance may result in changes to or loss of gameplay progression.</p>
            <p>Where reasonably possible, Majikku Network will attempt to minimize unnecessary disruption and data loss.</p>

            <h3>10. Intellectual Property</h3>
            <p>Majikku Network's original branding, logos, website content, custom software, artwork, designs, storylines, and other original materials are owned by Majikku Network or their respective rights holders.</p>
            <p>Users may not reproduce, redistribute, sell, modify, or commercially exploit protected materials without appropriate authorization, except where permitted by applicable law or an applicable license.</p>
            <p>Third-party trademarks, assets, software, and intellectual property remain the property of their respective owners.</p>
            <p><strong>Non-Affiliation Disclaimer:</strong> Majikku Network is an independent community and is not officially affiliated with, endorsed by, sponsored by, or operated by Hytale, Hypixel Studios, Discord, or their respective owners.</p>

            <h3>11. User-Generated Content</h3>
            <p>Users may create or submit content through the Services, including messages, builds, screenshots, suggestions, reports, and other community contributions.</p>
            <p>Users retain any intellectual property rights they hold in their original content.</p>
            <p>By submitting content through the Services, users grant Majikku Network a non-exclusive, worldwide, royalty-free license to store, reproduce, display, and process that content to the extent reasonably necessary to operate, moderate, and maintain the Services.</p>
            <p>Users are responsible for ensuring that submitted content does not infringe upon the rights of others or violate applicable laws.</p>
            <p>Majikku Network reserves the right to remove content that violates these Terms or community rules.</p>

            <h3>12. Third-Party Services</h3>
            <p>Majikku Network relies on third-party services for certain functionality, including authentication, community communications, infrastructure, and payment processing.</p>
            <p>Use of these services may be subject to separate terms of service and privacy policies.</p>
            <p>Majikku Network is not responsible for the independent actions, policies, availability, or security practices of third-party services beyond its reasonable control.</p>

            <h3>13. Privacy and Data Protection</h3>
            <p>Our collection, processing, storage, and disclosure of personal information are governed by our <a href="/legal/privacy">Privacy Policy</a>.</p>
            <p>Users are encouraged to review the Privacy Policy to understand how their information is handled and how to exercise applicable privacy rights.</p>

            <h3>14. Service Availability and Changes</h3>
            <p>Majikku Network strives to provide a reliable and enjoyable experience but does not guarantee uninterrupted, error-free, or permanent availability of the Services.</p>
            <p>The Services may be temporarily or permanently modified, restricted, suspended, or discontinued due to:</p>
            <ul>
                <li>Scheduled or emergency maintenance.</li>
                <li>Software updates and technical issues.</li>
                <li>Security incidents.</li>
                <li>Infrastructure or hosting limitations.</li>
                <li>Changes to third-party services.</li>
                <li>Operational or financial circumstances.</li>
                <li>Other events outside our reasonable control.</li>
            </ul>
            <p>Majikku Network reserves the right to introduce, modify, or remove features, game modes, content, and Services, subject to applicable law.</p>

            <h3>15. Disclaimer of Warranties</h3>
            <p>To the maximum extent permitted by applicable law, the Services are provided on an <strong>"AS IS"</strong> and <strong>"AS AVAILABLE"</strong> basis.</p>
            <p>Majikku Network makes no guarantees regarding uninterrupted availability, error-free operation, compatibility, preservation of gameplay data, or the suitability of the Services for a particular purpose.</p>
            <p>Nothing in these Terms excludes warranties, guarantees, or consumer rights that cannot lawfully be excluded.</p>

            <h3>16. Limitation of Liability</h3>
            <p>To the maximum extent permitted by applicable law, Majikku Network and its operators, administrators, staff members, and authorized representatives shall not be liable for indirect, incidental, special, or consequential damages arising from the use of or inability to use the Services.</p>
            <p>This may include losses resulting from:</p>
            <ul>
                <li>Server downtime or interruptions.</li>
                <li>Loss of gameplay progression or virtual items.</li>
                <li>Unauthorized access outside our reasonable control.</li>
                <li>Third-party service failures.</li>
                <li>Technical errors or software incompatibilities.</li>
                <li>Lawful enforcement of community rules.</li>
            </ul>
            <p>To the extent permitted by applicable law, Majikku Network's aggregate liability arising from the Services shall not exceed the greater of $100 USD or the amount paid directly by the affected user for Majikku Network Services during the twelve months preceding the event giving rise to the claim.</p>
            <p>Nothing in these Terms excludes or limits liability for fraud, willful misconduct, or any other liability that cannot lawfully be excluded or limited.</p>

            <h3>17. Account Suspension and Termination</h3>
            <p>Majikku Network reserves the right to suspend or terminate access to its Services when reasonably necessary, including for:</p>
            <ul>
                <li>Violations of these Terms or community rules.</li>
                <li>Fraudulent or unlawful activity.</li>
                <li>Security threats.</li>
                <li>Abuse of staff members or other users.</li>
                <li>Attempts to circumvent moderation actions.</li>
                <li>Legal or regulatory requirements.</li>
                <li>Discontinuation of the Services.</li>
            </ul>
            <p>Users may voluntarily discontinue their use of Majikku Network at any time.</p>
            <p>Termination does not automatically remove moderation records, transaction records, or other information that may lawfully be retained under our <a href="/legal/privacy">Privacy Policy</a>.</p>

            <h3>18. Governing Law and Dispute Resolution</h3>
            <p>These Terms shall be governed by and interpreted in accordance with the laws of the Commonwealth of Massachusetts and applicable federal laws of the United States, without regard to conflict-of-law principles.</p>
            <p>Users are encouraged to contact Majikku Network directly to attempt to resolve disputes informally before pursuing formal legal action.</p>
            <p>Where legally permitted, disputes that cannot be resolved informally shall be subject to the jurisdiction of the appropriate state or federal courts located in Massachusetts, United States.</p>
            <p>Nothing in this section deprives users of mandatory consumer protections, jurisdictional rights, or other legal remedies available under the laws of their place of residence.</p>

            <h3>19. Severability and Waiver</h3>
            <p>If any provision of these Terms is determined to be invalid, unlawful, or unenforceable, the remaining provisions shall continue in effect to the extent permitted by law.</p>
            <p>Failure by Majikku Network to enforce a provision of these Terms on a particular occasion does not constitute a permanent waiver of that provision.</p>

            <h3>20. Changes to These Terms</h3>
            <p>Majikku Network reserves the right to update these Terms to reflect changes in its Services, operational requirements, or applicable laws.</p>
            <p>Updated Terms will be published on our website with a revised "Last Updated" date.</p>
            <p>Reasonable notice of material changes will be provided where appropriate or legally required.</p>
            <p>Continued use of the Services following the effective date of updated Terms constitutes acceptance to the extent permitted by applicable law. Where affirmative consent is legally required, it will be obtained separately.</p>

            <h3>21. Contact Information</h3>
            <p>For questions or concerns regarding these Terms of Service, please contact:</p>
            <p>
                <strong>Majikku Network</strong><br>
                Website: <a href="https://majikku.org">majikku.org</a><br>
                Email: <a href="mailto:support@majikku.org">support@majikku.org</a>
            </p>
        """
    },
    "privacy": {
        "title": "Privacy Policy",
        "content": """
            <p><strong>Last Updated:</strong> 12/23/2026</p>

            <h3>1. Introduction</h3>
            <p>Welcome to Majikku Network ("Majikku," "we," "our," or "us"). We are committed to respecting and protecting the privacy of our players, community members, and website visitors.</p>
            <p>This Privacy Policy explains how we collect, use, store, protect, and disclose information when you access or interact with our game servers, website, Discord community, online store, and other associated services (collectively, the "Services").</p>

            <h3>2. Information We Collect</h3>
            <p>Depending on how you interact with our Services, we may collect and process the following information:</p>

            <h4>Account and Identification Information</h4>
            <ul>
                <li>Discord user IDs, usernames, and profile information.</li>
                <li>Hytale player UUIDs and in-game usernames.</li>
                <li>Linked account information.</li>
                <li>Authentication information and OAuth2 tokens.</li>
                <li>Account registration and login timestamps.</li>
            </ul>

            <h4>Technical Information</h4>
            <ul>
                <li>Internet Protocol (IP) addresses.</li>
                <li>Browser and device information.</li>
                <li>Connection and session information.</li>
                <li>Server logs, error logs, and diagnostic information.</li>
                <li>Website cookies and authentication session identifiers.</li>
            </ul>

            <h4>Gameplay and Community Information</h4>
            <ul>
                <li>Player statistics, progression, achievements, and inventory information.</li>
                <li>In-game ranks, permissions, and rewards.</li>
                <li>Gameplay activity and relevant chat or command logs.</li>
                <li>Moderation history, including warnings, bans, mutes, and other disciplinary actions.</li>
                <li>Player reports, bug reports, punishment appeals, staff applications, and other support submissions.</li>
                <li>Communications submitted through our official support channels.</li>
            </ul>

            <h4>Purchase and Transaction Information</h4>
            <p>When purchases are made through our online store, we may receive and retain information necessary to fulfill purchases and maintain transaction records, including:</p>
            <ul>
                <li>Transaction identifiers.</li>
                <li>Purchased products and services.</li>
                <li>Purchase dates and amounts.</li>
                <li>Associated player accounts.</li>
                <li>Payment and delivery status.</li>
                <li>Billing or contact information made available by our payment providers.</li>
            </ul>
            <p>Payment information, including credit and debit card details, is processed by authorized third-party payment providers. Majikku Network does not directly collect or store full payment card information.</p>

            <h3>3. How We Use Your Information</h3>
            <p>We use collected information for legitimate operational, administrative, contractual, security, and community-related purposes, including:</p>
            <ul>
                <li><strong>Authentication:</strong> Allowing users to securely access our Services.</li>
                <li><strong>Account Linking:</strong> Connecting Discord accounts, Hytale accounts, and associated player profiles.</li>
                <li><strong>Gameplay:</strong> Maintaining player progression, statistics, inventories, and other gameplay functionality.</li>
                <li><strong>Moderation:</strong> Investigating reports, enforcing community rules, preventing ban evasion, and processing appeals.</li>
                <li><strong>Community Management:</strong> Processing staff applications, managing permissions, and administering community activities.</li>
                <li><strong>Purchases and Rewards:</strong> Delivering purchased digital goods, ranks, event rewards, and other benefits.</li>
                <li><strong>Customer Support:</strong> Responding to inquiries, reports, technical issues, and purchase-related concerns.</li>
                <li><strong>Security:</strong> Detecting unauthorized access, fraudulent activity, exploits, and threats to our infrastructure.</li>
                <li><strong>Service Improvement:</strong> Diagnosing technical issues and improving the functionality, reliability, and performance of our Services.</li>
                <li><strong>Legal Compliance:</strong> Fulfilling applicable legal, regulatory, and financial obligations.</li>
            </ul>
            <p>Where required by applicable law, we process personal information based on consent, contractual necessity, legitimate interests, or legal obligations.</p>

            <h3>4. Cookies and Session Technologies</h3>
            <p>Our website may use cookies and similar technologies to maintain authentication sessions, remember user preferences, protect against unauthorized access, and provide essential website functionality.</p>
            <p>Users may manage or disable cookies through their browser settings. However, disabling essential cookies may prevent certain features, including account authentication, from functioning correctly.</p>
            <p>Where legally required, we will obtain consent before using non-essential cookies or similar tracking technologies.</p>

            <h3>5. Data Sharing and Third-Party Services</h3>
            <p>Majikku Network does not sell, rent, or trade personal information.</p>
            <p>We may disclose limited information to authorized third parties when necessary to operate our Services, including:</p>
            <ul>
                <li>Discord for authentication and community integration.</li>
                <li>Hytale and its associated authentication services.</li>
                <li>Website, game server, and database hosting providers.</li>
                <li>Infrastructure, security, and content delivery providers.</li>
                <li>Authorized payment processors and storefront providers.</li>
                <li>Authorized staff members who require access to perform their responsibilities.</li>
                <li>Government authorities or law enforcement when disclosure is legally required.</li>
            </ul>
            <p>Third-party services may process information according to their own privacy policies. We encourage users to review the applicable policies of any third-party services they use.</p>
            <p>We may also use or disclose aggregated or anonymized information that cannot reasonably be used to identify individual users.</p>

            <h3>6. Data Retention</h3>
            <p>We retain personal information only for as long as reasonably necessary to provide our Services, maintain account functionality, enforce community rules, resolve disputes, protect our infrastructure, and comply with applicable legal obligations.</p>
            <p>Certain information, including moderation records, security logs, and transaction records, may be retained after an account becomes inactive or is deleted when reasonably necessary for fraud prevention, community safety, legal compliance, or the establishment and defense of legal claims.</p>
            <p>Information that is no longer required will be deleted or anonymized in accordance with applicable law and our operational requirements.</p>

            <h3>7. Data Security</h3>
            <p>We implement reasonable technical and organizational safeguards designed to protect personal information against unauthorized access, disclosure, alteration, loss, or destruction.</p>
            <p>Access to sensitive information is restricted to authorized individuals with a legitimate operational need.</p>
            <p>Although we take reasonable precautions to protect user information, no method of electronic transmission or storage is completely secure. We cannot guarantee absolute security.</p>

            <h3>8. Children's Privacy</h3>
            <p>Majikku Network's Services are intended for individuals who are at least 13 years of age, or the applicable minimum age required in their jurisdiction, whichever is higher.</p>
            <p>We do not knowingly collect personal information from children under the applicable minimum age.</p>
            <p>Individuals under the age of legal majority must obtain permission from a parent or legal guardian where required by applicable law.</p>
            <p>If we become aware that personal information has been collected from a child in violation of applicable privacy laws, we will take appropriate steps to restrict access and remove that information, subject to applicable legal requirements.</p>
            <p>Parents or legal guardians who believe their child's information has been collected improperly may contact us at <a href="mailto:support@majikku.org">support@majikku.org</a>.</p>

            <h3>9. Your Privacy Rights</h3>
            <p>Depending on your jurisdiction, including under applicable United States, European Union, and United Kingdom privacy laws, you may have the right to:</p>
            <ul>
                <li>Request access to personal information we maintain about you.</li>
                <li>Request correction of inaccurate or incomplete information.</li>
                <li>Request deletion of your personal information.</li>
                <li>Request restriction of certain processing activities.</li>
                <li>Object to certain uses of your personal information.</li>
                <li>Request a portable copy of eligible personal information.</li>
                <li>Withdraw consent where processing is based on consent.</li>
                <li>Lodge a complaint with an applicable data protection authority.</li>
            </ul>
            <p>Requests may be subject to identity verification and applicable legal exceptions.</p>
            <p>Deleting personal information may result in the loss of account functionality, linked accounts, gameplay progression, or access to certain Services.</p>
            <p>Submitting a deletion request does not automatically require the removal of information that we are legally permitted or required to retain.</p>
            <p>Privacy-related requests may be submitted to <a href="mailto:support@majikku.org">support@majikku.org</a>.</p>

            <h3>10. International Data Transfers</h3>
            <p>Majikku Network operates from the United States. Our infrastructure and third-party service providers may process or store information in other jurisdictions.</p>
            <p>Where applicable, we will implement legally required safeguards for international transfers of personal information.</p>

            <h3>11. Changes to This Privacy Policy</h3>
            <p>We may update this Privacy Policy to reflect changes to our Services, operational practices, or applicable legal requirements.</p>
            <p>Updated versions will be published on our website with a revised "Last Updated" date.</p>
            <p>Where required by law, we will provide additional notice or obtain consent before implementing material changes.</p>

            <h3>12. Contact Information</h3>
            <p>For questions, concerns, or requests regarding this Privacy Policy or the handling of your personal information, please contact:</p>
            <p>
                <strong>Majikku Network</strong><br>
                Website: <a href="https://majikku.org">majikku.org</a><br>
                Email: <a href="mailto:support@majikku.org">support@majikku.org</a>
            </p>
        """
    },
    "refund": {
        "title": "Refund Policy",
        "content": """
            <p><strong>Last Updated:</strong> 12/23/2026</p>

            <h3>1. Introduction</h3>
            <p>This Refund Policy governs purchases made through the official Majikku Network store and any other authorized purchasing platforms operated on behalf of Majikku Network.</p>
            <p>By completing a purchase, you acknowledge that you have reviewed and agreed to this Refund Policy, our <a href="/legal/tos">Terms of Service</a>, and any applicable terms imposed by our authorized payment or storefront providers.</p>
            <p>Nothing in this policy limits any non-waivable rights provided under applicable consumer protection laws.</p>

            <h3>2. Digital Goods and Services</h3>
            <p>All products offered through Majikku Network are digital goods or services. These may include, but are not limited to:</p>
            <ul>
                <li>In-game ranks.</li>
                <li>Cosmetic items.</li>
                <li>Virtual currencies.</li>
                <li>In-game items and rewards.</li>
                <li>Gameplay-related benefits.</li>
                <li>Other digital content and services.</li>
            </ul>
            <p>Purchases grant a limited, non-exclusive, non-transferable, and revocable license to access or use the purchased digital content within Majikku Network.</p>
            <p>Purchases do not grant ownership of any portion of Majikku Network, its infrastructure, intellectual property, or underlying game systems.</p>
            <p>Digital goods have no real-world monetary value outside the Services and may not be exchanged for real-world currency except where expressly authorized or required by law.</p>

            <h3>3. Refund Eligibility</h3>
            <p>Except where required by applicable law or authorized under this policy, <strong>all purchases are considered final</strong> once the purchased digital goods or services have been successfully delivered.</p>
            <p>Refunds, returns, or exchanges are generally not provided for:</p>
            <ul>
                <li>Changes of mind.</li>
                <li>Accidental purchases caused by user error.</li>
                <li>Dissatisfaction with purchased content.</li>
                <li>Failure to use purchased benefits.</li>
                <li>Loss of interest in the Services.</li>
                <li>Account restrictions resulting from violations of our Terms of Service or community rules.</li>
                <li>Changes to gameplay mechanics, balancing, or digital content.</li>
            </ul>
            <p>Refund requests may be considered in circumstances involving:</p>
            <ul>
                <li>Duplicate transactions.</li>
                <li>Technical errors resulting in incorrect charges.</li>
                <li>Failure to deliver purchased digital goods.</li>
                <li>Unauthorized transactions.</li>
                <li>Material discrepancies between the advertised and delivered product.</li>
                <li>Other circumstances in which a refund is required by applicable law.</li>
            </ul>
            <p>Refund requests will be reviewed on a case-by-case basis.</p>

            <h3>4. Delivery of Digital Goods</h3>
            <p>Digital goods are generally delivered automatically following successful payment confirmation.</p>
            <p>Delivery may be delayed due to payment verification, technical issues, server maintenance, or circumstances outside our reasonable control.</p>
            <p>Users who do not receive their purchased goods should contact <a href="mailto:support@majikku.org">support@majikku.org</a> and provide the relevant transaction information.</p>
            <p>Majikku Network will make reasonable efforts to investigate and resolve delivery-related issues.</p>

            <h3>5. Chargebacks and Payment Disputes</h3>
            <p>Users experiencing purchase-related issues are encouraged to contact Majikku Network support before initiating a payment dispute so that we have an opportunity to investigate and resolve the issue.</p>
            <p>Majikku Network reserves the right to temporarily restrict access to disputed digital goods or associated account benefits while a payment dispute is being investigated.</p>
            <p>Fraudulent, abusive, or intentionally dishonest chargebacks may result in:</p>
            <ul>
                <li>Revocation of purchased digital goods and associated benefits.</li>
                <li>Suspension or <strong>permanent termination</strong> of the associated account.</li>
                <li>Restrictions on access to Majikku Network game servers, website, Discord community, and other Services.</li>
                <li>Submission of relevant transaction and account records to authorized payment processors for dispute resolution.</li>
            </ul>
            <p>Permanent restrictions resulting from confirmed payment fraud may be designated as <strong>non-appealable</strong>, subject to applicable law.</p>
            <p>Legitimate payment disputes and the lawful exercise of consumer protection rights will not, by themselves, be treated as fraudulent conduct.</p>

            <h3>6. Account Suspensions and Terminations</h3>
            <p>Purchasing digital goods does not exempt users from Majikku Network's <a href="/legal/tos">Terms of Service</a> or <a href="/rules">Community Rules</a>.</p>
            <p>Users who receive account restrictions, suspensions, or permanent bans as a result of their conduct are generally not entitled to refunds for previously delivered digital goods, except where required by applicable law.</p>

            <h3>7. Changes to Digital Goods</h3>
            <p>Majikku Network reserves the right to reasonably modify, rebalance, replace, or discontinue digital goods and associated benefits as necessary to maintain gameplay balance, comply with applicable requirements, or improve the Services.</p>
            <p>Where appropriate, replacement benefits or other remedies may be provided.</p>
            <p>This provision does not exclude remedies required by applicable consumer protection laws.</p>

            <h3>8. Service Discontinuation</h3>
            <p>Majikku Network does not guarantee that its Services, game servers, or digital goods will remain available indefinitely.</p>
            <p>In the event of a permanent closure or discontinuation of Services, refunds for previously delivered digital goods will generally not be provided, except where required by applicable law or where an applicable purchase agreement provides otherwise.</p>

            <h3>9. International Consumer Rights</h3>
            <p>Users may have additional refund, cancellation, or withdrawal rights under the laws of their jurisdiction.</p>
            <p>Where permitted by applicable law, users may expressly consent during checkout to the immediate delivery of digital content and acknowledge that doing so may result in the loss of an otherwise applicable statutory withdrawal right.</p>
            <p>Nothing in this Refund Policy overrides mandatory consumer protection rights.</p>

            <h3>10. Third-Party Payment Providers</h3>
            <p>Purchases may be processed through authorized third-party storefronts or payment providers.</p>
            <p>Transactions may also be subject to the applicable terms, refund procedures, and dispute resolution policies of those providers.</p>
            <p>Where a third-party provider acts as the merchant of record, refund requests may need to be processed directly through that provider.</p>

            <h3>11. Changes to This Refund Policy</h3>
            <p>Majikku Network reserves the right to update this Refund Policy.</p>
            <p>Updated versions will be published on our website with a revised "Last Updated" date.</p>
            <p>Changes will not retroactively remove rights associated with purchases already completed where prohibited by applicable law.</p>

            <h3>12. Contact Information</h3>
            <p>For purchase-related questions, missing digital goods, refund requests, or payment disputes, please contact:</p>
            <p>
                <strong>Majikku Network</strong><br>
                Website: <a href="https://majikku.org">majikku.org</a><br>
                Email: <a href="mailto:support@majikku.org">support@majikku.org</a>
            </p>
            <p>When contacting support, please include your in-game username, transaction identifier, and a description of the issue. Never include passwords or full payment card information.</p>
        """
    }
}

# --- DATABASE CONNECTION ---
def get_db_connection():
    return mysql.connector.connect(
        host=os.getenv("MYSQL_HOST"),
        user=os.getenv("MYSQL_USER"),
        password=os.getenv("MYSQL_PASSWORD"),
        database=os.getenv("MYSQL_DB"),
        collation='utf8mb4_general_ci'
    )

# --- INIT DATABASE ---
def init_mysql_db():
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # 1. Announcements
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS announcements (
                id INT AUTO_INCREMENT PRIMARY KEY,
                title VARCHAR(255) NOT NULL,
                content LONGTEXT NOT NULL,
                category VARCHAR(50) DEFAULT 'NEWS',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                author VARCHAR(255) NOT NULL
            )
        ''')
        
        # 2. Live Wiki Pages
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS wiki (
                slug VARCHAR(255) PRIMARY KEY,
                title VARCHAR(255) NOT NULL,
                category VARCHAR(255) NOT NULL,
                content LONGTEXT NOT NULL
            )
        ''')

        # 3. Wiki Approval Queue (For Editors)
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS wiki_submissions (
                id INT AUTO_INCREMENT PRIMARY KEY,
                slug VARCHAR(255),
                title VARCHAR(255),
                category VARCHAR(255),
                content LONGTEXT,
                author_id VARCHAR(50),
                author_name VARCHAR(100),
                submission_type VARCHAR(10),
                status VARCHAR(20) DEFAULT 'PENDING',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                denial_reason TEXT DEFAULT NULL
            )
        ''')
        
        conn.commit()
        cursor.close()
        conn.close()
        print("✅ Database initialized.")
    except mysql.connector.Error as err:
        print(f"❌ Error initializing database: {err}")

def seed_wiki_db():
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT count(*) FROM wiki")
        if cursor.fetchone()[0] == 0:
            print("🌱 Seeding Wiki...")
            for slug, data in INITIAL_WIKI_DATA.items():
                cursor.execute("INSERT INTO wiki (slug, title, category, content) VALUES (%s, %s, %s, %s)", (slug, data['title'], data['category'], data['content']))
            conn.commit()
        cursor.close()
        conn.close()
    except Exception as e: print(f"Seed Error: {e}")

init_mysql_db()
seed_wiki_db()

# --- HELPERS ---
def get_hytale_profile(discord_id):
    """
    Return the permanent Discord -> Hytale identity link for this user.

    account_links is the authoritative ownership bridge. core_players is used
    only to prefer the player's latest known in-game username when available.
    """
    conn = None
    cursor = None

    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        cursor.execute(f"""
            SELECT
                al.hytale_uuid,
                COALESCE(cp.username, al.hytale_name) AS hytale_name
            FROM `{GENERAL_DB}`.`account_links` AS al
            LEFT JOIN `{GENERAL_DB}`.`core_players` AS cp
                ON cp.hytale_uuid = al.hytale_uuid
            WHERE al.discord_id = %s
            LIMIT 1
        """, (str(discord_id),))

        result = cursor.fetchone()

        if result:
            result["verified"] = True
            result["verification_source"] = "majikku"

        return result

    except Exception as e:
        print(f"HYTALE LINK LOOKUP ERROR: {e}")
        return None

    finally:
        if cursor:
            cursor.close()
        if conn and conn.is_connected():
            conn.close()


def save_hytale_link(discord_user, hytale_uuid, hytale_name):
    """
    Persist a Hytale identity verified through Hytale OAuth.

    Refuse conflicting links instead of relying on ON DUPLICATE KEY UPDATE:
    one Discord account maps to one Hytale UUID and one Hytale UUID maps to
    one Discord account.
    """
    conn = None
    cursor = None

    discord_id = str(discord_user["id"])
    hytale_uuid = str(hytale_uuid)
    hytale_name = str(hytale_name)
    discord_username = discord_user.get("username")
    discord_display_name = (
        discord_user.get("global_name")
        or discord_username
    )

    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        cursor.execute(f"""
            SELECT id, hytale_uuid, discord_id
            FROM `{GENERAL_DB}`.`account_links`
            WHERE discord_id = %s OR hytale_uuid = %s
            FOR UPDATE
        """, (discord_id, hytale_uuid))

        existing = cursor.fetchall()

        for row in existing:
            existing_discord = str(row["discord_id"])
            existing_hytale = str(row["hytale_uuid"])

            if existing_discord == discord_id and existing_hytale != hytale_uuid:
                print("HYTALE LINK CONFLICT: Discord account is already linked to another Hytale UUID.")
                conn.rollback()
                return False

            if existing_hytale == hytale_uuid and existing_discord != discord_id:
                print("HYTALE LINK CONFLICT: Hytale UUID is already linked to another Discord account.")
                conn.rollback()
                return False

        same_link = next(
            (
                row for row in existing
                if str(row["discord_id"]) == discord_id
                and str(row["hytale_uuid"]) == hytale_uuid
            ),
            None
        )

        if same_link:
            cursor.execute(f"""
                UPDATE `{GENERAL_DB}`.`account_links`
                SET hytale_name = %s,
                    discord_username = %s,
                    discord_display_name = %s,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = %s
            """, (
                hytale_name,
                discord_username,
                discord_display_name,
                same_link["id"]
            ))
        else:
            cursor.execute(f"""
                INSERT INTO `{GENERAL_DB}`.`account_links`
                    (hytale_uuid, hytale_name, discord_id, discord_username, discord_display_name)
                VALUES (%s, %s, %s, %s, %s)
            """, (
                hytale_uuid,
                hytale_name,
                discord_id,
                discord_username,
                discord_display_name
            ))

        conn.commit()
        return True

    except Exception as e:
        if conn:
            conn.rollback()
        print(f"HYTALE LINK SAVE ERROR: {e}")
        return False

    finally:
        if cursor:
            cursor.close()
        if conn and conn.is_connected():
            conn.close()


def create_pkce_pair():
    verifier = secrets.token_urlsafe(64)

    digest = hashlib.sha256(
        verifier.encode("ascii")
    ).digest()

    challenge = (
        base64.urlsafe_b64encode(digest)
        .rstrip(b"=")
        .decode("ascii")
    )

    return verifier, challenge


def get_application_hytale_identity():
    """
    Resolve the authenticated user's Hytale identity.

    Priority:
    1. Permanent Majikku account_links record.
    2. Hytale OAuth identity from this browser session.
    """

    if "user" not in session:
        return None

    # Existing Majikku account link wins.
    linked_profile = get_hytale_profile(
        session["user"]["id"]
    )

    if linked_profile:
        return linked_profile

    # Otherwise use the Hytale identity authenticated
    # during this session.
    oauth_profile = session.get("hytale_profile")

    if oauth_profile:
        return {
            "hytale_uuid": oauth_profile.get("hytale_uuid"),
            "hytale_name": oauth_profile.get("hytale_name"),
            "owns_hytale": oauth_profile.get("owns_hytale"),
            "verified": True,
            "verification_source": "hytale"
        }

    return None

# --- STAFF CACHE ---
STAFF_GROUPS = [
    {"name": "Leadership", "roles": [{"id": "1207778262378487918", "title": "Owner"}, {"id": "1207778264819572836", "title": "Administrator"}]},
    {"name": "Team Leads", "roles": [{"id": "1207778271811346482", "title": "Staff Manager"}, {"id": "1489438232042016999", "title": "System Administrator"}, {"id": "1207778273166098502", "title": "Lead Developer"}, {"id": "1207778274642759760", "title": "Lead Builder"}, {"id": "1452499234103234690", "title": "Lead Modeler"}, {"id": "1207778273791184927", "title": "Lead Coordinator"}, {"id": "1392535920665690142", "title": "Lead Artist"}, {"id": "1452004814375616765", "title": "Lead Storyteller"}, {"id": "1392535925606715533", "title": "Lead Tester"}, {"id": "1454631224592171099", "title": "Lead Wiki Editor"}]},
    {"name": "Development Team", "roles": [{"id": "1207778273166098502", "title": "Lead Developer"}, {"id": "1207778264190292052", "title": "Developer"}, {"id": "1392535924918714408", "title": "Jr. Developer"}]},
    {"name": "Moderation Team", "roles": [{"id": "1207778265008439467", "title": "Senior Moderator"}, {"id": "1207778265931055204", "title": "Moderator"}, {"id": "1207778266572918904", "title": "Helper"}]},
    {"name": "Build Team", "roles": [{"id": "1207778274642759760", "title": "Lead Builder"}, {"id": "1452499233591791777", "title": "Senior Builder"}, {"id": "1207778275334553640", "title": "Builder"}]},
    {"name": "Modeling Team", "roles": [{"id": "1452499234103234690", "title": "Lead Modeler"}, {"id": "1452499235332292801", "title": "Senior Modeler"}, {"id": "1452499236091592806", "title": "Modeler"}]},
    {"name": "Coordinator Team", "roles": [{"id": "1207778273791184927", "title": "Lead Coordinator"}, {"id": "1392535922331095051", "title": "Event Coordinator"}, {"id": "1392535907965341806", "title": "Social Coordinator"}]},
    {"name": "Story Team", "roles": [{"id": "1452004814375616765", "title": "Lead Storyteller"}, {"id": "1452004927441342616", "title": "Storyteller"}]},
    {"name": "Art Team", "roles": [{"id": "1392535920665690142", "title": "Lead Artist"}, {"id": "1392535921487908945", "title": "Artist"}]},
    {"name": "Wiki Team", "roles": [{"id": "1454631224592171099", "title": "Lead Wiki Editor"}, {"id": "1454631225309401269", "title": "Wiki Editor"}]},
    {"name": "Tester Team", "roles": [{"id": "1392535925606715533", "title": "Lead Tester"}, {"id": "1452499234720055316", "title": "Senior Tester"}, {"id": "1392535923203379260", "title": "Tester"}]}
]

staff_cache = {"data": None, "timestamp": 0}

def get_staff_data():
    if time.time() - staff_cache["timestamp"] < 300 and staff_cache["data"]:
        return staff_cache["data"]

    headers = {"Authorization": f"Bot {BOT_TOKEN}"}

    try:
        response = requests.get(
            f"{API_ENDPOINT}/guilds/{GUILD_ID}/members?limit=1000",
            headers=headers,
            timeout=10
        )

        if response.status_code != 200:
            return {}

        members = response.json()
        grouped = {group["name"]: [] for group in STAFF_GROUPS}

        # Load all Discord -> Hytale links once, rather than doing one SQL
        # query per staff card.
        hytale_by_discord = {}
        conn = None
        cursor = None

        try:
            conn = get_db_connection()
            cursor = conn.cursor(dictionary=True)
            cursor.execute(f"""
                SELECT
                    al.discord_id,
                    COALESCE(cp.username, al.hytale_name) AS hytale_name
                FROM `{GENERAL_DB}`.`account_links` AS al
                LEFT JOIN `{GENERAL_DB}`.`core_players` AS cp
                    ON cp.hytale_uuid = al.hytale_uuid
            """)

            for row in cursor.fetchall():
                if row.get("discord_id"):
                    hytale_by_discord[str(row["discord_id"])] = row.get("hytale_name")

        except Exception as e:
            print(f"STAFF HYTALE LOOKUP ERROR: {e}")

        finally:
            if cursor:
                cursor.close()
            if conn and conn.is_connected():
                conn.close()

        for member in members:
            user = member.get("user", {})
            user_id = str(user.get("id", ""))
            user_roles = member.get("roles", [])

            avatar = (
                f"https://cdn.discordapp.com/avatars/{user_id}/{user['avatar']}.png"
                if user.get("avatar")
                else "https://cdn.discordapp.com/embed/avatars/0.png"
            )

            for group in STAFF_GROUPS:
                found = None

                for role in group["roles"]:
                    if role["id"] in user_roles:
                        found = role["title"]
                        break

                if found:
                    grouped[group["name"]].append({
                        "name": member.get("nick") or user.get("username"),
                        "avatar": avatar,
                        "role": found,
                        "hytale_name": hytale_by_discord.get(user_id)
                    })

        staff_cache["data"] = grouped
        staff_cache["timestamp"] = time.time()
        return grouped

    except Exception as e:
        print(f"STAFF DATA ERROR: {e}")
        return {}

# --- PERMISSION RESOLVER ---
def get_discord_roles(user_id):
    headers = {"Authorization": f"Bot {BOT_TOKEN}"}
    try:
        r = requests.get(f"{API_ENDPOINT}/guilds/{GUILD_ID}/members/{user_id}", headers=headers, timeout=8)
        if r.status_code == 200:
            return {str(role_id) for role_id in r.json().get("roles", [])}
    except requests.RequestException as exc:
        print(f"Discord role lookup failed: {exc}")
    return set()

def resolve_permissions(role_ids):
    role_ids = {str(x) for x in role_ids}
    role_names = {name for name, rid in ROLE_IDS.items() if rid and rid in role_ids}
    permissions = set()
    for role_name in role_names:
        permissions.update(ROLE_PERMISSIONS.get(role_name, set()))
    return role_names, permissions

def refresh_session_permissions(user_id, role_ids=None):
    role_names, permissions = resolve_permissions(get_discord_roles(user_id) if role_ids is None else role_ids)
    session["staff_roles"] = sorted(role_names)
    session["permissions"] = sorted(permissions)
    # Compatibility with existing templates while they are migrated.
    session["is_admin"] = bool({"owner","sysadmin","admin"} & role_names)
    session["is_coord"] = bool({"leadcoord","eventcoord","socialcoord"} & role_names)
    session["is_story"] = bool({"leadstory","story"} & role_names)
    session["is_wiki_lead"] = "leadstory" in role_names
    session["is_wiki_editor"] = "wikieditor" in role_names
    return permissions

def has_permission(permission):
    return permission in set(session.get("permissions", []))

@app.context_processor
def permission_template_helpers():
    return {"has_permission": has_permission, "staff_only_mode": STAFF_ONLY_MODE, "store_enabled": STORE_ENABLED}

def require_permission(permission):
    def decorator(fn):
        @wraps(fn)
        def wrapped(*args, **kwargs):
            if "user" not in session:
                return redirect(url_for("login"))
            if not has_permission(permission):
                return "Forbidden", 403
            return fn(*args, **kwargs)
        return wrapped
    return decorator

def check_role(user_id, role_ids):
    return bool(get_discord_roles(user_id) & {str(x) for x in role_ids})

# --- DISCORD MESSAGING ---
def send_report_bot_message(
    report_id,
    report_type,
    source,
    reporter_name,
    target_name,
    server_origin,
    reason,
    evidence,
    is_anon
):
    """Route PLAYER reports to Moderation and STAFF reports to Leadership."""

    PLAYER_REPORT_CHANNEL_ID = "1459994350401487143"
    STAFF_REPORT_CHANNEL_ID = "1459996700256243834"

    report_type = (report_type or "PLAYER").upper()

    if report_type == "STAFF":
        channel_id = STAFF_REPORT_CHANNEL_ID
        title = f"🚨 STAFF REPORT #{report_id}"
        color = 10181046  # Purple
    else:
        channel_id = PLAYER_REPORT_CHANNEL_ID
        title = f"⚠️ PLAYER REPORT #{report_id}"
        color = 15158332  # Red

    displayed_reporter = "Anonymous User" if is_anon else reporter_name

    fields = [
        {
            "name": "Reported User",
            "value": target_name or "Unknown",
            "inline": True
        },
        {
            "name": "Server/Origin",
            "value": server_origin or "Not specified",
            "inline": True
        },
        {
            "name": "Reported By",
            "value": displayed_reporter,
            "inline": True
        },
        {
            "name": "Reason / Incident",
            "value": (reason or "No reason provided.")[:1024],
            "inline": False
        },
        {
            "name": "Evidence",
            "value": (evidence or "No evidence provided.")[:1024],
            "inline": False
        }
    ]

    embed = {
        "title": title,
        "color": color,
        "fields": fields,
        "footer": {
            "text": f"Source: {source} | ID: {report_id} | Status: OPEN"
        }
    }

    # Extra warning on anonymous reports
    if is_anon:
        embed["description"] = (
            "🔴 **THIS USER WOULD LIKE TO REMAIN ANONYMOUS** 🔴\n"
            "Please handle this ticket with discretion."
        )

    # Claim / Investigate button
    components = [
        {
            "type": 1,
            "components": [
                {
                    "type": 2,
                    "style": 1,
                    "label": "🔎 Claim / Investigate",
                    "custom_id": f"claim_report_{report_id}"
                }
            ]
        }
    ]

    url = f"https://discord.com/api/v10/channels/{channel_id}/messages"

    headers = {
        "Authorization": f"Bot {BOT_TOKEN}",
        "Content-Type": "application/json"
    }

    try:
        response = requests.post(
            url,
            headers=headers,
            json={
                "embeds": [embed],
                "components": components
            },
            timeout=10
        )

        if response.ok:
            print(
                f"Report #{report_id} sent to "
                f"{'Leadership' if report_type == 'STAFF' else 'Moderation'}."
            )
            return True

        print(
            f"REPORT DISCORD ERROR #{report_id}: "
            f"{response.status_code} - {response.text}"
        )
        return False

    except requests.exceptions.RequestException as e:
        print(f"REPORT DISCORD CONNECTION ERROR #{report_id}: {e}")
        return False

def send_wiki_approval_request(sub_id, title, category, author_name, sub_type, content):
    """Sends Wiki Approval Embed to Leadership with a content preview."""
    channel_id = os.getenv("WIKI_APPROVAL_CHANNEL_ID") 
    if not channel_id: return

    # Truncate content for preview
    preview_content = (content[:950] + '... (Truncated)') if len(content) > 950 else content

    color = 15844367 # Gold
    embed = {
        "title": "📜 Wiki Approval Required",
        "description": f"**{author_name}** has submitted a **{sub_type}** page.",
        "color": color,
        "fields": [
            {"name": "Page Title", "value": title, "inline": True},
            {"name": "Category", "value": category, "inline": True},
            {"name": "Content Preview", "value": f"```html\n{preview_content}\n```", "inline": False}
        ],
        "footer": {"text": f"Submission ID: {sub_id} | Status: PENDING"}
    }
    
    # NEW: 3 Buttons
    components = [{"type": 1, "components": [
        # 1. Approve (Green)
        {"type": 2, "style": 3, "label": "Approve & Publish", "emoji": {"name": "✅", "id": None}, "custom_id": f"wiki_approve_{sub_id}"},
        # 2. Approve & Edited (Blurple) - Indicates staff made changes
        {"type": 2, "style": 1, "label": "Approved & Edited", "emoji": {"name": "📝", "id": None}, "custom_id": f"wiki_edit_approve_{sub_id}"},
        # 3. Deny (Red)
        {"type": 2, "style": 4, "label": "Deny", "emoji": {"name": "⛔", "id": None}, "custom_id": f"wiki_deny_{sub_id}"}
    ]}]
    
    url = f"https://discord.com/api/v10/channels/{channel_id}/messages"
    headers = {"Authorization": f"Bot {os.getenv('BOT_TOKEN')}", "Content-Type": "application/json"}
    requests.post(url, headers=headers, json={"embeds": [embed], "components": components})

# --- DEVELOPMENT ACCESS CONTROL ---
def staff_login_roles():
    # An explicit allowlist can replace the existing staff roster defaults.
    override = os.getenv("STAFF_LOGIN_ROLE_IDS")
    if override is not None:
        return {value.strip() for value in override.split(",") if value.strip().isdigit()}
    return {str(value) for value in ROLE_IDS.values() if value} | {
        str(role["id"]) for group in STAFF_GROUPS for role in group["roles"]
    }

def development_denied():
    return render_template("coming_soon.html",
        title="Development Access Only",
        message="Majikku Network is under development. This feature is currently unavailable or restricted to authorized staff.",
        action_url="/", action_label="Return Home", user=session.get("user")), 403

@app.before_request
def enforce_development_access():
    if request.endpoint in {"static", "logout", "home", "studio_development", "studio_about", "studio_community", "studio_article", "studio_game"}:
        return
    if STAFF_ONLY_MODE and "user" in session:
        user_id = session["user"].get("id")
        roles = get_discord_roles(user_id) if user_id else set()
        if not roles.intersection(staff_login_roles()):
            session.clear()
            return development_denied()
        refresh_session_permissions(user_id, roles)
    if STAFF_ONLY_MODE and "user" not in session and request.endpoint not in {
        None, "home", "staff", "legal_page", "login", "callback", "apply",
        "submit_application", "favicon"
    }:
        return development_denied()
    if not HYTALE_LOGIN_ENABLED and request.endpoint in {"hytale_login", "hytale_callback"}:
        return development_denied()
    if not STORE_ENABLED and request.endpoint == "support_purchase":
        return development_denied()

# --- LOGIN & SESSIONS ---
@app.route('/login')
def login():
    state = secrets.token_urlsafe(32)
    session["discord_oauth_state"] = state
    return redirect("https://discord.com/api/oauth2/authorize?" + urlencode({
        "client_id": CLIENT_ID, "redirect_uri": REDIRECT_URI,
        "response_type": "code", "scope": "identify", "state": state
    }))

@app.route('/callback')
def callback():
    # 1. SAFETY CHECK: If user is already logged in, ignore the code and go home.
    # This prevents the "Bad Request" error if you refresh the page.
    if 'user' in session:
        return redirect(url_for('home'))

    code = request.args.get('code')
    expected_state = session.pop("discord_oauth_state", None)
    returned_state = request.args.get("state", "")
    if not code or not expected_state or not secrets.compare_digest(expected_state, returned_state):
        return "Invalid or expired login request. Please start login again.", 400

    data = {
        'client_id': CLIENT_ID, 
        'client_secret': CLIENT_SECRET, 
        'grant_type': 'authorization_code', 
        'code': code, 
        'redirect_uri': REDIRECT_URI
    }

    try:
        # 2. Exchange Code for Token
        token_resp = requests.post(f'{API_ENDPOINT}/oauth2/token', data=data, headers={'Content-Type': 'application/x-www-form-urlencoded'}, timeout=10)
        token_resp.raise_for_status() # This raises the error if it fails
        
        # 3. Get User Info
        user_resp = requests.get(f'{API_ENDPOINT}/users/@me', headers={'Authorization': f'Bearer {token_resp.json().get("access_token")}'}, timeout=10)
        user_resp.raise_for_status()
        user_data = user_resp.json()
        if not user_data.get("id"):
            return "Discord identity could not be verified.", 403
        roles = get_discord_roles(user_data["id"])
        if STAFF_ONLY_MODE and not roles.intersection(staff_login_roles()):
            session.clear()
            return development_denied()

        # Only retain the profile fields used by the website.
        session.clear()
        session['user'] = {key: user_data[key] for key in ("id", "username", "global_name", "avatar", "discriminator") if key in user_data}
        refresh_session_permissions(user_data['id'], roles)
        
    except requests.exceptions.HTTPError as e:
        # If Discord says "Bad Request" (400), it usually means the code expired or was reused.
        # Instead of showing an error page, simply restart the login process.
        if e.response.status_code == 400:
            print(f"OAuth Code invalid or expired (User likely refreshed): {e}")
            return redirect(url_for('login'))
        return "Discord login failed.", 502
        
    except Exception as e:
        session.clear()
        return "Login could not be completed.", 502
    
    return redirect(url_for('home'))

@app.route("/auth/hytale")
def hytale_login():
    # Hytale linking only happens after Discord login.
    if "user" not in session:
        return redirect(url_for("login"))

    if not HYTALE_CLIENT_ID or not HYTALE_CLIENT_SECRET:
        print("HYTALE ERROR: Missing client ID or client secret.")
        return "Hytale authentication is not configured.", 500

    # OAuth CSRF protection.
    state = secrets.token_urlsafe(32)

    # OIDC replay protection.
    nonce = secrets.token_urlsafe(32)

    # PKCE protection.
    verifier, challenge = create_pkce_pair()

    session["hytale_oauth_state"] = state
    session["hytale_oauth_nonce"] = nonce
    session["hytale_code_verifier"] = verifier

    params = {
        "client_id": HYTALE_CLIENT_ID,
        "redirect_uri": HYTALE_REDIRECT_URI,
        "response_type": "code",
        "scope": " ".join(HYTALE_SCOPES),
        "state": state,
        "nonce": nonce,
        "code_challenge": challenge,
        "code_challenge_method": "S256"
    }

    return redirect(
        HYTALE_AUTH_URL + "?" + urlencode(params)
    )

@app.route("/auth/hytale/callback")
def hytale_callback():
    if "user" not in session:
        return redirect(url_for("login"))

    # User denied access or Hytale returned an OAuth error.
    oauth_error = request.args.get("error")

    if oauth_error:
        print(
            "HYTALE OAUTH ERROR:",
            oauth_error,
            request.args.get("error_description")
        )

        return redirect(url_for("apply"))

    code = request.args.get("code")
    returned_state = request.args.get("state")

    expected_state = session.pop(
        "hytale_oauth_state",
        None
    )

    verifier = session.pop(
        "hytale_code_verifier",
        None
    )

    # Make sure this callback belongs to the login
    # request that we started.
    if (
        not code
        or not returned_state
        or not expected_state
        or not verifier
        or not secrets.compare_digest(
            returned_state,
            expected_state
        )
    ):
        return (
            "Invalid or expired Hytale authentication request.",
            400
        )

    try:
        # Exchange the authorization code.
        token_response = requests.post(
            HYTALE_TOKEN_URL,
            data={
                "grant_type": "authorization_code",
                "code": code,
                "redirect_uri": HYTALE_REDIRECT_URI,
                "code_verifier": verifier
            },
            auth=(
                HYTALE_CLIENT_ID,
                HYTALE_CLIENT_SECRET
            ),
            headers={
                "Content-Type":
                    "application/x-www-form-urlencoded"
            },
            timeout=10
        )

        token_response.raise_for_status()

        token_data = token_response.json()

        access_token = token_data.get("access_token")

        if not access_token:
            raise RuntimeError(
                "Hytale did not return an access token."
            )

        # Retrieve the selected profile claims.
        #
        # Hytale exposes UserInfo through its OIDC service.
        userinfo_response = requests.get(
            HYTALE_USERINFO_URL,
            headers={
                "Authorization":
                    f"Bearer {access_token}"
            },
            timeout=10
        )

        userinfo_response.raise_for_status()

        claims = userinfo_response.json()

        # Keep this during our first test.
        # It prints claim NAMES, not secrets/tokens.
        print(
            "HYTALE CLAIM KEYS:",
            list(claims.keys())
        )

        profile = claims.get("profile") or {}
        profile_uuid = profile.get("uuid")
        profile_username = profile.get("username")
        owns_hytale = claims.get("game_ownership")

        if not profile_uuid or not profile_username:
            print(
                "HYTALE ERROR: Profile claim missing."
            )

            return (
                "Hytale login succeeded, but no "
                "game profile was selected.",
                400
            )

        # IMPORTANT:
        # Do NOT store the Hytale access token.
        #
        # We only need the verified identity.
        session["hytale_profile"] = {
            "hytale_uuid": str(profile_uuid),
            "hytale_name": str(profile_username),
            "owns_hytale": owns_hytale
        }

        # Persist the verified Discord <-> Hytale relationship. After this,
        # future application visits can resolve the account directly from DB.
        if not save_hytale_link(session["user"], profile_uuid, profile_username):
            return (
                "Hytale was verified, but Majikku could not save the account link.",
                500
            )

        session.pop("hytale_profile", None)
        return redirect(url_for("apply"))

    except requests.RequestException as e:
        print(f"HYTALE HTTP ERROR: {e}")

        if getattr(e, "response", None) is not None:
            print(
                "HYTALE RESPONSE:",
                e.response.text
            )

        return "Hytale authentication failed.", 500

    except Exception as e:
        print(f"HYTALE AUTH ERROR: {e}")

        return "Hytale authentication failed.", 500

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('home'))

# --- ADMIN PANEL ---
@app.route('/admin')
@require_permission("admin.access")
def admin():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    posts, wiki_pages, pending_submissions = [], [], []
    counts = {"reports": 0, "applications": 0, "appeals": 0, "wiki": 0}
    try:
        if has_permission("content.announcements") or has_permission("content.events"):
            cursor.execute("SELECT * FROM announcements ORDER BY id DESC LIMIT 50")
            posts = cursor.fetchall()
        if has_permission("wiki.edit"):
            cursor.execute("SELECT * FROM wiki ORDER BY category, title")
            wiki_pages = cursor.fetchall()
        if has_permission("wiki.review"):
            cursor.execute("SELECT * FROM wiki_submissions WHERE status='PENDING' ORDER BY created_at DESC")
            pending_submissions = cursor.fetchall()
        for key, table in (("reports","reports"),("applications","applications"),("appeals","appeals"),("wiki","wiki")):
            try:
                cursor.execute(f"SELECT COUNT(*) AS total FROM {table}")
                counts[key] = cursor.fetchone()["total"]
            except mysql.connector.Error:
                counts[key] = 0
    finally:
        cursor.close(); conn.close()
    return render_template("admin.html", user=session.get("user"), announcements=posts, wiki_pages=wiki_pages, pending_submissions=pending_submissions, counts=counts)

@app.route('/admin/lookup')
@require_permission("admin.access")
def admin_lookup():
    q = (request.args.get("q") or "").strip()
    kind = (request.args.get("kind") or "reports").lower()
    allowed = {
        "reports": "lookup.reports",
        "applications": "lookup.applications",
        "appeals": "lookup.appeals",
        "players": "lookup.players",
        "punishments": "lookup.punishments",
    }
    if kind not in allowed or not has_permission(allowed[kind]):
        return "Forbidden", 403
    results = []
    if q:
        conn = get_db_connection(); cur = conn.cursor(dictionary=True)
        try:
            like = f"%{q}%"
            if kind == "reports":
                cur.execute("SELECT * FROM reports WHERE CAST(id AS CHAR)=%s OR target_name LIKE %s OR reporter_name LIKE %s ORDER BY id DESC LIMIT 50", (q.lstrip('#'), like, like))
            elif kind == "applications":
                cur.execute("SELECT * FROM applications WHERE CAST(id AS CHAR)=%s OR discord_username LIKE %s OR hytale_name LIKE %s OR hytale_uuid LIKE %s ORDER BY id DESC LIMIT 50", (q.lstrip('#'), like, like, like))
            elif kind == "appeals":
                cur.execute("SELECT * FROM appeals WHERE CAST(id AS CHAR)=%s OR discord_username LIKE %s OR hytale_name LIKE %s OR hytale_uuid LIKE %s OR punishment_id LIKE %s ORDER BY id DESC LIMIT 50", (q.lstrip('#'), like, like, like, like))
            elif kind == "players":
                cur.execute(f"SELECT * FROM `{GENERAL_DB}`.`account_links` WHERE discord_id=%s OR hytale_uuid LIKE %s OR hytale_name LIKE %s OR discord_username LIKE %s LIMIT 50", (q, like, like, like))
            else:
                cur.execute(f"SELECT p.*, pt.name AS punishment_type FROM `{GENERAL_DB}`.`punishments` p LEFT JOIN `{GENERAL_DB}`.`punishment_types` pt ON pt.id=p.type_id WHERE CAST(p.id AS CHAR)=%s OR p.player_id LIKE %s ORDER BY p.id DESC LIMIT 50", (q.lstrip('#'), like))
            results = cur.fetchall()
        except mysql.connector.Error as exc:
            print(f"Lookup error: {exc}")
        finally:
            cur.close(); conn.close()
    return render_template("admin_lookup.html", user=session.get("user"), kind=kind, query=q, results=results)

# --- ADMIN ACTIONS ---
@app.route('/admin/post', methods=['POST'])
@require_permission("content.announcements")
def admin_post():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('INSERT INTO announcements (title, content, category, author) VALUES (%s, %s, %s, %s)', 
                   (request.form['title'], request.form['content'], request.form.get('category'), session['user']['username']))
    conn.commit()
    cursor.close()
    conn.close()
    return redirect(url_for('admin'))

@app.route('/admin/edit/<int:id>', methods=['GET', 'POST'])
def admin_edit(id):
    if 'user' not in session: return redirect(url_for('login'))
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    if request.method == 'POST':
        cursor.execute("UPDATE announcements SET title = %s, content = %s WHERE id = %s", (request.form['title'], request.form['content'], id))
        conn.commit()
        cursor.close()
        conn.close()
        return redirect(url_for('admin'))
    cursor.execute("SELECT * FROM announcements WHERE id = %s", (id,))
    post = cursor.fetchone()
    cursor.close()
    conn.close()
    return render_template('edit_post.html', post=post, user=session.get('user'))

@app.route('/admin/delete/<int:id>', methods=['POST'])
@require_permission("content.announcements")
def admin_delete(id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('DELETE FROM announcements WHERE id = %s', (id,))
    conn.commit()
    cursor.close()
    conn.close()
    return redirect(url_for('admin'))

# --- WIKI EDITING ---
@app.route('/admin/wiki/new', methods=['GET', 'POST'])
def admin_wiki_new():
    if 'user' not in session: return "Unauthorized", 403
    has_access = (session.get('is_admin') or session.get('is_story') or session.get('is_wiki_lead') or session.get('is_wiki_editor'))
    if not has_access: return "Unauthorized", 403

    if request.method == 'POST':
        slug = request.form['slug'].lower().replace(" ", "-")
        title = request.form['title']
        category = request.form['category']
        content = request.form['content']
        username = session['user']['username']
        user_id = session['user']['id']
        
        # BYPASS CHECK: Admins/Story/WikiLeads bypass. WikiEditors go to queue.
        is_bypass = (session.get('is_admin') or session.get('is_story') or session.get('is_wiki_lead'))

        conn = get_db_connection()
        cursor = conn.cursor()
        
        if is_bypass:
            cursor.execute("REPLACE INTO wiki (slug, title, category, content) VALUES (%s, %s, %s, %s)", (slug, title, category, content))
            conn.commit()
        else:
            cursor.execute('''INSERT INTO wiki_submissions (slug, title, category, content, author_id, author_name, submission_type) VALUES (%s, %s, %s, %s, %s, %s, 'NEW')''', (slug, title, category, content, user_id, username))
            conn.commit()
            sub_id = cursor.lastrowid
            send_wiki_approval_request(sub_id, title, category, username, "NEW", content)
        
        cursor.close()
        conn.close()
        return redirect(url_for('admin'))

    return render_template('edit_wiki.html', page=None, user=session.get('user'))

@app.route('/admin/wiki/edit/<slug>', methods=['GET', 'POST'])
def admin_wiki_edit(slug):
    if 'user' not in session: return "Unauthorized", 403
    
    # Permission Check
    has_access = (session.get('is_admin') or session.get('is_story') or session.get('is_wiki_lead') or session.get('is_wiki_editor'))
    if not has_access: return "Unauthorized", 403

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    # Check if we are reviewing a specific pending submission
    submission_id = request.args.get('submission_id')

    if request.method == 'POST':
        title = request.form['title']
        category = request.form['category']
        content = request.form['content']
        username = session['user']['username']
        user_id = session['user']['id']
        
        is_bypass = (session.get('is_admin') or session.get('is_story') or session.get('is_wiki_lead'))

        if is_bypass:
            # ADMIN/LEAD ACTION: PUBLISH IMMEDIATELY
            # We use REPLACE INTO to handle both "New" pages and "Edits" to existing ones.
            cursor.execute(
                "REPLACE INTO wiki (slug, title, category, content) VALUES (%s, %s, %s, %s)", 
                (slug, title, category, content)
            )
            
            # If this was a review of a pending submission, mark it as APPROVED now.
            if submission_id:
                cursor.execute("UPDATE wiki_submissions SET status='APPROVED' WHERE id=%s", (submission_id,))
                
            conn.commit()
        else:
            # EDITOR ACTION: SUBMIT EDIT REQUEST
            cursor.execute('''INSERT INTO wiki_submissions (slug, title, category, content, author_id, author_name, submission_type) VALUES (%s, %s, %s, %s, %s, %s, 'EDIT')''', (slug, title, category, content, user_id, username))
            conn.commit()
            sub_id = cursor.lastrowid
            send_wiki_approval_request(sub_id, title, category, username, "EDIT", content)

        cursor.close()
        conn.close()
        return redirect(url_for('admin'))

    # --- GET REQUEST (LOADING DATA) ---
    page = None
    
    # 1. If reviewing a submission, try to load from submissions table first
    if submission_id:
        cursor.execute("SELECT * FROM wiki_submissions WHERE id = %s", (submission_id,))
        page = cursor.fetchone()
    
    # 2. If no submission ID (or invalid), load from live wiki table
    if not page:
        cursor.execute("SELECT * FROM wiki WHERE slug = %s", (slug,))
        page = cursor.fetchone()
    
    cursor.close()
    conn.close()
    
    # 3. If still nothing, it's a 404 (unless we are creating new, but this is the edit route)
    if not page:
        return "Page or Submission not found", 404
        
    return render_template('edit_wiki.html', page=page, user=session.get('user'))

@app.route('/admin/wiki/delete/<slug>')
def admin_wiki_delete(slug):
    if 'user' not in session: return "Unauthorized", 403
    # Editors CANNOT delete
    if not (session.get('is_admin') or session.get('is_story') or session.get('is_wiki_lead')):
        return "Unauthorized", 403
    
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM wiki WHERE slug=%s", (slug,))
    conn.commit()
    cursor.close()
    conn.close()
    return redirect(url_for('admin'))

# --- PUBLIC ROUTES (Fixed 404s) ---
def build_wiki_tree(pages):
    tree = {}
    for page in pages:
        parts = [p.strip() for p in page['category'].split('>')]
        current = tree
        for i, part in enumerate(parts):
            if part not in current: current[part] = {"subcategories": {}, "pages": []}
            if i == len(parts) - 1: current[part]["pages"].append(page)
            current = current[part]["subcategories"]
    return tree

from studio_site import public_content, render_site

@app.route('/')
def home():
    return render_site(public_content(), "home")

@app.get("/project-dragon")
def studio_game():
    return render_site(public_content(), "game")

@app.get("/development")
def studio_development():
    return render_site(public_content(), "development")

@app.get("/about")
def studio_about():
    return render_site(public_content(), "studio")

@app.get("/community")
def studio_community():
    return render_site(public_content(), "community")

@app.get("/development/<slug>")
def studio_article(slug):
    return render_site(public_content(), "article", slug)

@app.route('/events')
def events():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM announcements WHERE category='EVENT' ORDER BY id DESC")
    posts = cursor.fetchall()
    conn.close()
    return render_template('events.html', user=session.get('user'), announcements=posts)

@app.route('/lore')
def lore():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM announcements WHERE category='LORE' ORDER BY id DESC")
    posts = cursor.fetchall()
    conn.close()
    return render_template('lore.html', user=session.get('user'), announcements=posts)

@app.route('/rules')
def rules(): return render_template('rules.html', user=session.get('user'))

@app.route('/socials')
def socials(): return render_template('socials.html', user=session.get('user'))

@app.route('/info')
def info(): return render_template('info.html', user=session.get('user'))

@app.route('/staff')
def staff():
    grouped_staff = get_staff_data()
    return render_template('staff.html', staff_groups=grouped_staff, group_order=STAFF_GROUPS, user=session.get('user'))

@app.route('/wiki')
def wiki_hub():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM wiki ORDER BY category, title")
    rows = cursor.fetchall()
    conn.close()
    return render_template('wiki_hub.html', wiki_tree=build_wiki_tree(rows), user=session.get('user'))

@app.route('/wiki/<slug>')
def wiki_page(slug):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM wiki WHERE slug=%s", (slug,))
    page = cursor.fetchone()
    conn.close()
    if not page: return "Page not found", 404
    return render_template('wiki_entry.html', page=page, user=session.get('user'))

@app.route('/legal/<doc_type>')
def legal_page(doc_type):
    doc = LEGAL_DATA.get(doc_type)
    if not doc: return "Document not found", 404
    return render_template('legal_doc.html', doc=doc, user=session.get('user'))

# --- FORMS ---
@app.route('/apply')
def apply():
    if STAFF_ONLY_MODE:
        session.setdefault("application_csrf", secrets.token_urlsafe(32))
        return render_template("apply.html", user=session.get("user"), player=None,
                               manual_application=True, application_csrf=session["application_csrf"])
    if 'user' not in session:
        return redirect(url_for('login'))

    hytale_data = get_application_hytale_identity()

    return render_template(
        'apply.html',
        user=session['user'],
        player=hytale_data
    )

# Best-effort per-worker rate limit; use a shared limiter for public launch.
from threading import Lock
from collections import OrderedDict
_application_attempts = OrderedDict()
_application_lock = Lock()

def submit_development_application():
    def fail(message, status=400):
        return jsonify(success=False, error=message), status

    if request.content_length is None or request.content_length > 65536:
        return fail("Invalid application size.", 413)
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return fail("Invalid application.")
    token = data.get("csrf")
    expected = session.get("application_csrf")
    if not isinstance(token, str) or not expected or not secrets.compare_digest(token, expected):
        return fail("Please reload the application form.", 403)

    def field(key, limit):
        value = data.get(key)
        return value.strip() if isinstance(value, str) and len(value.strip()) <= limit else ""

    username = field("discord_username", 32)
    discord_id = field("discord_id", 20)
    hytale_name = field("hytale_name", 64)
    team = field("team", 40)
    teams = {"Moderation Team", "Development Team", "Build Team", "Artist Team",
             "Story Teller Team", "Coordinator Team", "Modeling Team", "Tester Team"}
    age = field("age", 3)
    timezone = field("timezone", 30)
    availability = field("availability", 20)
    languages = field("languages", 200)
    answers = data.get("answers")
    if (not username or not discord_id.isascii() or not discord_id.isdigit()
            or not 17 <= len(discord_id) <= 20 or not hytale_name or team not in teams
            or not age.isascii() or not age.isdigit() or not 16 <= int(age) <= 100
            or not timezone or not availability or not isinstance(answers, dict)
            or not 1 <= len(answers) <= 40):
        return fail("Please complete the required application fields.")
    if answers.get("In Discord?") != "Yes" or answers.get("DMs Enabled?") != "Yes":
        return fail("Please confirm the Discord requirements.")
    if any(not isinstance(k, str) or not k.strip() or len(k) > 256
           or not isinstance(v, str) or len(v) > 1500 for k, v in answers.items()):
        return fail("Invalid application answers.")
    if not DISCORD_WEBHOOK_URL:
        return fail("Applications are temporarily unavailable.", 503)
    now = time.monotonic()
    ip = request.remote_addr or "unknown"
    with _application_lock:
        for key in list(_application_attempts):
            if now - _application_attempts[key] >= 60:
                del _application_attempts[key]
        if ip in _application_attempts or len(_application_attempts) >= 4096:
            return fail("Please wait a minute before submitting again.", 429)
        _application_attempts[ip] = now

    fields = [
        {"name": "Discord username (unverified)", "value": username},
        {"name": "Discord ID (unverified)", "value": discord_id},
        {"name": "Hytale username (unverified)", "value": hytale_name},
        {"name": "Age", "value": age},
        {"name": "Timezone", "value": timezone},
        {"name": "Availability", "value": availability},
        {"name": "Languages", "value": languages or "N/A"},
    ]
    for question, answer in answers.items():
        answer = answer.strip() or "N/A"
        for offset in range(0, len(answer), 1000):
            fields.append({"name": question[:240] + (" (continued)" if offset else ""),
                           "value": answer[offset:offset+1000]})
    # Discord forum webhook: one initial post, followed by bounded answer embeds.
    batches = []
    batch = []
    size = 0
    for item in fields:
        cost = len(item["name"]) + len(item["value"])
        if batch and (len(batch) >= 25 or size + cost > 4800):
            batches.append(batch)
            batch, size = [], 0
        batch.append(item)
        size += cost
    if batch:
        batches.append(batch)
    try:
        response = requests.post(DISCORD_WEBHOOK_URL, params={"wait": "true"}, json={
            "thread_name": f"DEV APP: {username} - {team}"[:100],
            "allowed_mentions": {"parse": []},
            "embeds": [{"title": f"Development application: {team}",
                        "description": "Self-reported identity. Verify with applicant before taking action.",
                        "color": 10182117, "fields": batches[0]}]
        }, timeout=10)
        response.raise_for_status()
        thread_id = response.json().get("channel_id")
        if not thread_id:
            return fail("Application delivery could not be confirmed. Contact staff.", 502)
        for batch in batches[1:]:
            response = requests.post(DISCORD_WEBHOOK_URL, params={"thread_id": thread_id, "wait": "true"},
                json={"allowed_mentions": {"parse": []},
                      "embeds": [{"color": 10182117, "fields": batch}]}, timeout=10)
            response.raise_for_status()
    except (requests.RequestException, ValueError):
        return fail("Application delivery could not be confirmed. Contact staff before retrying.", 502)
    session.pop("application_csrf", None)
    return jsonify(success=True, message="Application submitted successfully!")

@app.route('/submit', methods=['POST'])
def submit_application():
    if STAFF_ONLY_MODE:
        return submit_development_application()
    if 'user' not in session: 
        return jsonify({'error': 'Unauthorized'}), 401
    
    # 1. Get Data Safely
    data = request.get_json(silent=True) or {}
    user = session['user']
    webhook_url = os.getenv("DISCORD_WEBHOOK_URL") 
    
    if not webhook_url:
        print("Error: No Application Webhook URL found.")
        return jsonify({'success': False, 'error': 'Server configuration error.'}), 500

    # HELPER: Clean data to ensure no crashes
    def clean(val):
        if val is None: return "N/A"
        s = str(val).strip()
        if s == "": return "N/A"
        return s

    # Resolve Hytale identity on the server. The browser may display/send these
    # values, but it is not trusted as the source of account ownership.
    hytale_identity = get_application_hytale_identity()
    if not hytale_identity or not hytale_identity.get("hytale_uuid"):
        return jsonify({
            'success': False,
            'error': 'A verified Hytale account is required before applying.'
        }), 403

    # 2. Prep Basic Info
    team_name = clean(data.get('team', 'General'))
    discord_username = user.get('username', 'Unknown')
    discord_id = user.get('id', 'Unknown')
    hytale_name = clean(hytale_identity.get('hytale_name'))
    hytale_uuid = clean(hytale_identity.get('hytale_uuid'))
    
    avatar_url = None
    if user.get("avatar"):
        avatar_url = f"https://cdn.discordapp.com/avatars/{user['id']}/{user['avatar']}.png"

    # --- STEP 3: CREATE THE THREAD ---
    # We send JUST the header info first. This guarantees the thread is created.
    
    header_embed = {
        "title": f"📝 New Application: {team_name}",
        "color": 10182117, # Green-ish (Matches your screenshot)
        "thumbnail": {"url": avatar_url} if avatar_url else {},
        "fields": [
            {"name": "Discord User", "value": f"<@{discord_id}> ({discord_username})", "inline": False},
            {"name": "Hytale Name", "value": hytale_name, "inline": True},
            {"name": "Hytale UUID", "value": hytale_uuid, "inline": False},
            {"name": "Age", "value": clean(data.get('age')), "inline": True},
            {"name": "Timezone", "value": clean(data.get('timezone')), "inline": True},
            {"name": "Availability", "value": clean(data.get('availability')), "inline": True},
            {"name": "Languages", "value": clean(data.get('languages')), "inline": False},
        ],
        "footer": {"text": "Majikku Network Application System"}
    }

    # IMPORTANT: ?wait=true tells Discord to return the message data (so we get the Thread ID)
    thread_start_url = f"{webhook_url}?wait=true"
    
    start_payload = {
        "thread_name": f"APP: {discord_username} - {team_name}", # Required for Forum Channels
        "embeds": [header_embed]
    }

    thread_id = None

    try:
        # Send the Header
        resp = requests.post(thread_start_url, json=start_payload, timeout=10)
        
        if not resp.ok:
            print(f"⚠️ Thread Creation Error: {resp.text}")
            return jsonify({'success': False, 'error': f"Discord Error: {resp.text}"}), resp.status_code
            
        # Get the Thread ID from the response (channel_id of the message IS the thread id)
        thread_id = resp.json().get('channel_id')

        # Store the application as the source of truth for status/lookup.
        conn = get_db_connection(); cur = conn.cursor()
        try:
            cur.execute("""INSERT INTO applications
                (discord_id, discord_username, hytale_uuid, hytale_name, team, status, discord_thread_id)
                VALUES (%s,%s,%s,%s,%s,'PENDING',%s)""",
                (discord_id, discord_username, hytale_uuid, hytale_name, team_name, str(thread_id)))
            conn.commit(); application_id = cur.lastrowid
        finally:
            cur.close(); conn.close()

        # Post persistent workflow buttons into the application thread.
        if thread_id and BOT_TOKEN:
            requests.post(f"{API_ENDPOINT}/channels/{thread_id}/messages", headers={"Authorization": f"Bot {BOT_TOKEN}", "Content-Type": "application/json"}, json={
                "content": f"Application #{application_id} • Status: **PENDING**",
                "components": [{"type":1,"components":[
                    {"type":2,"style":1,"label":"Claim Review","custom_id":f"application_claim_{application_id}"},
                    {"type":2,"style":3,"label":"Accept","custom_id":f"application_accept_{application_id}"},
                    {"type":2,"style":4,"label":"Deny","custom_id":f"application_deny_{application_id}"}
                ]}]
            }, timeout=10)
        
    except requests.exceptions.RequestException as e:
        print(f"❌ Connection Error: {e}")
        return jsonify({'success': False, 'error': 'Failed to connect to Discord.'}), 500

    # --- STEP 4: SEND ANSWERS (Batched) ---
    # Now we post the answers into the thread we just created using ?thread_id=
    
    if thread_id:
        followup_url = f"{webhook_url}?thread_id={thread_id}"
        
        answers = data.get('answers', {})
        current_fields = []
        current_char_count = 0
        
        # Function to send a batch of fields
        def send_batch(fields):
            if not fields: return
            payload = {"embeds": [{"color": 10182117, "fields": fields}]}
            try:
                requests.post(followup_url, json=payload, timeout=10)
                time.sleep(0.5) # Be nice to Discord API rate limits
            except Exception as e:
                print(f"Error sending batch: {e}")

        # Loop through every answer
        for question, answer in answers.items():
            if not question or str(question).strip() == "": continue
            
            # 1. Truncate if user wrote an entire novel (Discord Limit is 1024)
            val_str = clean(answer)
            if len(val_str) > 1024:
                val_str = val_str[:1021] + "..."
            
            # 2. Check Batch Limits (Max 25 fields OR Max 6000 chars per embed)
            # We use a safe buffer of 5000 chars to be sure.
            if len(current_fields) >= 25 or (current_char_count + len(val_str) > 5000):
                send_batch(current_fields)
                current_fields = []
                current_char_count = 0
            
            current_fields.append({
                "name": str(question)[:256], 
                "value": val_str, 
                "inline": False
            })
            current_char_count += len(val_str)

        # 3. Send whatever is left
        if current_fields:
            send_batch(current_fields)

    return jsonify({'success': True, 'message': 'Application submitted successfully!'})

@app.route('/appeal')
def appeal():
    if 'user' not in session: return redirect(url_for('login'))
    hytale_data = get_application_hytale_identity()
    return render_template('appeal.html', user=session['user'], player=hytale_data)

@app.route('/submit-appeal', methods=['POST'])
def submit_appeal():
    if 'user' not in session:
        return jsonify({'success': False, 'error': 'Unauthorized'}), 401

    data = request.get_json(silent=True) or {}
    hytale_identity = get_application_hytale_identity()
    if not hytale_identity or not hytale_identity.get("hytale_uuid"):
        return jsonify({'success': False, 'error': 'A verified Hytale account is required.'}), 403

    required = ['platform', 'type', 'ban_reason', 'appeal_text']
    missing = [field for field in required if not str(data.get(field, '')).strip()]
    if missing:
        return jsonify({'success': False, 'error': 'Please complete all required appeal fields.'}), 400

    webhook_url = APPEALS_WEBHOOK_URL
    if not webhook_url:
        return jsonify({'success': False, 'error': 'Appeal system is not configured.'}), 500

    user = session['user']
    def clean(value, limit=1000):
        value = str(value or 'N/A').strip() or 'N/A'
        return value[:limit]

    embed = {
        "title": "⚖️ New Punishment Appeal",
        "color": 6619135,
        "fields": [
            {"name": "Discord User", "value": f"<@{user.get('id')}> ({clean(user.get('username'), 200)})", "inline": False},
            {"name": "Hytale Name", "value": clean(hytale_identity.get('hytale_name'), 200), "inline": True},
            {"name": "Hytale UUID", "value": clean(hytale_identity.get('hytale_uuid'), 200), "inline": False},
            {"name": "Platform", "value": clean(data.get('platform'), 200), "inline": True},
            {"name": "Punishment Type", "value": clean(data.get('type'), 200), "inline": True},
            {"name": "Punishment ID", "value": clean(data.get('punishment_id'), 200), "inline": True},
            {"name": "Reason Given", "value": clean(data.get('ban_reason')), "inline": False},
            {"name": "Appeal Statement", "value": clean(data.get('appeal_text')), "inline": False}
        ],
        "footer": {"text": "Majikku Network Appeal System"}
    }

    try:
        # wait=true gives us the Discord message/channel IDs for durable lookup.
        sep = "&" if "?" in webhook_url else "?"
        resp = requests.post(webhook_url + sep + "wait=true", json={"embeds": [embed]}, timeout=10)
        if not resp.ok:
            print(f"Appeal webhook error: {resp.status_code} {resp.text}")
            return jsonify({'success': False, 'error': 'The appeal could not be delivered. Please try again.'}), 502
        message = resp.json()
        conn = get_db_connection(); cur = conn.cursor()
        try:
            cur.execute("""INSERT INTO appeals
                (discord_id, discord_username, hytale_uuid, hytale_name, punishment_id, platform, punishment_type, reason, appeal_text, status, discord_channel_id, discord_message_id)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,'PENDING',%s,%s)""",
                (str(user.get('id')), clean(user.get('username'),200), clean(hytale_identity.get('hytale_uuid'),200), clean(hytale_identity.get('hytale_name'),200), clean(data.get('punishment_id'),200), clean(data.get('platform'),200), clean(data.get('type'),200), clean(data.get('ban_reason')), clean(data.get('appeal_text')), str(message.get('channel_id')), str(message.get('id'))))
            conn.commit(); appeal_id = cur.lastrowid
        finally:
            cur.close(); conn.close()
        if message.get('channel_id') and BOT_TOKEN:
            requests.post(f"{API_ENDPOINT}/channels/{message['channel_id']}/messages", headers={"Authorization": f"Bot {BOT_TOKEN}", "Content-Type":"application/json"}, json={
                "content": f"Appeal #{appeal_id} • Status: **PENDING**",
                "components": [{"type":1,"components":[
                    {"type":2,"style":1,"label":"Claim Appeal","custom_id":f"appeal_claim_{appeal_id}"},
                    {"type":2,"style":3,"label":"Accept Appeal","custom_id":f"appeal_accept_{appeal_id}"},
                    {"type":2,"style":4,"label":"Deny Appeal","custom_id":f"appeal_deny_{appeal_id}"}
                ]}]
            }, timeout=10)
    except requests.exceptions.RequestException as exc:
        print(f"Appeal webhook connection error: {exc}")
        return jsonify({'success': False, 'error': 'The appeal service is temporarily unavailable.'}), 502

    return jsonify({'success': True})

@app.route('/report', methods=['GET', 'POST'])
def report():
    if 'user' not in session: return redirect(url_for('login'))
    if request.method == 'POST':
        # Collect Data
        report_type = request.form.get('report_type')
        target_name = request.form.get('target_name')
        server_origin = request.form.get('server_origin')
        reason = request.form.get('reason')
        evidence = request.form.get('evidence')
        is_anon = request.form.get('anonymous') == 'on'
        reporter_name = session['user']['username']
        reporter_id = session['user']['id']

        # Save to DB
        try:
            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute('''INSERT INTO reports (type, source, reporter_id, reported_name, server_origin, reason, evidence, is_anonymous) VALUES (%s, 'WEBSITE', %s, %s, %s, %s, %s, %s)''', (report_type, reporter_id, target_name, server_origin, reason, evidence, 1 if is_anon else 0))
            conn.commit()
            report_id = cursor.lastrowid
            cursor.close()
            conn.close()
        except Exception as e:
            print(f"DATABASE ERROR: {e}")
            return "Database Error", 500

        # Send to Discord
        send_report_bot_message(report_id, report_type, "WEBSITE", reporter_name, target_name, server_origin, reason, evidence, is_anon)
        return redirect(url_for('report_success', report_id=report_id))
    
    return render_template('report.html', user=session['user'], initial_type=request.args.get('type', 'PLAYER').upper())

@app.route('/report/success/<int:report_id>')
def report_success(report_id):
    if 'user' not in session: return redirect(url_for('login'))
    return render_template('report_success.html', user=session['user'], report_id=report_id)


# --- NAVIGATION / SUPPORT ENDPOINTS ---
@app.route('/support/general')
def support_general():
    return render_template('support_general.html', user=session.get('user'))

@app.route('/support/purchase')
def support_purchase():
    return redirect("https://store.majikku.org")

@app.route('/report/player')
def report_player():
    if 'user' not in session:
        return redirect(url_for('login'))
    return redirect(url_for('report', type='PLAYER'))

@app.route('/report/bug')
def report_bug():
    if 'user' not in session:
        return redirect(url_for('login'))
    return redirect(url_for('report', type='BUG'))

@app.route('/stats')
def player_stats():
    return render_template(
        'coming_soon.html',
        title='Player Stats',
        message='Player profiles and live network statistics are being connected to Majikku account data.',
        action_url='/',
        action_label='Return Home',
        user=session.get('user')
    )

@app.route('/leaderboards')
def leaderboards():
    return render_template(
        'coming_soon.html',
        title='Leaderboards',
        message='Majikku leaderboards are being prepared for the network launch.',
        action_url='/events',
        action_label='View Events',
        user=session.get('user')
    )

@app.route('/punishments/history')
def punishment_history():
    if 'user' not in session:
        return redirect(url_for('login'))
    return render_template(
        'coming_soon.html',
        title='Punishment History',
        message='This account endpoint is ready. The final step is connecting it to the shared punishment database so players only see their own verified history.',
        action_url='/appeal',
        action_label='Appeal a Punishment',
        user=session.get('user')
    )

@app.route('/favicon.ico')
def favicon():
    return send_from_directory(os.path.join(app.root_path, 'static'),'favicon.ico', mimetype='image/vnd.microsoft.icon')

if __name__ == '__main__':
    app.run(debug=os.getenv("FLASK_DEBUG", "").lower() in {"1", "true", "yes"})