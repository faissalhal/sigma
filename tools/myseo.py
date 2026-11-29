"""Passe SEO finale (checklist myseo), idempotente. À lancer après tout autre script : python3 tools/myseo.py

- titres > 65 caractères : on retire « | SIGMA ICC », puis titres courts de tools/titres_courts.py ;
- icônes de réseaux sociaux sans vraie adresse : retirées ;
- descriptions > 160 caractères : coupées proprement au dernier mot entier (meta description) ;
- images sans dimensions : width / height lus dans le fichier ;
- articles : auteur (organisation) avec son adresse ; organisation : nom légal et date de création ;
- chiffrage.html (page FR seule) : hreflang fr + x-default ;
- robots.txt (robots de recherche et d'IA), llms.txt, clé IndexNow ;
- sitemap.xml : lastmod mis à jour pour les pages réellement modifiées.
Usage : python3 tools/myseo.py [--date AAAA-MM-JJ]
"""
import glob, html, json, os, re, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from titres_courts import TITRES, MOTIFS

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOMAIN = "https://sigma-icc.ma"
EXCL = ("constra-main-main/", "projet2/", "plugins/", "tools/")
SUFFIXE = " | SIGMA ICC"
DATE = sys.argv[sys.argv.index("--date") + 1] if "--date" in sys.argv else None
INDEXNOW_KEY = "5f3c9a1e7b2d4e8fa06c1d93b7e25a48"
A_PROPOS = {"": "about.html", "en": "en/about.html", "ar": "ar/about.html"}


def taille_image(chemin):
    """(largeur, hauteur) d'un PNG, JPEG, GIF ou WebP, sans dépendance."""
    try:
        with open(chemin, "rb") as f:
            d = f.read(65536)
    except OSError:
        return None
    if d[:8] == b"\x89PNG\r\n\x1a\n":
        return struct.unpack(">II", d[16:24])
    if d[:6] in (b"GIF87a", b"GIF89a"):
        return struct.unpack("<HH", d[6:10])
    if d[:4] == b"RIFF" and d[8:12] == b"WEBP":
        if d[12:16] == b"VP8X":
            return 1 + int.from_bytes(d[24:27], "little"), 1 + int.from_bytes(d[27:30], "little")
        if d[12:16] == b"VP8 ":
            w, h = struct.unpack("<HH", d[26:30]); return w & 0x3FFF, h & 0x3FFF
    if d[:2] == b"\xff\xd8":
        i = 2
        while i < len(d) - 9:
            if d[i] != 0xFF:
                i += 1; continue
            m = d[i + 1]
            if m in (0xC0, 0xC1, 0xC2):
                h, w = struct.unpack(">HH", d[i + 5:i + 9]); return w, h
            i += 2 + struct.unpack(">H", d[i + 2:i + 4])[0]
    return None


def couper(txt, n=160):
    if len(txt) <= n:
        return txt
    t = txt[:n - 1]
    t = t[:t.rfind(" ")].rstrip(" ,;:–-")
    return t + "…"


def traiter(rel, h):
    base = os.path.dirname(rel)
    lang = rel.split("/")[0] if rel.split("/")[0] in ("en", "ar") else ""
    # 1. titres trop longs
    m = re.search(r"<title>(.*?)</title>", h, re.S)
    if m and len(html.unescape(m.group(1))) > 65 and m.group(1).endswith(SUFFIXE):
        court = m.group(1)[: -len(SUFFIXE)]
        h = h.replace(m.group(0), f"<title>{court}</title>", 1)
        for prop in ('property="og:title"', 'name="twitter:title"'):
            h = h.replace(f'<meta {prop} content="{m.group(1)}">', f'<meta {prop} content="{court}">')
    # 1 bis. titres courts écrits à la main, puis formules raccourcies
    m = re.search(r"<title>(.*?)</title>", h, re.S)
    if m:
        brut = html.unescape(m.group(1)); neuf = TITRES.get(rel, brut)
        for motif, rempl in MOTIFS:
            neuf = re.sub(motif, rempl, neuf)
        if neuf != brut:
            e = html.escape(neuf)
            h = h.replace(m.group(0), f"<title>{e}</title>", 1)
            h = re.sub(r'<meta property="og:title" content="[^"]*">', f'<meta property="og:title" content="{e}">', h, count=1)
            h = re.sub(r'<meta name="twitter:title" content="[^"]*">', f'<meta name="twitter:title" content="{e}">', h, count=1)
    # 1 ter. icônes de réseaux sociaux sans adresse réelle (liens vers l'accueil de Facebook, X…) : retirées
    h = re.sub(r'\s*<span class="reseaux">.*?</span>(?=</span>)', "", h, flags=re.S)
    h = re.sub(r'\s*<div class="reseaux">.*?</div>', "", h, flags=re.S)
    # 2. descriptions trop longues
    m = re.search(r'<meta name="description" content="([^"]*)">', h)
    if m and len(html.unescape(m.group(1))) > 160:
        neuf = html.escape(couper(html.unescape(m.group(1))), quote=True).replace("&#x27;", "'")
        h = h.replace(m.group(0), f'<meta name="description" content="{neuf}">', 1)
    # 3. dimensions des images
    def dims(mi):
        tag = mi.group(0)
        if " width=" in tag and " height=" in tag:
            return tag
        src = re.search(r'src="([^"]+)"', tag)
        if not src or src.group(1).startswith(("http", "data:")):
            return tag
        t = taille_image(os.path.normpath(os.path.join(ROOT, base, src.group(1))))
        if not t:
            return tag
        return tag.replace("<img ", f'<img width="{t[0]}" height="{t[1]}" ', 1)
    h = re.sub(r"<img\b[^>]*>", dims, h)
    # 4. auteur des articles et organisation
    auteur = f'"author": {{"@type": "Organization", "name": "SIGMA ICC", "url": "{DOMAIN}/{A_PROPOS[lang]}"}}'
    h = h.replace('"author": {"@type": "Organization", "name": "SIGMA ICC"}', auteur)
    if '"@id": "https://sigma-icc.ma/#entreprise", "name": "SIGMA ICC",' in h and '"legalName"' not in h:
        h = h.replace('"@id": "https://sigma-icc.ma/#entreprise", "name": "SIGMA ICC",',
                      '"@id": "https://sigma-icc.ma/#entreprise", "name": "SIGMA ICC", "legalName": "SIGMA ICC SARL", "foundingDate": "2022-02-17",', 1)
    # 5. chiffrage.html : page en français seulement
    if rel == "chiffrage.html" and 'rel="alternate" hreflang' not in h:
        h = h.replace(f'<link rel="canonical" href="{DOMAIN}/chiffrage.html">',
                      f'<link rel="canonical" href="{DOMAIN}/chiffrage.html">\n<link rel="alternate" hreflang="fr" href="{DOMAIN}/chiffrage.html">\n'
                      f'<link rel="alternate" hreflang="x-default" href="{DOMAIN}/chiffrage.html">', 1)
    return h


def url_de(rel):
    return f"{DOMAIN}/" + ("" if rel == "index.html" else rel[:-10] if rel.endswith("/index.html") else rel)


def main():
    modifies = []
    for f in sorted(glob.glob(os.path.join(ROOT, "**", "*.html"), recursive=True)):
        rel = os.path.relpath(f, ROOT).replace(os.sep, "/")
        if rel.startswith(EXCL) or rel.startswith("google"):
            continue
        h = open(f, encoding="utf-8").read()
        h2 = traiter(rel, h)
        if h2 != h:
            open(f, "w", encoding="utf-8").write(h2); modifies.append(rel)

    # robots.txt : un seul groupe pour tous les robots (Google, Bing, IA)
    robots = """# Robots de recherche et d'IA autorisés (Google, Bing, ChatGPT, Perplexity, Claude)
User-agent: *
User-agent: Googlebot
User-agent: Bingbot
User-agent: OAI-SearchBot
User-agent: ChatGPT-User
User-agent: PerplexityBot
User-agent: Claude-SearchBot
Allow: /
Disallow: /admin.html
Disallow: /demande-envoye.html
Disallow: /en/demande-envoye.html
Disallow: /ar/demande-envoye.html
Disallow: /constra-main-main/
Disallow: /projet2/
Disallow: /tools/
Disallow: /*?

Sitemap: https://sigma-icc.ma/sitemap.xml
"""
    open(os.path.join(ROOT, "robots.txt"), "w", encoding="utf-8").write(robots)
    open(os.path.join(ROOT, INDEXNOW_KEY + ".txt"), "w", encoding="utf-8").write(INDEXNOW_KEY)

    # sitemap : lastmod des pages modifiées
    if DATE and modifies:
        sp = os.path.join(ROOT, "sitemap.xml"); s = open(sp, encoding="utf-8").read()
        for rel in modifies:
            u = re.escape(url_de(rel))
            s = re.sub(rf"(<loc>{u}</loc>\s*<lastmod>)[^<]+(</lastmod>)", rf"\g<1>{DATE}\g<2>", s)
        open(sp, "w", encoding="utf-8").write(s)
    print(len(modifies), "pages modifiées")
    for r in modifies[:5]:
        print("  ", r)


if __name__ == "__main__":
    main()
