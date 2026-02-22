#!/usr/bin/env python3
import json, os, sys, csv, io

results_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'results')

# Parse args
limit = None
out_csv = False
for arg in sys.argv[1:]:
    if arg == '--csv':
        out_csv = True
    elif arg.isdigit():
        limit = int(arg)

offers = []
for d in os.listdir(results_dir):
    fp = os.path.join(results_dir, d, 'opis-metadane-i-ocena.json')
    if not os.path.exists(fp):
        continue
    with open(fp) as f:
        data = json.load(f)
    scoring = data['scoring']
    offers.append({
        'score': scoring['score'],
        'price': data['listing'].get('price'),
        'title': data['listing']['title'],
        'url': data['url'],
        'summary': scoring.get('workshopSuitability') or scoring.get('reasoning', ''),
        'pros': ' | '.join(scoring.get('pros', [])),
        'cons': ' | '.join(scoring.get('cons', [])),
    })

offers.sort(key=lambda x: (-x['score'], x['price'] or 0))
if limit:
    offers = offers[:limit]

if out_csv:
    w = csv.writer(sys.stdout)
    w.writerow(['#', 'Score', 'Price', 'Title', 'Summary', 'Pros', 'Cons', 'URL'])
    for i, o in enumerate(offers, 1):
        p = int(o['price']) if o['price'] else ''
        w.writerow([i, o['score'], p, o['title'], o['summary'], o['pros'], o['cons'], o['url']])
else:
    hdr = f"{'#':>2}  {'SCORE':>5}  {'PRICE':>13}  {'TITLE':<40}  {'SUMMARY':<80}  {'PROS':<80}  {'CONS':<80}  URL"
    print(hdr)
    print("-" * len(hdr))
    for i, o in enumerate(offers, 1):
        p = f"{o['price']:,.0f} zł" if o['price'] else "n/a"
        print(f"{i:>2}  {o['score']:>4}/10  {p:>13}  {o['title'][:40]:<40}  {o['summary'][:80]:<80}  {o['pros'][:80]:<80}  {o['cons'][:80]:<80}  {o['url']}")
