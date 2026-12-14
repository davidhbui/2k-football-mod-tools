"""SF39 one-command build: python3 build_sf.py TAG 'description'
-> /mnt/user-data/outputs/sf/game/TAG/: 3 stadium SCNEs, 3 crowds, 3 stadium_aovis, 2 ground_aovis (+night),
   night radiance, 3 recipes, installer bat (resets the test build, reinstalls Cleveland WM88 in Landmark,
   then installs Soldier Field in Metro)."""
import os, sys, json, hashlib, shutil
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np
import soldier_inplace as SI       # chdir to the toolchain happens here
import soldier_shade as SS
import soldier_crowd as SC
import soldier_game as SG
import metro_donor as MD
import ground_aovis_make as gam
from aovis_decode import decode_dxn
from PIL import Image, ImageDraw, ImageFilter

SCAN = MD.SCAN
NAME_ID = {'day': '0x280dad4d', 'afternoon': '0xb2bc7a90', 'night': '0x57cc89d4'}
H = lambda b: hashlib.sha256(b).hexdigest()
# SF79 (user: field shadows look wrong): Metro's ground_aovis is NOT at Landmark's 19.35 cm per texel.  Fitted on
# Metro's own afternoon map against Metro's own stands projected along Metro's sun: 18.05 cm per texel (644 of
# ~290k floor texels disagree, all on blurred edges; 19.35 gives 3x as many and a visibly shifted shadow edge).  Metro's
# lit floor then ends exactly at its warning-track wall on both axes.  At 19.35 our map was 7 % too big in the game:
# black bands 2-4 m wide inside every wall (the floor edge drawn inside the wall), and the west wall's 3.7 m afternoon
# shadow showed 5.7 m wide.
GROUND_S = 18.05
# SF79: c1 for a stand shadow on the field.  The game draws c1 255 as black (shadow grass measured 2-4 / 255 against
# 88 in the sun); the game's own player shadows darken the grass to about 55-65 %.  135 gives about 47 % (shade), so
# the stand shadows read like real shade and like the players' shadows.  Outside the floor stays 255 (under the stands).
SHADOW_C1 = 135.0
# SF89: the Cleveland build the installer puts back in Landmark first (its recipes must be in the kit root)
CLEVELAND_TAG = 'wm89'


def floor_mask(parts, n=1024):
    """SF43: the floor is everything inside the stand-front wall (all of it game field now)."""
    import soldier_model as sm
    pts, _ = sm.full_loop(sm.P)
    loop = [(q[0][0] * 100 / GROUND_S + n / 2, q[0][1] * 100 / GROUND_S + n / 2) for q in pts]
    im = Image.new('L', (n, n), 0); dr = ImageDraw.Draw(im)
    dr.polygon(loop, fill=255)
    return np.asarray(im) > 128


def ground_c1(parts, tod, n=1024, blur=1.2):
    T = SS._occluders()
    L = np.array(SS.SUN[tod], float); L /= np.linalg.norm(L)
    T = T[(T[..., 1] > 30).any(1)]
    t = T[..., 1] / L[1]
    G = T - t[..., None] * L[None, None, :]
    im = Image.new('L', (n * 2, n * 2), 0); dr = ImageDraw.Draw(im)
    cx = (G[..., 0] / GROUND_S + n / 2) * 2; cz = (G[..., 2] / GROUND_S + n / 2) * 2
    for a, b in zip(cx, cz):
        dr.polygon(list(zip(a, b)), fill=255)
    im = im.filter(ImageFilter.GaussianBlur(blur * 2)).resize((n, n), Image.BOX)
    return np.asarray(im, float)


def main(tag, desc):
    out = f'/mnt/user-data/outputs/sf/game/{tag}'
    os.makedirs(out, exist_ok=True)
    files, parts, extra, summary, mats = SI.build_scenes(tag, out=out)
    from scipy.ndimage import distance_transform_edt
    inside = floor_mask(parts)
    c0g = np.clip(distance_transform_edt(~inside) * GROUND_S / gam.RAMP, 0, 1) * 255
    # SF46: our pad texture over Metro texture 4 (the stadium's texture block is the same file in all 3 scenes)
    sys.path.insert(0, '/home/claude/tc/apf_stadium_toolchain')
    import tex_patch, pad_texture
    blk_src = open(MD.BLOCK1, 'rb').read()
    blk_new, _ = tex_patch.write_texture(blk_src, MD.d0, MD.PAD_TEX, pad_texture.paint())
    # SF80: a perfectly flat normal map (DXN 128 / 128 in every block of base + mips) over tex 65, the slope's normal map
    import apf_inner
    meta_n, nb_at, nm_at = tex_patch.texture_slot(MD.d0, MD.FLAT_NORMAL_TEX)
    assert int(meta_n['format']) == 49
    flat = apf_inner._endian_swap(gam.bc4_block(np.full(16, 128.0)) * 2, int(meta_n['endianness']))
    blk_new = bytearray(blk_new)
    for at, n_ in ((nb_at, int(meta_n['vc_base_data_length'])), (nm_at, int(meta_n['vc_mip_data_length']))):
        blk_new[at:at + n_] = flat * (n_ // 16)
    blk_new = bytes(blk_new)
    import step_texture                                          # SF47: seating steps over tex 64
    blk_new, _ = tex_patch.write_texture(blk_new, MD.d0, MD.STEP_TEX, step_texture.paint())
    import tower_lamp_texture                                    # SF48: tower floodlights over tex 29 (not the Cleveland lamp_texture.py)
    blk_new, _ = tex_patch.write_texture(blk_new, MD.d0, MD.LAMP_TEX, tower_lamp_texture.paint())
    import limestone_texture as LT                               # SF63: colonnade limestone (ashlar, fluted shafts, frieze)
    import lux_texture                                           # SF65: skybox interiors
    for t_, f_ in ((MD.ASHLAR_TEX, LT.ashlar), (MD.FLUTE_TEX, LT.fluted), (MD.FRIEZE_TEX, LT.frieze), (MD.LUX_TEX, lux_texture.paint), (MD.ROOF_TEX, __import__('roof_texture').paint)):
        blk_new, _ = tex_patch.write_texture(blk_new, MD.d0, t_, f_())
    import scoreboard_texture                                    # SF67: 1990s board face (our painting) over tex 19 + 21
    for t_, im_ in scoreboard_texture.textures().items():
        blk_new, _ = tex_patch.write_texture(blk_new, MD.d0, t_, im_)
    import glass_texture                                         # SF73: darker smoked skybox glass over tex 46
    blk_new, _ = tex_patch.write_texture(blk_new, MD.d0, 46, glass_texture.paint())
    import ad_texture                                            # SF71: 1990s ad panels over Metro's ad atlas (tex 18)
    blk_new, _ = tex_patch.write_texture(blk_new, MD.d0, 18, ad_texture.paint())
    # SF70: Metro's own seat texture again (SF69's opaque patch, seat_texture.py, is no longer applied); the slope
    # and concrete are drawn before the seats instead.
    assert len(blk_new) == len(blk_src)
    bfn = f'{out}/soldier_tex_block1_{tag}.bin'
    open(bfn, 'wb').write(blk_new)
    recipes = {}
    for tod, scne in files.items():
        o = MD.OUTERS[tod]
        src = lambda name: open(f'{SCAN}/outer_{o}/{name}', 'rb').read()
        extras = []
        # crowd
        cfn = f'{out}/soldier_crowd_{tag}_{tod}.cdan.bin'
        n, s, _ = SC.build(extra['seat_spans'], tod, cfn, lm=SS.lm_uv)
        extras.append(('crowdanchor', 'CDAN', 0, src('crowdanchor.CDAN.part0.bin'), cfn))
        # stadium lightmap patch
        afn = f'{out}/soldier_aovis_{tag}_{tod}.bin'
        open(afn, 'wb').write(SS.write_aovis_patch(src('stadium_aovis.TXTR.part0.bin'), src('stadium_aovis.TXTR.part1.bin'), night=(tod == 'night')))
        extras.append(('stadium_aovis', 'TXTR', 1, src('stadium_aovis.TXTR.part1.bin'), afn))
        if tod in SS.SUN:                     # SF52: Chicago sun direction in dry.StdS (Metro's sun was in the north)
            sfn = f'{out}/soldier_{tag}_{tod}_dry.StdS.bin'
            open(sfn, 'wb').write(SS.write_stds(src('dry.StdS.part0.bin'), tod))
            extras.append(('dry', 'StdS', 0, src('dry.StdS.part0.bin'), sfn))
        assert H(src('stadium.SCNE.part1.bin')) == H(blk_src)
        extras.append(('stadium', 'SCNE', 1, blk_src, bfn))
        # ground lightmap: Soldier's floor + its own sun shadows
        meta = src('ground_aovis.TXTR.part0.bin')
        if tod == 'night':
            c1 = np.full_like(c0g, 5.0)
        else:
            c1 = np.maximum(ground_c1(parts, tod) * (SHADOW_C1 / 255.0), c0g)
        gfn = f'{out}/soldier_ground_aovis_{tag}_{tod}.bin'
        gdata = gam.encode_dxn(meta, c0g.round(), np.asarray(c1).round())
        assert len(gdata) == len(src('ground_aovis.TXTR.part1.bin'))
        open(gfn, 'wb').write(gdata)
        extras.append(('ground_aovis', 'TXTR', 1, src('ground_aovis.TXTR.part1.bin'), gfn))
        if tod == 'night':
            rfn = f'{out}/soldier_radiance_{tag}_night.bin'
            open(rfn, 'wb').write(SS.write_night_radiance(src('stadium_radiance.TXTR.part1.bin')))
            extras.append(('stadium_radiance', 'TXTR', 1, src('stadium_radiance.TXTR.part1.bin'), rfn))
        orig = open(MD.SOURCE, 'rb').read(); new = open(scne, 'rb').read()
        r = {'schema': 'apf2k8_stadium_scne_replacement/v1', 'outer_name_id': NAME_ID[tod], 'inner_name': 'stadium', 'inner_type': 'SCNE',
             'source_part_sha256': H(orig), 'source_part_length': len(orig),
             'new_part_file': os.path.basename(scne), 'new_part_sha256': H(new), 'new_part_length': len(new),
             'description': f'Soldier Field {tag} ({tod}): {desc}', 'time_of_day': tod,
             'look_for': 'Soldier Field 1993 built inside Metro Stadium (no structural change).',
             'extra_parts': [], 'edits': json.load(open(f'{out}/soldier_{tag}_{tod}_edits.json'))['edits']}
        for name, typ, blk, srcb, fn in extras:
            e = {'inner_name': name, 'inner_type': typ, 'source_sha256': H(srcb), 'new_file': os.path.basename(fn),
                 'new_sha256': H(open(fn, 'rb').read())}
            if blk:
                e['block'] = blk
            r['extra_parts'].append(e)
        rfn_ = f'{out}/soldier_{tag}_{tod}.json'
        json.dump(r, open(rfn_, 'w'), indent=1, default=str)
        os.remove(f'{out}/soldier_{tag}_{tod}_edits.json')
        recipes[tod] = rfn_
        print(tod, 'crowd', n, 'spots', s, 'sections', flush=True)
    import chicago_game                                          # SF57: Chicago surroundings in the suburb set
    for rfn_, rr in chicago_game.build_all(tag, out):
        print('surroundings', os.path.basename(rfn_), rr['stats']['vertices'], 'vertices', rr['written']['triangles'], 'triangles', flush=True)
    import sideline_patch                                        # SF66: Metro -> sideline set 6; SF87: tarp rolls out of all 20 sets
    for rfn_, rr in sideline_patch.build_notarps(f'{out}/notarps'):  # tag-free, in the kit's notarps folder (same every build)
        print('sideline', os.path.basename(rfn_), [(r['node'], r['draw'], r['pieces']) for r in rr['rolls']], flush=True)
    print('roster', os.path.basename(sideline_patch.roster(tag, out)), flush=True)
    bat = open(os.path.join(HERE, 'install_template.bat')).read()
    if MD.SAFE:
        desc = desc + ' [fallback: no draw-record change, gold seats show blue]'
    bat = bat.replace('@@CLE@@', CLEVELAND_TAG).replace('@@CLEU@@', CLEVELAND_TAG.upper()).replace('@@TAG@@', tag).replace('@@TAGU@@', tag.upper()).replace('@@DESC@@', desc)
    open(f'{out}/Install Soldier Field in Metro Stadium ({tag.upper()}).bat', 'w', newline='\r\n').write(bat)
    for f in sorted(os.listdir(out)):
        if os.path.isfile(f'{out}/{f}'):                         # SF87: skip the notarps folder
            print(hashlib.md5(open(f'{out}/{f}', 'rb').read()).hexdigest(), f)
    return out, summary


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
