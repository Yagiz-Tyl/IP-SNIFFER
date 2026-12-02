"""
IPTrace — authorized tracking-link demo & dashboard
=====================================================
Bir takip linki uretir; tiklayanin IP'sini, yaklasik konumunu (GeoIP),
tarayici/isletim sistemi bilgisini, VPN/proxy/bot isaretini yakalar ve
kullaniciyi gercek hedefe yonlendirir. Panel sifre korumalidir.
Guvenlik-farkindalik demolari ve RIZASI OLAN testler icindir.

Kurulum:   pip install -r requirements.txt
Calistir:  python app.py   ->  http://localhost:5000

Ortam degiskenleri (opsiyonel):
    IPTRACE_PASSWORD   panel sifresi (varsayilan: admin — MUTLAKA degistir)
    IPTRACE_SECRET     oturum imza anahtari (varsayilan rastgele uretilir)
    TG_BOT_TOKEN       Telegram bot token'i  (her tiklamada bildirim)
    TG_CHAT_ID         Telegram chat id
"""

import os
import re
import secrets
import sqlite3
import datetime
import functools
from collections import Counter
from flask import (
    Flask, request, redirect, g, render_template,
    url_for, abort, session, flash,
)

try:
    import requests
except ImportError:
    requests = None

app = Flask(__name__)
app.secret_key = os.environ.get("IPTRACE_SECRET") or secrets.token_hex(16)

DB_PATH = os.environ.get("IPTRACE_DB", "iptrace.db")
PANEL_PASSWORD = os.environ.get("IPTRACE_PASSWORD", "admin")
TG_TOKEN = os.environ.get("TG_BOT_TOKEN")
TG_CHAT = os.environ.get("TG_CHAT_ID")


# ------------------------------------------------------------------ DB
def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def _close(_exc):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def _columns(con, table):
    return {r[1] for r in con.execute(f"PRAGMA table_info({table})").fetchall()}


def init_db():
    con = sqlite3.connect(DB_PATH)
    con.executescript(
        """
        CREATE TABLE IF NOT EXISTS links (
            id          TEXT PRIMARY KEY,
            target      TEXT NOT NULL,
            label       TEXT,
            transparent INTEGER NOT NULL DEFAULT 0,
            short       TEXT,
            created     TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS hits (
            id       INTEGER PRIMARY KEY AUTOINCREMENT,
            link_id  TEXT NOT NULL,
            ip       TEXT,
            ua       TEXT,
            browser  TEXT,
            os       TEXT,
            referer  TEXT,
            country  TEXT,
            region   TEXT,
            city     TEXT,
            lat      REAL,
            lon      REAL,
            isp      TEXT,
            proxy    INTEGER DEFAULT 0,
            hosting  INTEGER DEFAULT 0,
            mobile   INTEGER DEFAULT 0,
            ts       TEXT NOT NULL
        );
        """
    )
    # Eski veritabanlarini sessizce guncelle (yeni kolonlar)
    for col, ddl in [
        ("transparent", "ALTER TABLE links ADD COLUMN transparent INTEGER NOT NULL DEFAULT 0"),
        ("short", "ALTER TABLE links ADD COLUMN short TEXT"),
    ]:
        if col not in _columns(con, "links"):
            con.execute(ddl)
    for col, ddl in [
        ("proxy", "ALTER TABLE hits ADD COLUMN proxy INTEGER DEFAULT 0"),
        ("hosting", "ALTER TABLE hits ADD COLUMN hosting INTEGER DEFAULT 0"),
        ("mobile", "ALTER TABLE hits ADD COLUMN mobile INTEGER DEFAULT 0"),
    ]:
        if col not in _columns(con, "hits"):
            con.execute(ddl)
    con.commit()
    con.close()


# --------------------------------------------------------------- auth
def login_required(view):
    @functools.wraps(view)
    def wrapped(*a, **kw):
        if not session.get("auth"):
            return redirect(url_for("login", next=request.path))
        return view(*a, **kw)
    return wrapped


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        if request.form.get("password") == PANEL_PASSWORD:
            session["auth"] = True
            session.permanent = True
            return redirect(request.args.get("next") or url_for("dashboard"))
        flash("Hatalı şifre")
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


# ------------------------------------------------------------- helpers
def client_ip():
    xff = request.headers.get("X-Forwarded-For", "")
    if xff:
        return xff.split(",")[0].strip()
    return request.remote_addr or ""


def parse_ua(ua: str):
    ua = ua or ""
    browser = "Bilinmiyor"
    for name, pat in [
        ("Edge", r"Edg"), ("Opera", r"OPR|Opera"), ("Chrome", r"Chrome"),
        ("Firefox", r"Firefox"), ("Safari", r"Safari"),
    ]:
        if re.search(pat, ua):
            browser = name
            break
    os_name = "Bilinmiyor"
    for name, pat in [
        ("Android", r"Android"), ("iOS", r"iPhone|iPad"),
        ("Windows", r"Windows"), ("macOS", r"Mac OS X|Macintosh"),
        ("Linux", r"Linux"),
    ]:
        if re.search(pat, ua):
            os_name = name
            break
    # kaba bot tespiti (user-agent'tan)
    is_bot = bool(re.search(r"bot|crawl|spider|curl|wget|python-requests|headless", ua, re.I))
    return browser, os_name, is_bot


# Ayni IP'yi tekrar tekrar sorgulamamak icin basit onbellek (limit yakmaz)
_geo_cache = {}


def _geo_ipapi(ip):
    """Birincil: ip-api (proxy/hosting/mobile bayraklari burada)."""
    url = (
        f"http://ip-api.com/json/{ip}"
        "?fields=status,country,regionName,city,lat,lon,isp,proxy,hosting,mobile"
    )
    r = requests.get(url, timeout=4).json()
    if r.get("status") == "success":
        return {
            "country": r.get("country"), "region": r.get("regionName"),
            "city": r.get("city"), "lat": r.get("lat"), "lon": r.get("lon"),
            "isp": r.get("isp"),
            "proxy": 1 if r.get("proxy") else 0,
            "hosting": 1 if r.get("hosting") else 0,
            "mobile": 1 if r.get("mobile") else 0,
        }
    return None


def _geo_ipwho(ip):
    """Yedek: ip-api limite takilinca (HTTPS, anahtarsiz)."""
    r = requests.get(f"https://ipwho.is/{ip}", timeout=4).json()
    if r.get("success"):
        conn = r.get("connection") or {}
        return {
            "country": r.get("country"), "region": r.get("region"),
            "city": r.get("city"), "lat": r.get("latitude"), "lon": r.get("longitude"),
            "isp": conn.get("isp") or conn.get("org"),
            "proxy": 0, "hosting": 0, "mobile": 0,
        }
    return None


def geoip(ip: str):
    if requests is None or ip in ("127.0.0.1", "::1", "localhost", ""):
        return {}
    if ip in _geo_cache:
        return _geo_cache[ip]
    geo = None
    for provider in (_geo_ipapi, _geo_ipwho):
        try:
            geo = provider(ip)
            if geo:
                break
        except Exception:
            geo = None
    if geo:
        _geo_cache[ip] = geo   # sadece basarili sonucu onbellekle
        return geo
    return {}


def notify_telegram(link, geo, ip, browser, os_name, flags):
    if not (TG_TOKEN and TG_CHAT and requests):
        return
    loc = ", ".join(x for x in [geo.get("city"), geo.get("country")] if x) or "?"
    tag = " ".join(flags) or "-"
    text = (
        f"\U0001F3AF Yeni tiklama\nLink: {link['label'] or link['id']}\n"
        f"IP: {ip}\nKonum: {loc}\nISP: {geo.get('isp') or '?'}\n"
        f"Cihaz: {browser} / {os_name}\nBayrak: {tag}"
    )
    try:
        requests.post(
            f"https://api.telegram.org/bot{TG_TOKEN}/sendMessage",
            json={"chat_id": TG_CHAT, "text": text}, timeout=4,
        )
    except Exception:
        pass


def record_hit(link):
    ip = client_ip()
    ua = request.headers.get("User-Agent", "")
    browser, os_name, is_bot = parse_ua(ua)
    geo = geoip(ip)
    db = get_db()
    db.execute(
        """INSERT INTO hits
           (link_id, ip, ua, browser, os, referer, country, region, city,
            lat, lon, isp, proxy, hosting, mobile, ts)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (
            link["id"], ip, ua, browser, os_name,
            request.headers.get("Referer"),
            geo.get("country"), geo.get("region"), geo.get("city"),
            geo.get("lat"), geo.get("lon"), geo.get("isp"),
            geo.get("proxy", 0), geo.get("hosting", 0) or (1 if is_bot else 0),
            geo.get("mobile", 0),
            datetime.datetime.now().isoformat(timespec="seconds"),
        ),
    )
    db.commit()
    flags = []
    if geo.get("proxy"):
        flags.append("VPN/Proxy")
    if geo.get("hosting") or is_bot:
        flags.append("Hosting/Bot")
    notify_telegram(link, geo, ip, browser, os_name, flags)


# -------------------------------------------------------------- routes
@app.route("/t/<link_id>")
def track(link_id):
    db = get_db()
    link = db.execute("SELECT * FROM links WHERE id=?", (link_id,)).fetchone()
    if not link:
        abort(404)

    # Etik seffaf mod: once bilgilendir, onaydan sonra logla
    if link["transparent"] and not request.args.get("go"):
        return render_template("consent.html", link=link)

    record_hit(link)
    return redirect(link["target"])


@app.route("/")
@login_required
def dashboard():
    db = get_db()
    stats = {
        "links": db.execute("SELECT COUNT(*) c FROM links").fetchone()["c"],
        "hits": db.execute("SELECT COUNT(*) c FROM hits").fetchone()["c"],
        "uniques": db.execute("SELECT COUNT(DISTINCT ip) c FROM hits").fetchone()["c"],
    }
    links = db.execute(
        """SELECT l.*, COUNT(h.id) AS clicks FROM links l
           LEFT JOIN hits h ON h.link_id = l.id
           GROUP BY l.id ORDER BY l.created DESC"""
    ).fetchall()
    hits = db.execute("SELECT * FROM hits ORDER BY id DESC LIMIT 100").fetchall()
    markers = db.execute(
        """SELECT lat, lon, city, country, ip FROM hits
           WHERE lat IS NOT NULL AND lon IS NOT NULL ORDER BY id DESC LIMIT 200"""
    ).fetchall()
    return render_template(
        "dashboard.html", stats=stats, links=links, hits=hits,
        markers=[dict(m) for m in markers],
        base=request.host_url.rstrip("/"), tg_on=bool(TG_TOKEN and TG_CHAT),
    )


@app.route("/link/<link_id>")
@login_required
def link_detail(link_id):
    db = get_db()
    link = db.execute("SELECT * FROM links WHERE id=?", (link_id,)).fetchone()
    if not link:
        abort(404)
    hits = db.execute(
        "SELECT * FROM hits WHERE link_id=? ORDER BY id DESC", (link_id,)
    ).fetchall()
    # gun bazli zaman serisi
    by_day = Counter(h["ts"][:10] for h in hits)
    series = sorted(by_day.items())
    uniq = len({h["ip"] for h in hits})
    flagged = sum(1 for h in hits if h["proxy"] or h["hosting"])
    return render_template(
        "link_detail.html", link=link, hits=hits,
        labels=[d for d, _ in series], counts=[c for _, c in series],
        uniq=uniq, flagged=flagged, base=request.host_url.rstrip("/"),
    )


def shorten_url(url):
    """Ucretsiz, anahtarsiz kisaltici. Turkiye'de calisan TinyURL once,
    olmazsa is.gd yedek. Hicbiri olmazsa None (panel tam linki gosterir)."""
    if requests is None:
        return None
    import urllib.parse
    enc = urllib.parse.quote(url, safe="")
    for api in (
        "https://tinyurl.com/api-create.php?url=" + enc,
        "https://is.gd/create.php?format=simple&url=" + enc,
    ):
        try:
            r = requests.get(api, timeout=5)
            if r.status_code == 200 and r.text.strip().startswith("http"):
                return r.text.strip()
        except Exception:
            continue
    return None


@app.route("/create", methods=["POST"])
@login_required
def create():
    target = (request.form.get("target") or "").strip()
    if not target:
        return redirect(url_for("dashboard"))
    if not re.match(r"^https?://", target):
        target = "https://" + target
    link_id = secrets.token_urlsafe(5)
    full = request.host_url.rstrip("/") + "/t/" + link_id
    short = shorten_url(full)
    db = get_db()
    db.execute(
        "INSERT INTO links (id, target, label, transparent, short, created) VALUES (?,?,?,?,?,?)",
        (
            link_id, target, request.form.get("label"),
            1 if request.form.get("transparent") else 0, short,
            datetime.datetime.now().isoformat(timespec="seconds"),
        ),
    )
    db.commit()
    return redirect(url_for("dashboard"))


@app.route("/link/<link_id>/delete", methods=["POST"])
@login_required
def delete_link(link_id):
    db = get_db()
    db.execute("DELETE FROM hits WHERE link_id=?", (link_id,))
    db.execute("DELETE FROM links WHERE id=?", (link_id,))
    db.commit()
    return redirect(url_for("dashboard"))


@app.route("/favicon.ico")
def favicon():
    return ("", 204)


# WSGI sunucularinda (gunicorn / Render) da tablolar hazir olsun
init_db()


if __name__ == "__main__":
    if PANEL_PASSWORD == "admin":
        print("[!] Panel sifresi 'admin' — IPTRACE_PASSWORD ile degistir.")
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 8000)), debug=False)
