"""Flat HOME/AWAY uniform preview from a team kit:  uniform_sheet.py KIT.json OUT.png [--number 38] [--pkgdir KITFOLDER]
Each part's colour texture is a region mask (black = base, R, G, B); selector bytes 1..4 pick the palette colour for
base/R/G/B.  Textures come from the stock game, or from a mod kit's packages when --pkgdir has a plan that replaces them."""
import sys, os, json, argparse, glob
import numpy as np
from PIL import Image, ImageDraw
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _paths, tex_dump as TD
CACHE = str(_paths.CACHE)
GAIN = 255 / 192          # palette colour 0 (#C0C0C0) is the game's "white": colours are shown brightened by 4/3

def tex(pkg, name, plan):
    tag = ('mod_' + os.path.basename(plan[pkg][0]).replace('.pkg', '')) if pkg in plan else 'stock'; p = f'{CACHE}/{tag}/{pkg[:-4]}__{name}.png'
    if not os.path.exists(p):
        TD.dump(pkg, f'{CACHE}/{tag}', pkg=plan.get(pkg))
    return np.asarray(Image.open(p).convert('RGB')).astype(float) / 255 if os.path.exists(p) else None

def colour(pal, i): return np.clip(np.array([int(pal[i][3:5], 16), int(pal[i][5:7], 16), int(pal[i][7:9], 16)]) * GAIN, 0, 255)

def paint(mask, rec, pal):
    b = bytes.fromhex(rec); m = mask.copy(); s = m.sum(-1, keepdims=True); m = np.where(s > 1, m / s, m)
    base = 1 - m.sum(-1, keepdims=True)
    out = base * colour(pal, b[1]) + sum(m[..., k:k + 1] * colour(pal, b[2 + k]) for k in range(3))
    return out.astype(np.uint8)

def part(kind, file, extra, rec, pal, plan):
    m = tex(f'uniform_{kind}_{file:02d}.iff', f'{kind}_color', plan)
    return None if m is None else paint(m, rec, pal)

def number(numfile, rec, pal, plan, digits, h=256):
    ims = []
    for d in digits:
        m = tex(f'uniform_number_{numfile:02d}.iff', f'number_{d}_color', plan)
        if m is None: continue
        b = bytes.fromhex(rec); a = (m.sum(-1) > 0.05)[..., None]
        img = paint(m, rec, pal); ims.append((img, a))
    if not ims: return None
    W = sum(i.shape[1] for i, _ in ims); H = ims[0][0].shape[0]; out = np.zeros((H, W, 4), np.uint8); x = 0
    for i, a in ims: out[:, x:x + i.shape[1], :3] = i; out[:, x:x + i.shape[1], 3] = a[..., 0] * 255; x += i.shape[1]
    return out

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('kit'); ap.add_argument('out'); ap.add_argument('--number', default='38')
    ap.add_argument('--pkgdir'); a = ap.parse_args()
    kit = json.load(open(a.kit)); plan = {}
    if a.pkgdir:
        pj = glob.glob(os.path.join(a.pkgdir, '*_plan.json'))[0]
        plan = {x['package']: (os.path.join(a.pkgdir, x['package_file']), x['name_id']) for x in json.load(open(pj))['packages']}
    T = 300; rows = []
    for bank in ('home', 'away'):
        S = kit[bank]['selectors']; pal = kit[bank]['palette']['colors']; tiles = []
        jer = part('jersey', S['jersey']['file'], 0, S['jersey']['record'], pal, plan)
        sh = tex(f'uniform_shoulder_{S["shoulder"]["file"]:02d}.iff', 'shoulder_color', plan)
        if jer is not None and sh is not None:
            shp = paint(sh, S['shoulder']['record'], pal); msk = sh.sum(-1, keepdims=True) > 0.05
            jer = np.where(msk, shp, jer)
        for lab, img in (('jersey + sleeves', jer), ('pants', part('pants', S['pants']['file'], 0, S['pants']['record'], pal, plan)),
                         ('socks', part('sock', S['sock']['file'], 0, S['sock']['record'], pal, plan)),
                         ('helmet', part('helmet', S['helmet']['file'], 0, S['helmet']['record'], pal, plan))):
            if img is None: continue
            im = Image.fromarray(img); im.thumbnail((T, T)); tiles.append((lab, im))
        jb = bytes.fromhex(S['jersey']['record']); bg = tuple(int(x) for x in colour(pal, jb[1]))
        n = number(S['number']['file'], S['number']['record'], pal, plan, a.number)
        if n is not None:
            im = Image.new('RGB', (T, T), bg); ni = Image.fromarray(n, 'RGBA'); ni.thumbnail((T - 20, T - 20)); im.paste(ni, ((T - ni.width) // 2, (T - ni.height) // 2), ni)
            tiles.append((f'number {a.number} on jersey', im))
        sw = Image.new('RGB', (T, T), (30, 30, 30)); d = ImageDraw.Draw(sw)
        for i, c in enumerate(pal):
            y = 8 + i * 28; d.rectangle([10, y, 60, y + 22], fill=tuple(int(v) for v in colour(pal, i))); d.text((70, y + 5), f'{i}: {c[3:]}', fill=(230, 230, 230))
        tiles.append(('palette', sw)); rows.append((bank, tiles))
    W = 90 + max(len(t) for _, t in rows) * (T + 10); out = Image.new('RGB', (W, len(rows) * (T + 30) + 30), (24, 24, 24)); d = ImageDraw.Draw(out)
    d.text((10, 8), f'{kit["team"]} - uniform preview (approximate: flat colours, no lighting)', fill=(255, 255, 255))
    for r, (bank, tiles) in enumerate(rows):
        y = 30 + r * (T + 30); d.text((10, y + T // 2), bank.upper(), fill=(255, 255, 0))
        for c, (lab, im) in enumerate(tiles):
            x = 90 + c * (T + 10); out.paste(im, (x, y + 14)); d.text((x, y), lab, fill=(200, 200, 200))
    out.save(a.out); print('ok', a.out)

if __name__ == '__main__': main()
