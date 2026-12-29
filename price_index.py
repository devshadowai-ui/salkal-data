"""How cheap or dear every branch and chain is: a fixed basket of 100 everyday products (names2/basket.json, the same
barcodes everywhere), at tonight's shelf prices. Reads prices2/ (b/, s.json), writes prices2/idx.json. The basket itself is never shown in the app.

level = what the basket costs there against the average of the chains, in % (-6 = 6% cheaper). Only products a branch really has a price for
are counted, and against the average price of those very products, so a product that is missing neither helps nor hurts it.
idx.json: {v date, m: {chain: {branch id: level}}}; a branch with too few products is not there. Nothing disappears (Tal, 29 Dec): a branch without enough
prices tonight keeps its last level, and o = {"chain|branch": the day it is from}. It leaves only after 90 days in which it isn't in the branch
list at all (closed). Fewer than 85 of the 100 products, or half of the branches = tonight's data is broken: the whole last file stays."""
import json, statistics as S, collections, datetime, os, sys

MIN_BRANCH = 50          # products out of the 100 that a branch needs
FAR = 2.5                # a price this many times away from the usual one = another product under the barcode


def read(d, basket):
    try:                                                          # the names of loose produce change: tonight's names of the same product
        O = {}; [O.update(json.load(open(f'{d}/o/{f}', encoding='utf-8'))['p']) for f in os.listdir(f'{d}/o')]
        for p in basket: p['b'] = sorted(set(p['b']) | {str(b) for z in O.get(p['id'], []) if z[1] for b in z[2]}) if any(b.startswith('n:') for b in p['b']) else p['b']
    except Exception as e: print('sizes not read:', e)
    want = {b for p in basket for b in p['b']}; got = {}
    for f in {fnv32(b) % 512 for b in want}:
        for v, (nm, enc) in json.load(open(f'{d}/b/{f}.json', encoding='utf-8'))['p'].items():
            if v not in want: continue
            o = got[v] = {}
            for g in enc:
                i = 0
                for k, x in enumerate(g[1:]): i = i + x if k else x; o[i] = g[0] / 100
    return got


def fnv32(s):            # the same as in app.js
    h = 0x811c9dc5
    for b in s.encode('utf-8'): h = ((h ^ b) * 0x01000193) & 0xffffffff
    return h


def work(basket, got, st):
    n = len(st); P = []
    for p in basket:
        o = {}
        for b in p['b']:
            for i, x in got.get(b, {}).items():
                if i < n and (i not in o or x < o[i]): o[i] = x
        if len(o) < 20: P.append(None); continue
        mid = S.median(o.values()); o = {i: x for i, x in o.items() if mid / FAR < x < mid * FAR}
        by = collections.defaultdict(list)
        for i, x in o.items(): by[st[i]['chain']].append(x)
        P.append((o, S.mean(S.median(v) for v in by.values()), p['q']))
    lev = [None] * n; cnt = [0] * n
    for i in range(n):
        a = b = 0
        for t in P:
            if t and i in t[0]: a += t[0][i] * t[2]; b += t[1] * t[2]; cnt[i] += 1
        if cnt[i] >= MIN_BRANCH: lev[i] = a / b
    ch = collections.defaultdict(list)
    for i, s in enumerate(st):
        if lev[i] is not None: ch[s['chain']].append(lev[i])
    base = S.mean(S.median(v) for v in ch.values())                 # 0 = the average of the chains
    return [None if x is None else round((x / base - 1) * 100, 1) for x in lev], sum(t is not None for t in P)


if __name__ == '__main__':
    d = sys.argv[1] if len(sys.argv) > 1 else 'prices2'; bf = sys.argv[2] if len(sys.argv) > 2 else 'names2/basket.json'
    basket = json.load(open(bf, encoding='utf-8')); s = json.load(open(f'{d}/s.json', encoding='utf-8')); st = s['s']; out = f'{d}/idx.json'
    lev, n = work(basket, read(d, basket), st); m = {}
    for x, l in zip(st, lev):
        if l is not None: m.setdefault(x['chain'], {})[str(x['id'])] = l
    try: last = json.load(open(out, encoding='utf-8'))
    except Exception: last = {'v': '', 'm': {}}
    now = sum(map(len, m.values())); old = sum(map(len, last['m'].values()))
    print(f'index: {n} of {len(basket)} products, {now} of {len(st)} branches')
    if n < 85 or now < old * .5: print('::warning::price index: the whole file kept from last time'); sys.exit(0)
    listed = {(x['chain'], str(x['id'])) for x in st}; today = s['v'][:10]; day = datetime.date.fromisoformat; o = {}
    for c, bs in last['m'].items():
        for i, l in bs.items():
            if i in m.get(c, {}): continue
            since = last.get('o', {}).get(f'{c}|{i}') or last['v'][:10] or today
            if (c, i) not in listed and (day(today) - day(since)).days > 90: continue
            m.setdefault(c, {})[i] = l; o[f'{c}|{i}'] = since
    if o: print(f'{len(o)} branches keep their last level')
    json.dump({'v': s['v'], 'm': m, **({'o': o} if o else {})}, open(out, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
