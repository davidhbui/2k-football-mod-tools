import json,struct,sys,base64,numpy as np
sys.path.insert(0,'tools'); import apf_scene
TAG = sys.argv[1] if len(sys.argv) > 1 else 'wm15'
b=open(f'cleveland_{TAG}_night.scne.bin','rb').read()
sc=apf_scene.parse_scene_system_part(b,outer_index=0,inner_index=0)
n=[x for x in sc['nodes'] if x['name']=='group537'][0]; st=n['meshes'][0]['streams'][0]
dec={x['indexed_semantic']:x['byte_offset'] for x in n['vertex_declarations']}
C=(np.array([struct.unpack_from('>3f',b,st['start']+v*4*st['stride']+dec['TEXCOORD1']) for v in range(230)])/100).astype(np.float32)
D=json.load(open('/tmp/claude-0/viewer_data.json'))
# WM69-72: the Cleveland surroundings (same mesh the game build writes into Landmark's exterior), one part per look
import cle_exterior as ce
_M=ce.build(); _P=(np.array(_M.P,float)/100).astype(np.float32)
SUR={'sur_water':(['water'],'#4f7b96','Lake Erie'),'sur_land':(['land','roof'],'#8c887c','City ground, breakwater, roofs'),
     'sur_stone':(['stone_a','stone_b'],'#d6c9ad','Limestone towers (Terminal, Key, civic)'),'sur_glass':(['glass_a','glass_b'],'#8fae9f','Glass towers (Erieview, 200 Public Sq.)'),
     'sur_office':(['office_a','office_b','office_c','office_d'],'#9b958c','Office blocks, warehouses, lighthouse, freighter')}
for k,(roles,col,lab) in SUR.items():
    T=np.array([t for r in roles for t in _M.tris.get(r,[])],np.uint32)
    used=np.unique(T); remap=np.full(len(_P),-1,np.int64); remap[used]=np.arange(len(used))
    D['parts'][k]={'p':base64.b64encode(_P[used].tobytes()).decode(),'i':base64.b64encode(remap[T].astype(np.uint32).tobytes()).decode(),'c':col,'v':int(len(used)),'mat':[]}
D['dims'].append(['Surroundings','Lake Erie north, downtown 1993 south-east (33 buildings), the Flats west; 736 vertices in the exterior file'])
D['glows']=base64.b64encode(C.tobytes()).decode()
import io
from PIL import Image
buf=io.BytesIO(); Image.open('/tmp/claude-0/sb_atlas.png').convert('RGB').save(buf,'JPEG',quality=85)
D['atlas']='data:image/jpeg;base64,'+base64.b64encode(buf.getvalue()).decode()
# the game's video screen on the scoreboard (approximate size; drawn as a dark-blue panel)
D['screen']=[0.0,21.95,114.87]
D['dims'].append(['Light towers','6 × lamp wall 28 m × 8.5 m on 10 m frames'])
D['dims'].append(['Glows / lens flares','230 (39, 39, 38, 38, 38, 38), 7.2 m each'])
t=open('/tmp/claude-0/viewer_wm_template.html').read()
rep=[
('<span class="tag">WM10</span>','<span class="tag">'+TAG.upper()+'</span>'),
('aria-label="3D model of Cleveland Municipal Stadium, WM6 build"','aria-label="3D model of Cleveland Municipal Stadium, WM15 build"'),
('<button id="tog-field" aria-pressed="true">Game\'s own field</button>','<button id="tog-field" aria-pressed="true">Game\'s own field</button>\n    <button id="tog-night" aria-pressed="false">Night</button>'),
('<button id="cam-top">Plan</button>','<button id="cam-tower">From the field</button>\n    <button id="cam-top">Plan</button>'),
('<h2>What changed since WM6</h2>','<h2>What changed since WM10</h2>'),
('''padwall:["Field-wall padding","slot m28"], lights:["Light banks","slot m31"],''','''padwall:["Padded wall, upper-deck fascia","slot m64"], lights:["Light banks","slot m31"], lamps:["Lamp walls","slot m75"],'''),
("emissive:k==='lights'?0x777755:0x000000","emissive:(k==='lights'||k==='lamps')?0x99998a:0x000000"),
("pound:[[0,12,86],[0,4,0]], top:","pound:[[0,12,86],[0,4,0]], tower:[[20,2,-20],[-80,40,-30]], board:[[0,8,40],[0,20,108]], top:"),
('ads:["Ad boards","slot m42"]','ads:["Scoreboard face, ad boards","slot m42"], steps:["Sloped step base","slot m26"], screen:["Stand-end steel mesh screen","slot m25"], masonry:["Tan masonry end blocks","slot m34"]'),
('seat_box:["Red box seats","slot m61"]','seat_box:["Red seats: boxes + upper deck front","slot m61"], seat_yellow:["Yellow upper-deck seats","slot m37"]'),
('seat_main:["Blue seats, decks and bleachers","slot m60"]','seat_main:["Blue seats: lower deck + bleachers","slot m60"]'),
('structure:["Concrete stands","slot m10"]','structure:["Concrete stands, columns","slots m10 + m5"]'),

('<button id="cam-top">Plan</button>','<button id="cam-board">Scoreboard</button>\n    <button id="cam-top">Plan</button>'),
("  const m=new THREE.Mesh(g,mat); scene.add(m); groups[k]=m;","  if(p.uv&&DATA.atlas){g.setAttribute('uv',new THREE.BufferAttribute(b64(p.uv,Float32Array),2));const tx=new THREE.TextureLoader().load(DATA.atlas);tx.flipY=false;mat.map=tx;mat.color=new THREE.Color(0xffffff);mat.needsUpdate=true;}\n  const m=new THREE.Mesh(g,mat); scene.add(m); groups[k]=m;"),
]
for a,c in rep:
    assert a in t, a; t=t.replace(a,c)
i=t.index('<ul class="notes">'); j=t.index('</ul>',i)
t=t[:i]+'''<ul class="notes">
        <li>WM88: the upper-deck front rail now stands on a half-height concrete wall (half wall, half rail).</li>
        <li>WM87: an aisle at the end of the field-level extension on the west curve, right next to the taller lower-deck wall.</li>
        <li>WM86: the lower-deck and bleacher front walls carried up 1 m in solid blue instead of the rails.</li>
        <li>WM84: blue rails along the front walls of the lower deck and the bleachers (WM85: none on the west-curve extension), matching the upper-deck parapet rail.</li>
        <li>WM83: thinner concrete across the upper-deck front (1.3 m instead of 2.5 m); the box level and sign band sit 1.2 m higher.</li>
        <li>WM82: box level rebuilt from the photo: a single row of black seats on a balcony behind a blue rail, the box windows set back, one continuous sign band underneath.</li>
        <li>WM79: Landmark's three steam puffs hidden (their emitters moved under the ground).</li>
        <li>WM78: night lighting from the six floodlight banks -- each spot of the stands and each fan is lit by how squarely it sits in a bank's beam, its distance and whether the roof blocks it; dim under the roof.</li>
        <li>WM75: baked sun shadows for day (sun almost overhead) and afternoon (low sun from the south): on the field, the stands and every fan; areas under the roof get less sky light.</li>
        <li>WM74/76: bigger floodlight glows (7.2 m) on the full 10 x 4 grid per bank.</li>
        <li>WM71: the steel (trusses, rafters, rails, light-tower frames) now really shows the grey-green in game.</li>
        <li>WM69-72: Cleveland surroundings in Landmark's exterior file: Lake Erie right along the north stands and downtown's edge, the 1993 skyline south-east (Key Tower, Terminal Tower, 200 Public Square, Erieview and 29 more at real positions and heights), the Flats and ore docks to the west, a breakwater, lighthouse and lake freighter. Everything past 250 m is pulled in to half distance and shrunk to match, so it looks the right size from the field.</li>
        <li>WM80 (test): Landmark's stadium-table byte set to Amity Stadium's value to test snow build-up on the field.</li>
        <li>Press Night to see the glows; Surroundings toggles the city and lake.</li>
      '''+t[j:]
glow_js='''
// 230 glow sprites = the game's glows and lens-flare points
const glowTex=(function(){const c=document.createElement('canvas');c.width=c.height=64;const x=c.getContext('2d');
  const g=x.createRadialGradient(32,32,0,32,32,32);g.addColorStop(0,'rgba(255,255,255,1)');g.addColorStop(.25,'rgba(220,230,255,.85)');
  g.addColorStop(1,'rgba(150,170,255,0)');x.fillStyle=g;x.fillRect(0,0,64,64);return new THREE.CanvasTexture(c)})();
const glowGeo=new THREE.BufferGeometry(); glowGeo.setAttribute('position',new THREE.BufferAttribute(b64(DATA.glows,Float32Array),3));
const glows=new THREE.Points(glowGeo,new THREE.PointsMaterial({map:glowTex,size:7.2,sizeAttenuation:true,transparent:true,
  depthWrite:false,blending:THREE.AdditiveBlending,color:0xffffff}));
scene.add(glows); glows.visible=false;
const hemi=scene.children.find(o=>o.isHemisphereLight);
document.getElementById('tog-night').addEventListener('click',e=>{const b=e.currentTarget;const on=b.getAttribute('aria-pressed')!=='true';
  b.setAttribute('aria-pressed',on?'true':'false');glows.visible=on;
  const col=new THREE.Color(on?'#0d1420':sky.getStyle());scene.background=col;scene.fog.color=col;
  hemi.intensity=on?0.35:0.8;sun.intensity=on?0.15:0.7;});
'''
glow_js+='''
const scr=new THREE.Mesh(new THREE.PlaneGeometry(15,7.5),new THREE.MeshBasicMaterial({color:0x29466e}));
scr.position.set(...DATA.screen); scr.rotation.y=Math.PI; scene.add(scr);
'''
t=t.replace("const presets={", glow_js+"const presets={",1)
t=t.replace('const DATA = __DATA__;','const DATA = '+json.dumps(D,separators=(',',':'))+';')
# WM68: the steel has its own group now -- label it and include it in the roof toggle
_a='dark:["Roof, steel and scoreboard","slot m29"],'
assert _a in t
t=t.replace(_a,'dark:["Roof, box windows, scoreboard back","slot m29"], steel:["Grey-green steel","slots m62 + m63"],')
t=t.replace("toggle('tog-roof',['dark']);","toggle('tog-roof',['dark','steel']); toggle('tog-sur',['sur_water','sur_land','sur_stone','sur_glass','sur_office']);")
t=t.replace(_a.replace('dark:["Roof, steel and scoreboard","slot m29"],','') or 'x','x') if False else t
t=t.replace('steel:["Grey-green steel","slots m62 + m63"],','steel:["Grey-green steel","slots m62 + m63"], sur_water:["Lake Erie","exterior"], sur_land:["City ground, breakwater, roofs","exterior"], sur_stone:["Limestone towers (Terminal, Key, civic)","exterior"], sur_glass:["Glass towers (Erieview, 200 Public Sq.)","exterior"], sur_office:["Offices, warehouses, lighthouse, freighter","exterior"],')
t=t.replace('<button id="tog-roof" aria-pressed="true">Roof, steel, scoreboard</button>','<button id="tog-roof" aria-pressed="true">Roof, steel, scoreboard</button>\n    <button id="tog-sur" aria-pressed="true">Surroundings</button>')
t=t.replace("pound:[[0,12,86],[0,4,0]], tower:","pound:[[0,12,86],[0,4,0]], skyline:[[-30,45,60],[-450,40,420]], tower:")
t=t.replace('<button id="cam-top">Plan</button>','<button id="cam-skyline">Skyline</button>\n    <button id="cam-top">Plan</button>')
t=t.replace("scene.add(grid);","scene.add(grid); grid.visible=false;")
t=t.replace("scene.fog=new THREE.Fog(sky,450,1000);","scene.fog=new THREE.Fog(sky,500,1400);")
open('/tmp/claude-0/cleveland_viewer.html','w').write(t)
print(len(t), list(D['parts']))
