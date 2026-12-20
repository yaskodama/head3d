# 頭部ワイヤーフレーム JSON を Blender に色つきで読み込む
# 使い方: Blender --python blender_import_head.py -- file.json [file2.json ...]
#  新形式(cm): face[[x,y,z,色]], crown[[x,y,z,回数,色,(髪=1),(非表示=1)]], ears, faceEdges, grid, (hair, iris)
#  旧形式: points[x,y,z,...], edges（顔の網目だけ）
import bpy, bmesh, json, sys, os, math
args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
srgb2lin=lambda v: v/12.92 if v<=0.04045 else ((v+0.055)/1.055)**2.4
def hexrgb(h): return tuple(srgb2lin(int(h[i:i+2],16)/255) for i in (1,3,5))+(1.0,)   # 表示の色＝sRGB の16進 → Blender の線形色
lum=lambda c: .3*c[0]+.59*c[1]+.11*c[2]
def to_bl(p,sc): return (p[0]*sc, -p[2]*sc, p[1]*sc)       # y上・z前 → Blender の z上・-y前
for o in list(bpy.data.objects): bpy.data.objects.remove(o, do_unlink=True)
mat=bpy.data.materials.new('頂点の色'); mat.use_nodes=True
nt=mat.node_tree; bsdf=nt.nodes.get('Principled BSDF'); attr=nt.nodes.new('ShaderNodeVertexColor'); attr.layer_name='Col'
nt.links.new(attr.outputs['Color'], bsdf.inputs['Base Color']); bsdf.inputs['Roughness'].default_value=.6
def make(name,verts,edges,faces=(),cols=None,off=0,parent=None):
    me=bpy.data.meshes.new(name); me.from_pydata([(v[0]+off,v[1],v[2]) for v in verts],edges,list(faces)); me.update()
    ob=bpy.data.objects.new(name,me); bpy.context.collection.objects.link(ob)
    if cols is not None:
        ca=me.color_attributes.new('Col','FLOAT_COLOR','POINT')
        for i,c in enumerate(cols): ca.data[i].color=c
        me.materials.append(mat)
    if faces:
        bm=bmesh.new(); bm.from_mesh(me); bmesh.ops.recalc_face_normals(bm,faces=bm.faces); bm.to_mesh(me); bm.free()
        for p in me.polygons: p.use_smooth=True
    return ob
def inhull(x,y,H):   # 凸包の内側か
    n=len(H)
    for i in range(n):
        ax,ay=H[i]; bx,by=H[(i+1)%n]
        if (bx-ax)*(y-ay)-(by-ay)*(x-ax)<0: return False
    return True
def hull(P):
    P=sorted(set(P)); 
    if len(P)<3: return P
    def half(pts):
        h=[]
        for p in pts:
            while len(h)>=2 and (h[-1][0]-h[-2][0])*(p[1]-h[-2][1])-(h[-1][1]-h[-2][1])*(p[0]-h[-2][0])<=0: h.pop()
            h.append(p)
        return h
    lo=half(P); up=half(P[::-1]); return lo[:-1]+up[:-1]
# MediaPipe の目の輪郭（まぶたの縁の順）
EYE_RINGS=[[33,7,163,144,145,153,154,155,133,173,157,158,159,160,161,246],
           [263,249,390,373,374,380,381,382,362,398,384,385,386,387,388,466]]
off=0
for path in args:
    d=json.load(open(path)); base=os.path.splitext(os.path.basename(path))[0].replace(' ','')
    if 'points' in d:                                        # 旧形式
        P=d['points']; sc=0.6
        make(base+'_顔',[to_bl(P[i:i+3],sc) for i in range(0,len(P),3)],[tuple(e) for e in d['edges']],off=off)
        off+=0.35; continue
    sc=0.01 if d.get('unit')=='cm' else 0.6
    F=d['face']; C=d['crown']; g=d['grid']; nl,nla=g['nlon'],g['nlat']
    # --- 顔（三角形＋映像の色） ---
    E=[tuple(e) for e in d['faceEdges']]; adj=[set() for _ in F]
    for a,b in E: adj[a].add(b); adj[b].add(a)
    tri=[(a,b,c) for a,b in E for c in adj[a] if c>b and c in adj[b]]
    fc=[hexrgb(p[3]) for p in F]
    make(base+'_顔',[to_bl(p,sc) for p in F],[],tri,fc,off)
    skinL=sum(lum(c) for c in fc[:468])/468
    # --- 髪の色：保存に入っていればそれ、無ければ頭の点の暗い側から ---
    seenC=[hexrgb(p[4]) for p in C if p[4]]
    if d.get('hair'): hairC=hexrgb(d['hair'])
    else:
        dk=sorted(seenC,key=lum)[:max(1,int(len(seenC)*.4))] or [(0.01,0.01,0.01,1)]
        hairC=tuple(sum(c[k] for c in dk)/len(dk)*.6 for k in range(3))+(1.0,)
    thr=(lum(hairC)+skinL)/2
    # --- 頭蓋：顔の裏（前半分で顔の輪郭の内側）は外す ---
    if len(C[0])>=7: hid=[p[6] for p in C]
    else:
        Hh=hull([(p[0],p[1]) for p in F[:468]])
        hid=[1 if (math.cos(2*math.pi*(k%nl)/nl)>0.15 and inhull(C[k][0],C[k][1],Hh)) else 0 for k in range(len(C))]
    cc=[]
    for p in C:
        if len(p)>=6: isHair=p[5]==1
        else: isHair=(not p[4]) or lum(hexrgb(p[4]))<thr
        cc.append(hairC if isHair else hexrgb(p[4]))
    FC=[]
    for j in range(nla):
        for i in range(nl):
            q=j*nl+i; r=j*nl+(i+1)%nl; s_=(j+1)*nl+(i+1)%nl; t=q+nl
            if not (hid[q] or hid[r] or hid[s_] or hid[t]): FC.append((q,t,s_,r))
    top=nla*nl; 
    make(base+'_頭',[to_bl(p,sc) for p in C],[],FC,cc,off)
    # 頭頂のふた（最上段の輪の中心）
    ring=[to_bl(C[top+i],sc) for i in range(nl)]; cz=sum(v[2] for v in ring)/nl
    cen=(sum(v[0] for v in ring)/nl,sum(v[1] for v in ring)/nl,cz)
    make(base+'_頭頂',ring+[cen],[],[(i,(i+1)%nl,nl) for i in range(nl)],[hairC]*(nl+1),off)
    # --- 目：白目（まぶたの輪）・黒目（虹彩）・瞳孔 ---
    irisCols=[hexrgb(h) for h in d['iris']] if d.get('iris') else None
    for e,ring_i in enumerate(EYE_RINGS):
        R=[F[i] for i in ring_i]; cx=sum(p[0] for p in R)/16; cy=sum(p[1] for p in R)/16; czz=sum(p[2] for p in R)/16
        ic=min((468,473),key=lambda b:(F[b][0]-cx)**2+(F[b][1]-cy)**2)
        lift=lambda p,dz:(p[0],p[1],p[2]+dz)
        make(f'{base}_白目{e}',[to_bl(lift(p,.04),sc) for p in R]+[to_bl((cx,cy,czz+.04),sc)],[],[(16,i,(i+1)%16) for i in range(16)],[hexrgb('#ddd9d2')]*17,off)
        Cc=F[ic]; rad=sum(math.hypot(F[ic+k][0]-Cc[0],F[ic+k][1]-Cc[1]) for k in range(1,5))/4
        poly=[(p[0],p[1]) for p in R]
        def inside(x,y):
            c=False
            for a in range(16):
                (x1,y1),(x2,y2)=poly[a],poly[a-1]
                if (y1>y)!=(y2>y) and x<(x2-x1)*(y-y1)/(y2-y1)+x1: c=not c
            return c
        for rr,col,dz,nm in [(rad,irisCols[e] if irisCols else hexrgb('#2a1f1a'),.07,'黒目'),(rad*.42,(0.0,0.0,0.0,1.0),.10,'瞳孔')]:
            vs=[]
            for k in range(24):
                a=2*math.pi*k/24; x=Cc[0]+rr*math.cos(a); y=Cc[1]+rr*math.sin(a)
                if not inside(x,y):
                    lo,hi=0.0,1.0
                    for _ in range(10):
                        m=(lo+hi)/2
                        if inside(Cc[0]+(x-Cc[0])*m,Cc[1]+(y-Cc[1])*m): lo=m
                        else: hi=m
                    x=Cc[0]+(x-Cc[0])*lo; y=Cc[1]+(y-Cc[1])*lo
                vs.append(to_bl((x,y,Cc[2]+dz),sc))
            vs.append(to_bl((Cc[0],Cc[1],Cc[2]+dz),sc))
            make(f'{base}_{nm}{e}',vs,[],[(24,k,(k+1)%24) for k in range(24)],[col]*25,off)
    # --- 耳（線） ---
    A=d.get('ears',[])
    if A: make(base+'_耳',[to_bl(p,sc) for p in A],[(i,i+1) for i in range(0,len(A),2)],off=off)
    off+=0.35
# 光と画面
bpy.ops.object.light_add(type='SUN',location=(0.5,-1,1)); bpy.context.object.data.energy=3
def view():
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas:
            if a.type=='VIEW_3D':
                sp=a.spaces.active; sp.shading.type='SOLID'; sp.shading.color_type='ATTRIBUTE'; sp.shading.light='STUDIO'
                sp.overlay.show_wireframes=False
                r=[x for x in a.regions if x.type=='WINDOW'][0]
                with bpy.context.temp_override(window=w,area=a,region=r):
                    bpy.ops.object.select_all(action='SELECT'); bpy.ops.view3d.view_axis(type='FRONT'); bpy.ops.view3d.view_all()
                    bpy.ops.view3d.view_orbit(angle=math.radians(25),type='ORBITRIGHT'); bpy.ops.object.select_all(action='DESELECT')
    return None
bpy.app.timers.register(view, first_interval=1.0)
