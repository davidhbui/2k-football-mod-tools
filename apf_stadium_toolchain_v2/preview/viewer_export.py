"""3D player preview page:  viewer_export.py --kit KIT.json --pkgdir MODKIT --out viewer.html
Player body mesh (global.iff 'player', the mod kit's version when it replaces global.iff), uniform textures recoloured
from the kit (home/away), equipment toggles, elbow-bend slider (linear-blend skinning with the mesh's own weights)."""
import sys, os, json, argparse, base64, io, glob
import numpy as np
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import _paths
import pkg_read as PR, shoulder_reshape as SR, sleeves_sl1 as SL, tape_t2 as T2, apf_pkg_build as B
from apf_scne_mesh_writer import expand_strip
import uniform_sheet as US
from pathlib import Path
IDX = _paths.IDX

# hi-model draw roles (stock topology, 60 draws; the Gillette kits keep it)
GROUPS = {
    'jersey': [0], 'collar / neck': [1, 2, 3], 'pants': [4], 'shoulder pads': [5, 14, 23, 32], 'arms (skin)': [6, 24],
    'hands (skin)': [13, 31], 'short sleeve (sleeve 1-3)': [12, 30], 'turf tape (wrist 8-10)': [15, 16, 33, 34],
    'elbow gear (elbow 1-11)': [9, 10, 27, 28], 'elbow tape patch (elbow 12)': [11, 29], 'wrist gear': [7, 8, 17, 21, 22, 25, 26, 35, 39, 40],
    'gloves': [18, 19, 20, 36, 37, 38], 'socks': [41, 47], 'shoes / spats': [42, 43, 44, 45, 46, 48, 49, 50, 51, 52], 'other': list(range(53, 60)),
}
DEFAULT_ON = ['jersey', 'collar / neck', 'pants', 'shoulder pads', 'arms (skin)', 'hands (skin)', 'socks', 'shoes / spats',
              'short sleeve (sleeve 1-3)', 'turf tape (wrist 8-10)', 'elbow tape patch (elbow 12)']
TEXTURED = {0: 'jersey', 4: 'pants', 41: 'sock', 47: 'sock'}
FLAT = {'arms (skin)': '#8d5a3b', 'hands (skin)': '#8d5a3b', 'turf tape (wrist 8-10)': '#f2f2f2', 'elbow tape patch (elbow 12)': '#f2f2f2',
        'short sleeve (sleeve 1-3)': '#f4f4f4', 'shoes / spats': '#202020', 'gloves': '#e8e8e8', 'collar / neck': '#3a3a3a',
        'shoulder pads': '#555555', 'elbow gear (elbow 1-11)': '#e8e8e8', 'wrist gear': '#f2f2f2', 'other': '#888888'}


def png_b64(arr, size=512):
    im = Image.fromarray(arr); im = im.resize((size, size), Image.LANCZOS); b = io.BytesIO(); im.save(b, 'PNG')
    return base64.b64encode(b.getvalue()).decode()


def make_tex(kit, plan):
    tex = {}
    for bank in ('home', 'away'):
        Sx = kit[bank]['selectors']; pal = kit[bank]['palette']['colors']
        jer = US.part('jersey', Sx['jersey']['file'], 0, Sx['jersey']['record'], pal, plan)
        sh = US.tex(f'uniform_shoulder_{Sx["shoulder"]["file"]:02d}.iff', 'shoulder_color', plan)
        if sh is not None: jer = np.where(sh.sum(-1, keepdims=True) > 0.05, US.paint(sh, Sx['shoulder']['record'], pal), jer)
        tex[bank] = {'jersey': png_b64(jer), 'pants': png_b64(US.part('pants', Sx['pants']['file'], 0, Sx['pants']['record'], pal, plan)),
                     'sock': png_b64(US.part('sock', Sx['sock']['file'], 0, Sx['sock']['record'], pal, plan), 256)}
        hr = Sx['helmet']['record']
        hm = US.tex(f'uniform_helmet_{Sx["helmet"]["file"]:02d}.iff', 'helmet_color', plan)
        if hm is not None:
            hm = hm.copy(); hm[..., 2] = 0
            tex[bank]['helmet'] = png_b64(US.paint(hm, hr, pal), 512)
        tex[bank]['facemask'] = '#%02x%02x%02x' % tuple(int(x) for x in US.colour(pal, bytes.fromhex(hr)[6]))
    return tex


def load_plan(pkgdir):
    if not pkgdir: return {}
    pj = json.load(open(glob.glob(os.path.join(pkgdir, '*_plan.json'))[0]))
    return {x['package']: (os.path.join(pkgdir, x['package_file']), x['name_id']) for x in pj['packages']}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--kit', required=True); ap.add_argument('--pkgdir'); ap.add_argument('--out', required=True)
    ap.add_argument('--compare-kit'); ap.add_argument('--compare-pkgdir'); ap.add_argument('--labels', default='Old,New')
    a = ap.parse_args(); kit = json.load(open(a.kit)); plan = {}
    stock_e, rec, raw, blocks = B.read_source(IDX, 'global.iff')
    g = lambda bl, f, k: bytes(bl[f.parts[k].block_index][f.parts[k].offset:f.parts[k].offset + f.parts[k].length])
    d0 = g(blocks, [f for f in rec.files if f.name == 'player' and f.type_name == 'SCNE'][0], 0); d = d0; src = 'stock'
    if a.pkgdir:
        pj = json.load(open(glob.glob(os.path.join(a.pkgdir, '*_plan.json'))[0]))
        plan = {x['package']: (os.path.join(a.pkgdir, x['package_file']), x['name_id']) for x in pj['packages']}
        if 'global.iff' in plan:
            r, b = PR.read_pkg(Path(plan['global.iff'][0]).read_bytes(), int(plan['global.iff'][1], 16)); d = PR.part(r, b, 'player', 'SCNE', 0)
            src = os.path.basename(plan['global.iff'][0])
    n, m, s0, C, S, P, dr, idx = SR._mesh(d); V = m['vertex_count']; s1 = m['streams'][1]
    st = np.frombuffer(d, np.uint8, V * 24, s1['start']).reshape(V, 24)
    N = np.frombuffer(st[:, 0:6].tobytes(), '>i2').reshape(V, 3).astype(float) / 32767
    N /= np.linalg.norm(N, axis=1, keepdims=True) + 1e-9
    U = np.frombuffer(st[:, 6:8].tobytes(), '>i2') / 16384.; Vv = np.frombuffer(st[:, 14:16].tobytes(), '>i2') / 16384.
    BI = st[:, 16:20].astype(int); BW = st[:, 20:24].astype(float); BW /= BW.sum(1, keepdims=True) + 1e-9
    # elbow hinges + forearm weights, from the stock arm (same as the bend test)
    P0 = SR._mesh(d0)[5]; dr0 = SR._mesh(d0)[6]; arms = SL.arms_from_hi(d0); ro = SL.roles(P0, dr0); cen = T2._centres(d0, arms)
    hinge = {}; fw = {}
    for sg in (1, -1):
        A = arms[sg]; te = A.t_elbow; k = ro[sg]['skin'][0]; sk = np.arange(dr0[k][5], dr0[k][5] + dr0[k][6])
        t_sk, _, _ = A.coords(P0[sk]); dom = BI[sk, np.argmax(BW[sk], 1)]
        fore = {bb for bb in set(dom.tolist()) if np.median(t_sk[dom == bb]) > te + 1.0}
        pe, ce = A.point(te, cen[sg], 1.0); axis = np.cross(A.axis_at(te), pe - ce); axis /= np.linalg.norm(axis)
        # fold the forearm toward the front (+z) of the player
        w = A.point(A.t_wrist, cen[sg], 1.0)[1] - ce
        def rz(ax):
            K_ = np.array([[0, -ax[2], ax[1]], [ax[2], 0, -ax[0]], [-ax[1], ax[0], 0]]); return ((np.eye(3) + K_) @ w)[2]
        if rz(axis) < rz(-axis): axis = -axis
        hinge['R' if sg == 1 else 'L'] = {'c': ce.tolist(), 'axis': axis.tolist()}
        armv = np.zeros(V, bool)
        for gname in ('arms (skin)', 'hands (skin)', 'short sleeve (sleeve 1-3)', 'turf tape (wrist 8-10)', 'elbow gear (elbow 1-11)',
                      'elbow tape patch (elbow 12)', 'wrist gear', 'gloves'):
            for k_ in GROUPS[gname]:
                if k_ < len(dr): armv[dr[k_][5]:dr[k_][5] + dr[k_][6]] = True
        side = armv & ((P[:, 0] > 5) if sg == 1 else (P[:, 0] < -5))
        fw['R' if sg == 1 else 'L'] = np.where(side, sum(BW[:, j] * np.isin(BI[:, j], list(fore)) for j in range(4)), 0)
    draws = []
    for k, r in enumerate(dr):
        if r[6] == 0: continue
        tris = [t for t in expand_strip(list(idx[r[1]:r[1] + r[2]])) if len(set(t)) == 3]
        grp = next((gname for gname, ids in GROUPS.items() if k in ids), 'other')
        draws.append({'k': k, 'group': grp, 'tri': np.array(tris, np.uint32).ravel().tolist(), 'tex': TEXTURED.get(k)})
    tex = make_tex(kit, plan)
    if a.compare_kit:
        old = make_tex(json.load(open(a.compare_kit)), load_plan(a.compare_pkgdir))
        for bank in ('home', 'away'): tex[bank + '_old'] = old[bank]
    # helmet (kit's global.iff helmet_00 when it has one), parked on the neck; shell = draw 1 (helmet_color)
    import helmet_mesh as HM
    HP, HN, hdr, hidx, HU, HW = HM.helmet(a.pkgdir if a.pkgdir and 'global.iff' in plan else None)
    HP = HP + np.array([0.0, 67.5, -2.0]); hdraws = []
    for k, r in enumerate(hdr):
        if r[6] == 0: continue
        tris = [t for t in expand_strip(list(hidx[r[1]:r[1] + r[2]])) if len(set(t)) == 3]
        hdraws.append({'k': k, 'kind': 'shell' if k == 1 else 'decal' if k == 2 else 'mask' if k == 0 else 'inner', 'tri': np.array(tris, np.uint32).ravel().tolist()})
    helmet = {'pos': np.round(HP, 3).ravel().tolist(), 'nrm': np.round(HN, 3).ravel().tolist(), 'uv': np.round(np.stack([HU, HW], 1), 4).ravel().tolist(), 'draws': hdraws}
    # arms-down helper: smooth weight from the shoulder (|x| 14 -> 24 cm) out to the hand, rotation about the shoulder joint
    wx = np.clip((np.abs(P[:, 0]) - 14.0) / 10.0, 0, 1); wx = wx * wx * (3 - 2 * wx)
    wy = np.clip((P[:, 1] - 4.0) / 8.0, 0, 1); adw = np.round(np.sign(P[:, 0]) * wx * wy, 3)          # legs/hips stay put
    data = {'adw': adw.tolist(), 'pivot': [19.0, 50.0, 0.0], 'compare': a.labels.split(',') if a.compare_kit else None, 'team': kit['team'], 'helmet': helmet, 'mesh_source': src, 'pos': np.round(P, 3).ravel().tolist(), 'nrm': np.round(N, 3).ravel().tolist(),
            'uv': np.round(np.stack([U, Vv], 1), 4).ravel().tolist(), 'fwR': np.round(fw['R'], 3).tolist(), 'fwL': np.round(fw['L'], 3).tolist(),
            'hinge': hinge, 'draws': draws, 'groups': list(GROUPS), 'on': DEFAULT_ON, 'flat': FLAT, 'tex': tex}
    html = open(os.path.join(HERE, 'viewer_template.html')).read().replace('__DATA__', json.dumps(data, separators=(',', ':')))
    html = html.replace('__TITLE__', f'{kit["team"]} 3D preview')
    open(a.out, 'w').write(html); print('ok', a.out, f'{len(html) / 1e6:.1f} MB', 'mesh:', src)


if __name__ == '__main__': main()
