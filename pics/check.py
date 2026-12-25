"""Every product photo, one by one: download it, measure it, cut the product out of its background, save it small on white.
Nothing here decides alone what the app shows: rules.json (limits set after looking at the sheets) -> index.json = the photos good enough.
  python pics/check.py run <shard> <shards> <outdir>     python pics/check.py join <dir with the shards>"""
import sys, os, json, time, io, urllib.request, collections
import numpy as np, cv2
from PIL import Image, ImageOps, ImageDraw
AT = {'b': 'openbeautyfacts', 'p': 'openproductsfacts', 't': 'openpetfoodfacts'}
def url(v):
    at = AT.get(v[0]); c, k = (v[1:] if at else v).split('|')
    d = f'{c[:3]}/{c[3:6]}/{c[6:9]}/{c[9:]}' if len(c) > 8 else c
    return f"https://images.{at or 'openfoodfacts'}.org/images/products/{d}/{k[1:] if k[0] == '!' else 'front_' + k}.400.jpg"
def get(u):
    for t in range(3):
        try:
            return urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'SalKal photo check (github.com/devshadowai-ui/salkal-data)'}), timeout=25).read()
        except urllib.error.HTTPError as e:
            if e.code in (403, 404): return None
        except Exception: pass
        time.sleep(3 * (t + 1))
    return None
def work(raw, sess):
    from rembg import remove
    im = ImageOps.exif_transpose(Image.open(io.BytesIO(raw))).convert('RGB'); a = np.asarray(im); h, w = a.shape[:2]
    m = np.asarray(remove(im, session=sess, only_mask=True)); b = (m > 128).astype(np.uint8)
    n, lab, st, _ = cv2.connectedComponentsWithStats(b)
    cov = float(b.mean()); r = dict(w=w, h=h, cov=round(cov, 3))
    # the photo is already cropped to the pack, or nothing stands out: keep it as it is
    ring = np.concatenate([a[:4].reshape(-1, 3), a[-4:].reshape(-1, 3), a[:, :4].reshape(-1, 3), a[:, -4:].reshape(-1, 3)])
    r['white'] = round(float((ring.min(1) > 232).mean()), 2)
    cut = n > 1 and .08 < cov < .93 and r['white'] < .85   # already on white: only trimmed, not cut
    if n < 2 or cov <= .08: r['none'] = 1
    if cut:
        k = 1 + int(st[1:, 4].argmax()); x, y, bw, bh, ar = st[k]; r['one'] = round(float(ar / b.sum()), 2)
        r['solid'] = round(float(ar / (bw * bh)), 2); r['side'] = int(x <= 1) + int(y <= 1) + int(x + bw >= w - 1) + int(y + bh >= h - 1)
        ct = max(cv2.findContours((lab == k).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)[0], key=cv2.contourArea)
        r['hull'] = round(float(cv2.contourArea(ct) / max(1, cv2.contourArea(cv2.convexHull(ct)))), 3)   # a whole pack is a full shape; a hand or a bitten cut isn't
        r['hole'] = round(float(1 - ar / max(1, cv2.contourArea(ct))), 3)
        keep = cv2.dilate((lab == k).astype(np.uint8), np.ones((5, 5), np.uint8)); al = (m * keep).astype(np.float32)[..., None] / 255
        out = (a * al + 255 * (1 - al)).astype(np.uint8)[y:y + bh, x:x + bw]; core = a[y:y + bh, x:x + bw]
    else:
        x, y, bw, bh = cv2.boundingRect((a.min(2) < 236).astype(np.uint8)) if r['white'] >= .85 else (0, 0, w, h)
        if bw < 20 or bh < 20: x, y, bw, bh = 0, 0, w, h
        out = core = a[y:y + bh, x:x + bw]
    r['cut'] = int(cut); r['pw'], r['ph'] = int(bw), int(bh)
    g = cv2.cvtColor(core, cv2.COLOR_RGB2GRAY); s = 300 / max(g.shape); g = cv2.resize(g, None, fx=s, fy=s, interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_CUBIC)
    r['sharp'] = round(float(cv2.Laplacian(g, cv2.CV_64F).var())); r['light'] = round(float(g.mean())); r['contrast'] = round(float(g.std())); r['glare'] = round(float((g > 250).mean()), 3)
    y_, cr, cb = cv2.split(cv2.cvtColor(core, cv2.COLOR_RGB2YCrCb)); r['skin'] = round(float(((cr > 138) & (cr < 170) & (cb > 85) & (cb < 125) & (y_ > 70)).mean()), 3)
    o = Image.fromarray(out); o.thumbnail((330, 250), Image.LANCZOS); c = Image.new('RGB', (360, 270), 'white'); c.paste(o, ((360 - o.width) // 2, (270 - o.height) // 2))
    return r, c
def run(i, n, outd):
    from rembg import new_session
    want = json.load(open('pics/want.json')); todo = [k for j, k in enumerate(want) if j % n == i]; sess = new_session('isnet-general-use'); met = {}
    for k in todo:
        t = time.time(); raw = get(url(want[k]))
        if raw is None: met[k] = {'miss': 1}; continue
        try: r, im = work(raw, sess)
        except Exception as e: met[k] = {'err': str(e)[:80]}; continue
        d = f'{outd}/i/{int(k) % 100}'; os.makedirs(d, exist_ok=True); im.save(f'{d}/{k}.webp', quality=76, method=5); met[k] = r
        time.sleep(max(0, 1 - (time.time() - t)))   # gentle on their server
    os.makedirs(outd + '/m', exist_ok=True); json.dump(met, open(f'{outd}/m/{i}.json', 'w'))
def good(r, R):
    if 'cov' not in r: return 'missing'
    if max(r['pw'], r['ph']) < R['min_px']: return 'small'
    if r['sharp'] < R['sharp']: return 'blurred'
    if not R['light'][0] <= r['light'] <= R['light'][1]: return 'too dark / bright'
    if r['contrast'] < R['contrast']: return 'pale'
    if max(r['pw'], r['ph']) / max(1, min(r['pw'], r['ph'])) > R['ratio']: return 'odd shape'
    if r['skin'] > R['skin']: return 'hand?'
    if r.get('none') and r['white'] < .6: return 'no product found'
    if r['cut'] and (r['hull'] < R['hull'] or r['hole'] > .05): return 'hand or bad cut'
    if r['cut'] and r['one'] < R['one']: return 'several things'
    if r['cut'] and r['solid'] < R['solid']: return 'bad cut'
    if r['cut'] and r['side'] >= 3 and r['cov'] < .6: return 'pack is cut off'
    return ''
def join(d):
    R = json.load(open('pics/rules.json')); met = {}
    for f in os.listdir(d + '/m'): met.update(json.load(open(f'{d}/m/{f}')))
    why = {k: good(r, R) for k, r in met.items()}; json.dump(met, open(d + '/metrics.json', 'w'), separators=(',', ':'))
    json.dump(sorted((int(k) for k, w in why.items() if not w)), open(d + '/index.json', 'w'), separators=(',', ':'))
    os.makedirs(d + '/sheets', exist_ok=True); rk = json.load(open('pics/rank.json'))   # the most sold first
    by = collections.defaultdict(list)
    for k in sorted(why, key=lambda k: -rk.get(k, 0)):
        if why[k] != 'missing': by[why[k] or 'ok'].append(k)
    for w, l in by.items():
        for p in range(min(12 if w == 'ok' else 2, -(-len(l) // 120))):
            S = Image.new('RGB', (12 * 150, 10 * 128), 'white'); D = ImageDraw.Draw(S)
            for q, k in enumerate(l[p * 120:p * 120 + 120]):
                x, y = q % 12 * 150, q // 12 * 128; S.paste(Image.open(f'{d}/i/{int(k) % 100}/{k}.webp').resize((150, 112)), (x, y)); D.text((x + 2, y + 114), k, fill='black')
            S.save(f"{d}/sheets/{w.replace(' ', '_').replace('/', '').replace('?', '')}-{p}.jpg", quality=80)
    t = collections.Counter(w or 'ok' for w in why.values()); open(d + '/report.txt', 'w').write('\n'.join(f'{k}: {v}' for k, v in t.most_common()) + '\n'); print(t)
if __name__ == '__main__':
    if sys.argv[1] == 'run': run(int(sys.argv[2]), int(sys.argv[3]), sys.argv[4])
    else: join(sys.argv[2])
