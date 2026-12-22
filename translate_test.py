# Translation test (Argos Translate, open source, free): Hebrew -> English on real names.
# Picks 150 simple price names and 150 promo deal names, writes translate-test.csv. Touches no app data.
import csv, glob, json, random, time
import argostranslate.package as pkg, argostranslate.translate as tr

random.seed(7)
keys = set()
for c in json.load(open('prices/index.json', encoding='utf-8'))['chains'].values():
    keys |= set(c.get('g', {}).keys())
keys = sorted(k for k in keys if not k.startswith('~'))
deals = set()
for f in glob.glob('promos/p/*.json'):
    for v in json.load(open(f, encoding='utf-8')).get('p', {}).values():
        if isinstance(v, list) and v and isinstance(v[0], str): deals.add(v[0])
sample = [('שם פשוט', k) for k in random.sample(keys, min(150, len(keys)))] + \
         [('מבצע', d) for d in random.sample(sorted(deals), min(150, len(deals)))]

pkg.update_package_index()
p = next(x for x in pkg.get_available_packages() if x.from_code == 'he' and x.to_code == 'en')
pkg.install_from_path(p.download())

t0 = time.time()
rows = [(kind, he, tr.translate(he, 'he', 'en')) for kind, he in sample]
secs = time.time() - t0
with open('translate-test.csv', 'w', newline='', encoding='utf-8-sig') as f:
    w = csv.writer(f); w.writerow(['סוג', 'עברית', 'אנגלית (Argos)']); w.writerows(rows)
print(f'translated {len(rows)} names in {secs:.1f}s ({secs / len(rows):.2f}s each)')
for r in rows[:20] + rows[150:170]: print(' | '.join(r))
