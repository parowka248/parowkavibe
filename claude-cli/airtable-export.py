#!/usr/bin/env python3
"""
Export scraped offers to Airtable.

Usage:
    python3 airtable-export.py             # export all offers
    python3 airtable-export.py 20          # export top 20 by score
    python3 airtable-export.py --dry-run   # preview without sending

Env vars (from .env):
    AIRTABLE_PAT         - Personal access token
    AIRTABLE_BASE_ID     - Base ID (starts with app...)
    AIRTABLE_TABLE_NAME  - Table name (default: Offers)

The script creates the table fields automatically on first record.
Airtable attachment fields accept URLs - images will be visible inline.
"""
import json, os, sys, time, urllib.request, urllib.error

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
RESULTS_DIR = os.path.join(SCRIPT_DIR, 'results')
AIRTABLE_API = 'https://api.airtable.com/v0'
BATCH_SIZE = 10  # Airtable max per request


def load_env():
    """Load .env file into os.environ."""
    env_path = os.path.join(SCRIPT_DIR, '.env')
    if not os.path.exists(env_path):
        return
    with open(env_path) as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith('#') or '=' not in line:
                continue
            key, _, val = line.partition('=')
            os.environ.setdefault(key.strip(), val.strip())


def load_offers(limit=None):
    offers = []
    for d in os.listdir(RESULTS_DIR):
        fp = os.path.join(RESULTS_DIR, d, 'opis-metadane-i-ocena.json')
        if not os.path.exists(fp):
            continue
        with open(fp) as f:
            data = json.load(f)
        offers.append(data)

    offers.sort(key=lambda x: (-x['scoring']['score'], x['listing'].get('price') or 0))
    if limit:
        offers = offers[:limit]
    return offers


def offer_to_record(offer):
    listing = offer['listing']
    scoring = offer['scoring']

    # Build image attachments (Airtable downloads from URLs)
    images = []
    for img in listing.get('images', []):
        url = img.get('url', '')
        if url.startswith('http'):
            images.append({'url': url})

    # Rich text description (markdown supported in long text fields)
    pros = scoring.get('pros', [])
    cons = scoring.get('cons', [])

    pros_text = '\n'.join(f'+ {p}' for p in pros) if pros else ''
    cons_text = '\n'.join(f'- {c}' for c in cons) if cons else ''

    additional = listing.get('additionalInfo', {})
    info_lines = [f'{k}: {v}' for k, v in additional.items()
                  if k not in ('price', 'Price', 'price_per_m', 'Price_per_m', 'm', 'Area')]

    fields = {
        'Offer ID': offer.get('id', ''),
        'Score': scoring.get('score', -1),
        'Title': listing.get('title', ''),
        'Price (PLN)': listing.get('price') or None,
        'Price/m²': listing.get('pricePerMeter') or None,
        'Area (m²)': listing.get('area') or None,
        'Plot (m²)': listing.get('plotArea') or None,
        'Location': listing.get('location', ''),
        'URL': offer.get('url', ''),
        'Workshop Suitability': scoring.get('workshopSuitability', ''),
        'Commute': scoring.get('commuteAssessment', ''),
        'Reasoning': scoring.get('reasoning', ''),
        'Pros': pros_text,
        'Cons': cons_text,
        'Property Type': listing.get('propertyType') or additional.get('type', ''),
        'Building Type': listing.get('buildingType') or additional.get('building_type', ''),
        'Market': listing.get('marketType') or additional.get('market', ''),
        'Build Year': listing.get('buildYear') or None,
        'Rooms': listing.get('rooms') or None,
        'Additional Info': '\n'.join(info_lines) if info_lines else '',
        'Description': (listing.get('description', '') or '')[:100000],
        'Scraped At': offer.get('scrapedAt', ''),
    }

    if images:
        fields['Photos'] = images

    # Remove None values (Airtable doesn't like null for number fields)
    fields = {k: v for k, v in fields.items() if v is not None}

    return {'fields': fields}


def airtable_request(method, url, pat, data=None):
    body = json.dumps(data).encode() if data else None
    req = urllib.request.Request(
        url,
        data=body,
        method=method,
        headers={
            'Authorization': f'Bearer {pat}',
            'Content-Type': 'application/json',
        },
    )
    try:
        with urllib.request.urlopen(req) as resp:
            return json.loads(resp.read())
    except urllib.error.HTTPError as e:
        error_body = e.read().decode()
        print(f'  Airtable API error {e.code}: {error_body}', file=sys.stderr)
        raise


FIELD_SCHEMA = [
    ('Offer ID', 'singleLineText'),
    ('Score', 'number', {'precision': 0}),
    ('Title', 'singleLineText'),
    ('Price (PLN)', 'currency', {'precision': 0, 'symbol': 'PLN'}),
    ('Price/m²', 'number', {'precision': 0}),
    ('Area (m²)', 'number', {'precision': 0}),
    ('Plot (m²)', 'number', {'precision': 0}),
    ('Location', 'singleLineText'),
    ('URL', 'url'),
    ('Workshop Suitability', 'multilineText'),
    ('Commute', 'multilineText'),
    ('Reasoning', 'multilineText'),
    ('Pros', 'multilineText'),
    ('Cons', 'multilineText'),
    ('Property Type', 'singleLineText'),
    ('Building Type', 'singleLineText'),
    ('Market', 'singleLineText'),
    ('Build Year', 'number', {'precision': 0}),
    ('Rooms', 'number', {'precision': 0}),
    ('Additional Info', 'multilineText'),
    ('Description', 'multilineText'),
    ('Scraped At', 'singleLineText'),
    ('Photos', 'multipleAttachments'),
]


def ensure_fields(pat, base_id, table_id):
    """Create any missing fields in the table via the metadata API."""
    # Get existing fields
    meta_url = f'https://api.airtable.com/v0/meta/bases/{base_id}/tables'
    tables = airtable_request('GET', meta_url, pat)
    existing_fields = set()
    for t in tables.get('tables', []):
        if t['id'] == table_id or t['name'] == table_id:
            for f in t.get('fields', []):
                existing_fields.add(f['name'])
            table_id = t['id']
            break

    created = 0
    for entry in FIELD_SCHEMA:
        name = entry[0]
        ftype = entry[1]
        options = entry[2] if len(entry) > 2 else None
        if name in existing_fields:
            continue
        field_def = {'name': name, 'type': ftype}
        if options:
            field_def['options'] = options
        url = f'https://api.airtable.com/v0/meta/bases/{base_id}/tables/{table_id}/fields'
        try:
            airtable_request('POST', url, pat, field_def)
            print(f'  Created field: {name} ({ftype})')
            created += 1
        except Exception as e:
            print(f'  Warning: could not create field "{name}": {e}')
    if created:
        print(f'Created {created} new fields')
    else:
        print('All fields already exist')
    return table_id


def get_table_id(pat, base_id, table_name):
    """Resolve table name to table ID."""
    meta_url = f'https://api.airtable.com/v0/meta/bases/{base_id}/tables'
    tables = airtable_request('GET', meta_url, pat)
    for t in tables.get('tables', []):
        if t['name'] == table_name:
            return t['id']
    return None


def get_existing_ids(pat, base_id, table_name):
    """Fetch all existing Offer IDs from Airtable to avoid duplicates."""
    existing = {}
    offset = None
    while True:
        url = f'{AIRTABLE_API}/{base_id}/{urllib.parse.quote(table_name)}'
        params = 'fields%5B%5D=Offer+ID'
        if offset:
            params += f'&offset={offset}'
        url += f'?{params}'
        resp = airtable_request('GET', url, pat)
        for rec in resp.get('records', []):
            oid = rec.get('fields', {}).get('Offer ID', '')
            if oid:
                existing[oid] = rec['id']
        offset = resp.get('offset')
        if not offset:
            break
    return existing


def upload_batch(records, pat, base_id, table_name):
    url = f'{AIRTABLE_API}/{base_id}/{urllib.parse.quote(table_name)}'
    payload = {'records': records, 'typecast': True}
    return airtable_request('POST', url, pat, payload)


def update_batch(records, pat, base_id, table_name):
    url = f'{AIRTABLE_API}/{base_id}/{urllib.parse.quote(table_name)}'
    payload = {'records': records, 'typecast': True}
    return airtable_request('PATCH', url, pat, payload)


def main():
    import urllib.parse

    load_env()

    # Parse args
    limit = None
    dry_run = False
    for arg in sys.argv[1:]:
        if arg == '--dry-run':
            dry_run = True
        elif arg.isdigit():
            limit = int(arg)

    pat = os.environ.get('AIRTABLE_PAT', '')
    base_id = os.environ.get('AIRTABLE_BASE_ID', '')
    table_name = os.environ.get('AIRTABLE_TABLE_NAME', 'Offers')

    if not dry_run and (not pat or not base_id):
        print('Error: Set AIRTABLE_PAT and AIRTABLE_BASE_ID in .env', file=sys.stderr)
        sys.exit(1)

    offers = load_offers(limit)
    print(f'Loaded {len(offers)} offers from results/')

    records = [offer_to_record(o) for o in offers]

    if dry_run:
        print(f'\n--- DRY RUN: {len(records)} records would be sent ---')
        print(f'Fields: {", ".join(records[0]["fields"].keys())}')
        for r in records[:3]:
            f = r['fields']
            photos = len(f.get('Photos', []))
            print(f'  [{f.get("Score")}/10] {f.get("Price (PLN)", "n/a"):>10} | {f.get("Title", "")[:50]} | {photos} photos')
        if len(records) > 3:
            print(f'  ... and {len(records) - 3} more')
        return

    # Ensure table fields exist
    print(f'Ensuring fields exist in "{table_name}"...')
    table_id = get_table_id(pat, base_id, table_name)
    if table_id:
        ensure_fields(pat, base_id, table_id)
    else:
        print(f'Warning: table "{table_name}" not found, will try to create records anyway')

    # Check for existing records to avoid duplicates
    print(f'Checking for existing records in "{table_name}"...')
    try:
        existing = get_existing_ids(pat, base_id, table_name)
        print(f'Found {len(existing)} existing records')
    except Exception:
        print('Table may not exist yet, will create on first insert')
        existing = {}

    # Split into new vs update
    to_create = []
    to_update = []
    for rec in records:
        oid = rec['fields'].get('Offer ID', '')
        if oid in existing:
            to_update.append({'id': existing[oid], 'fields': rec['fields']})
        else:
            to_create.append(rec)

    print(f'New: {len(to_create)}, Update: {len(to_update)}')

    # Create new records in batches
    created = 0
    for i in range(0, len(to_create), BATCH_SIZE):
        batch = to_create[i:i + BATCH_SIZE]
        print(f'Creating batch {i // BATCH_SIZE + 1} ({len(batch)} records)...')
        upload_batch(batch, pat, base_id, table_name)
        created += len(batch)
        if i + BATCH_SIZE < len(to_create):
            time.sleep(0.25)  # Airtable rate limit: 5 req/s

    # Update existing records in batches
    updated = 0
    for i in range(0, len(to_update), BATCH_SIZE):
        batch = to_update[i:i + BATCH_SIZE]
        print(f'Updating batch {i // BATCH_SIZE + 1} ({len(batch)} records)...')
        update_batch(batch, pat, base_id, table_name)
        updated += len(batch)
        if i + BATCH_SIZE < len(to_update):
            time.sleep(0.25)

    print(f'\nDone! Created: {created}, Updated: {updated}')
    print(f'View at: https://airtable.com/{base_id}')


if __name__ == '__main__':
    main()
