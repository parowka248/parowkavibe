#!/usr/bin/env python3
"""
Generate a static HTML report of scraped offers.

Usage:
    python3 report.py                # all results, opens report.html
    python3 report.py 20             # top 20
    python3 report.py --out my.html  # custom output path
"""
import json, os, sys, html

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
RESULTS_DIR = os.path.join(SCRIPT_DIR, 'results')

# print hello

def load_offers(limit=None):
    offers = []
    for d in os.listdir(RESULTS_DIR):
        fp = os.path.join(RESULTS_DIR, d, 'opis-metadane-i-ocena.json')
        if not os.path.exists(fp):
            continue
        with open(fp) as f:
            data = json.load(f)
        data['_dir'] = d
        offers.append(data)
    offers.sort(key=lambda x: (-x['scoring']['score'], x['listing'].get('price') or 0))
    if limit:
        offers = offers[:limit]
    return offers


def score_color(score):
    if score >= 8: return '#22c55e'
    if score >= 6: return '#84cc16'
    if score >= 4: return '#eab308'
    if score >= 2: return '#f97316'
    return '#ef4444'


def score_bg(score):
    if score >= 8: return '#f0fdf4'
    if score >= 6: return '#f7fee7'
    if score >= 4: return '#fefce8'
    if score >= 2: return '#fff7ed'
    return '#fef2f2'


def fmt_price(price):
    if not price:
        return 'n/a'
    return f'{int(price):,} zł'.replace(',', ' ')


def e(text):
    return html.escape(str(text or ''))


def build_card(offer, rank):
    listing = offer['listing']
    scoring = offer['scoring']
    score = scoring.get('score', -1)
    price = listing.get('price')
    title = listing.get('title', '')
    url = offer.get('url', '')
    location = listing.get('location', '')
    area = listing.get('area')
    plot = listing.get('plotArea')
    images = listing.get('images', [])
    pros = scoring.get('pros', [])
    cons = scoring.get('cons', [])
    workshop = scoring.get('workshopSuitability', '')
    commute = scoring.get('commuteAssessment', '')
    reasoning = scoring.get('reasoning', '')
    description = listing.get('description', '')
    # Clean HTML from description
    import re
    description_clean = re.sub(r'<[^>]+>', ' ', description)
    description_clean = re.sub(r'\s+', ' ', description_clean).strip()[:500]

    # Build image gallery HTML — gallery div holds all URLs in data attr for lightbox slideshow
    all_urls = [img.get('url', '') for img in images if img.get('url')]
    urls_b64 = __import__('base64').b64encode(json.dumps(all_urls).encode()).decode()
    img_html = ''
    for idx, img in enumerate(images[:8]):
        img_url = img.get('url', '')
        if img_url:
            img_html += f'<img src="{e(img_url)}" loading="lazy" data-idx="{idx}" onclick="openSlideshow(this)">'

    remaining = len(images) - 8
    if remaining > 0:
        img_html += f'<div class="more-photos">+{remaining} more</div>'

    # Stats pills
    stats = []
    if area:
        stats.append(f'<span class="pill">📐 {int(area):,} m²</span>'.replace(',', ' '))
    if plot and plot != area:
        stats.append(f'<span class="pill">🏞️ {int(plot):,} m² działka</span>'.replace(',', ' '))
    if listing.get('rooms'):
        stats.append(f'<span class="pill">🚪 {listing["rooms"]} pok.</span>')
    if listing.get('buildYear'):
        stats.append(f'<span class="pill">🏗️ {listing["buildYear"]}</span>')
    if listing.get('marketType'):
        stats.append(f'<span class="pill">{e(listing["marketType"])}</span>')

    return f'''
    <div class="card" style="border-left: 4px solid {score_color(score)}; background: {score_bg(score)}">
      <div class="card-header">
        <div class="rank">#{rank}</div>
        <div class="score" style="background: {score_color(score)}">{score}/10</div>
        <div class="title-block">
          <a href="{e(url)}" target="_blank" class="title">{e(title)}</a>
          <div class="location">{e(location)}</div>
        </div>
        <div class="price">{fmt_price(price)}</div>
      </div>

      <div class="stats">{' '.join(stats)}</div>

      <div class="gallery" data-urls="{urls_b64}">{img_html}</div>

      <div class="assessment">
        <div class="assessment-item">
          <strong>🔧 Warsztat:</strong> {e(workshop)}
        </div>
        <div class="assessment-item">
          <strong>🚗 Dojazd:</strong> {e(commute)}
        </div>
      </div>

      <div class="pros-cons">
        <div class="pros">
          {''.join(f'<div class="pro-item">✅ {e(p)}</div>' for p in pros)}
        </div>
        <div class="cons">
          {''.join(f'<div class="con-item">❌ {e(c)}</div>' for c in cons)}
        </div>
      </div>

      <details class="description">
        <summary>Reasoning & opis</summary>
        <p><strong>Ocena LLM:</strong> {e(reasoning)}</p>
        <p class="desc-text">{e(description_clean)}</p>
      </details>
    </div>
    '''


def build_html(offers):
    cards = '\n'.join(build_card(o, i) for i, o in enumerate(offers, 1))

    score_counts = {}
    for o in offers:
        s = o['scoring']['score']
        score_counts[s] = score_counts.get(s, 0) + 1

    stats_bar = ''
    for s in sorted(score_counts.keys(), reverse=True):
        c = score_counts[s]
        stats_bar += f'<span class="stat-pill" style="background:{score_color(s)}">{s}/10: {c}</span> '

    return f'''<!DOCTYPE html>
<html lang="pl">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>WestCoastChoppers - Property Report</title>
<style>
  * {{ margin: 0; padding: 0; box-sizing: border-box; }}
  body {{
    font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
    background: #f1f5f9; color: #1e293b; line-height: 1.5;
  }}
  .header {{
    background: linear-gradient(135deg, #1e293b, #334155);
    color: white; padding: 2rem; text-align: center;
  }}
  .header h1 {{ font-size: 1.8rem; margin-bottom: 0.5rem; }}
  .header p {{ opacity: 0.8; }}
  .stats-bar {{
    display: flex; gap: 0.5rem; justify-content: center;
    flex-wrap: wrap; margin-top: 1rem;
  }}
  .stat-pill {{
    padding: 0.25rem 0.75rem; border-radius: 999px; color: white;
    font-size: 0.8rem; font-weight: 600;
  }}
  .controls {{
    max-width: 1200px; margin: 1rem auto; padding: 0 1rem;
    display: flex; gap: 0.75rem; flex-wrap: wrap; align-items: center;
  }}
  .controls input, .controls select {{
    padding: 0.5rem 0.75rem; border: 1px solid #cbd5e1;
    border-radius: 0.5rem; font-size: 0.9rem; background: white;
  }}
  .controls input {{ flex: 1; min-width: 200px; }}
  .controls label {{ font-size: 0.85rem; color: #64748b; }}
  .container {{ max-width: 1200px; margin: 0 auto; padding: 1rem; }}
  .card {{
    background: white; border-radius: 0.75rem; padding: 1.25rem;
    margin-bottom: 1rem; box-shadow: 0 1px 3px rgba(0,0,0,0.08);
    transition: box-shadow 0.2s;
  }}
  .card:hover {{ box-shadow: 0 4px 12px rgba(0,0,0,0.12); }}
  .card-header {{
    display: flex; align-items: center; gap: 0.75rem;
    margin-bottom: 0.75rem; flex-wrap: wrap;
  }}
  .rank {{
    font-size: 0.8rem; font-weight: 700; color: #94a3b8;
    min-width: 2rem;
  }}
  .score {{
    color: white; font-weight: 700; padding: 0.3rem 0.6rem;
    border-radius: 0.4rem; font-size: 0.9rem; white-space: nowrap;
  }}
  .title-block {{ flex: 1; min-width: 200px; }}
  .title {{
    font-size: 1.1rem; font-weight: 600; color: #1e40af;
    text-decoration: none;
  }}
  .title:hover {{ text-decoration: underline; }}
  .location {{ font-size: 0.85rem; color: #64748b; margin-top: 0.15rem; }}
  .price {{
    font-size: 1.3rem; font-weight: 700; color: #059669;
    white-space: nowrap;
  }}
  .stats {{
    display: flex; gap: 0.4rem; flex-wrap: wrap;
    margin-bottom: 0.75rem;
  }}
  .pill {{
    background: #e2e8f0; padding: 0.2rem 0.6rem;
    border-radius: 999px; font-size: 0.8rem; color: #475569;
  }}
  .gallery {{
    display: flex; gap: 0.4rem; overflow-x: auto;
    padding-bottom: 0.5rem; margin-bottom: 0.75rem;
  }}
  .gallery img {{
    height: 120px; width: auto; border-radius: 0.4rem;
    object-fit: cover; cursor: pointer; flex-shrink: 0;
    transition: transform 0.2s;
  }}
  .gallery img:hover {{ transform: scale(1.05); }}
  .more-photos {{
    display: flex; align-items: center; justify-content: center;
    min-width: 80px; height: 120px; background: #e2e8f0;
    border-radius: 0.4rem; font-size: 0.85rem; color: #64748b;
    font-weight: 600;
  }}
  .assessment {{
    display: grid; grid-template-columns: 1fr 1fr; gap: 0.5rem;
    margin-bottom: 0.75rem;
  }}
  .assessment-item {{
    font-size: 0.85rem; padding: 0.5rem 0.75rem;
    background: #f8fafc; border-radius: 0.4rem;
  }}
  .pros-cons {{
    display: grid; grid-template-columns: 1fr 1fr; gap: 0.5rem;
    margin-bottom: 0.5rem;
  }}
  .pro-item {{ font-size: 0.85rem; color: #166534; margin-bottom: 0.2rem; }}
  .con-item {{ font-size: 0.85rem; color: #991b1b; margin-bottom: 0.2rem; }}
  .description {{
    font-size: 0.85rem; color: #64748b; cursor: pointer;
    padding: 0.5rem 0;
  }}
  .description summary {{
    font-weight: 600; color: #475569;
  }}
  .description p {{ margin-top: 0.5rem; }}
  .desc-text {{ color: #94a3b8; font-style: italic; }}

  .lightbox {{
    display: none; position: fixed; top: 0; left: 0; width: 100%; height: 100%;
    background: rgba(0,0,0,0.9); z-index: 1000; cursor: pointer;
    justify-content: center; align-items: center;
  }}
  .lightbox.active {{ display: flex; }}
  .lightbox img {{
    max-width: 95vw; max-height: 95vh; object-fit: contain;
    border-radius: 0.5rem;
  }}

  .lb-arrow {{
    position: absolute; top: 50%; transform: translateY(-50%);
    background: rgba(255,255,255,0.15); color: white; border: none;
    font-size: 2rem; padding: 0.8rem 1rem; cursor: pointer;
    border-radius: 0.4rem; line-height: 1; z-index: 1001;
  }}
  .lb-arrow:hover {{ background: rgba(255,255,255,0.3); }}
  .lb-prev {{ left: 1rem; }}
  .lb-next {{ right: 1rem; }}
  .lb-counter {{
    position: absolute; bottom: 1.5rem; left: 50%;
    transform: translateX(-50%); color: rgba(255,255,255,0.8);
    font-size: 0.9rem;
  }}

  .hidden {{ display: none !important; }}

  @media (max-width: 768px) {{
    .card-header {{ flex-direction: column; align-items: flex-start; }}
    .assessment, .pros-cons {{ grid-template-columns: 1fr; }}
    .price {{ font-size: 1.1rem; }}
    .gallery img {{ height: 90px; }}
  }}
</style>
</head>
<body>

<div class="header">
  <h1>WestCoastChoppers</h1>
  <p>{len(offers)} offers scored &middot; looking for workshop property near Warsaw</p>
  <div class="stats-bar">{stats_bar}</div>
</div>

<div class="controls">
  <input type="text" id="search" placeholder="Search title, location..." oninput="filterCards()">
  <label>Min score:</label>
  <select id="minScore" onchange="filterCards()">
    <option value="0">All</option>
    <option value="5">5+</option>
    <option value="6">6+</option>
    <option value="7">7+</option>
    <option value="8">8+</option>
  </select>
  <label>Max price:</label>
  <select id="maxPrice" onchange="filterCards()">
    <option value="0">Any</option>
    <option value="500000">500k</option>
    <option value="750000">750k</option>
    <option value="1000000">1M</option>
    <option value="1500000">1.5M</option>
  </select>
</div>

<div class="container" id="cards">
{cards}
</div>

<div class="lightbox" id="lightbox" onclick="if(event.target===this)closeLightbox()">
  <button class="lb-arrow lb-prev" onclick="lbNav(-1)">&#10094;</button>
  <img id="lightbox-img" src="">
  <button class="lb-arrow lb-next" onclick="lbNav(1)">&#10095;</button>
  <div class="lb-counter" id="lb-counter"></div>
</div>

<script>
var lbUrls = [];
var lbIdx = 0;

function openSlideshow(img) {{
  var gallery = img.closest('.gallery');
  lbUrls = JSON.parse(atob(gallery.dataset.urls));
  lbIdx = parseInt(img.dataset.idx) || 0;
  lbShow();
  document.getElementById('lightbox').classList.add('active');
}}
function lbShow() {{
  document.getElementById('lightbox-img').src = lbUrls[lbIdx];
  document.getElementById('lb-counter').textContent = (lbIdx + 1) + ' / ' + lbUrls.length;
}}
function lbNav(dir) {{
  lbIdx = (lbIdx + dir + lbUrls.length) % lbUrls.length;
  lbShow();
}}
function closeLightbox() {{
  document.getElementById('lightbox').classList.remove('active');
}}
document.addEventListener('keydown', e => {{
  if (e.key === 'Escape') closeLightbox();
  if (!document.getElementById('lightbox').classList.contains('active')) return;
  if (e.key === 'ArrowLeft') lbNav(-1);
  if (e.key === 'ArrowRight') lbNav(1);
}});

function filterCards() {{
  const search = document.getElementById('search').value.toLowerCase();
  const minScore = parseInt(document.getElementById('minScore').value) || 0;
  const maxPrice = parseInt(document.getElementById('maxPrice').value) || Infinity;

  document.querySelectorAll('.card').forEach(card => {{
    const text = card.textContent.toLowerCase();
    const scoreEl = card.querySelector('.score');
    const score = parseInt(scoreEl?.textContent) || 0;
    const priceText = card.querySelector('.price')?.textContent || '';
    const price = parseInt(priceText.replace(/[^\\d]/g, '')) || 0;

    const matchSearch = !search || text.includes(search);
    const matchScore = score >= minScore;
    const matchPrice = maxPrice === Infinity || !price || price <= maxPrice;

    card.classList.toggle('hidden', !(matchSearch && matchScore && matchPrice));
  }});
}}
</script>

</body>
</html>'''


def main():
    limit = None
    out_path = os.path.join(SCRIPT_DIR, 'report.html')

    args = sys.argv[1:]
    i = 0
    while i < len(args):
        if args[i] == '--out' and i + 1 < len(args):
            out_path = args[i + 1]
            i += 2
        elif args[i].isdigit():
            limit = int(args[i])
            i += 1
        else:
            i += 1

    offers = load_offers(limit)
    print(f'Loaded {len(offers)} offers')

    html_content = build_html(offers)
    with open(out_path, 'w', encoding='utf-8') as f:
        f.write(html_content)

    print(f'Report saved to {out_path}')
    print(f'Open in browser: file://{os.path.abspath(out_path)}')


if __name__ == '__main__':
    main()
