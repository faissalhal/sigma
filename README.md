# Site SIGMA ICC (sigma-icc.ma)

Site statique publié par GitHub Pages. Les pages HTML sont modifiées par les scripts de `tools/` (idempotents).

Ordre conseillé après une modification :
1. le ou les scripts concernés (`tools/articles_seo.py`, `tools/articles_i18n.py`, `tools/ux_pages.py`, `tools/mise_en_page.py`) ;
2. **toujours en dernier** : `python3 tools/myseo.py --date AAAA-MM-JJ` (titres, descriptions, images, données structurées, robots.txt, IndexNow, lastmod du sitemap).
