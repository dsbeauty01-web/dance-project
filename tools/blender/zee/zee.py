import bpy, math, random
from mathutils import Vector, Matrix
S=bpy.context.scene
def link(o): S.collection.objects.link(o); return o
def mat(n,c,r=.5,skin=0,em=None,es=0,sheen=0,alpha=1,trans=0):
    m=bpy.data.materials.new(n); b=m.node_tree.nodes['Principled BSDF']; I=b.inputs
    I['Base Color'].default_value=(*c,1); I['Roughness'].default_value=r; I['Subsurface Weight'].default_value=skin; I['Sheen Weight'].default_value=sheen; I['Alpha'].default_value=alpha; I['Transmission Weight'].default_value=trans
    if em: I['Emission Color'].default_value=(*em,1); I['Emission Strength'].default_value=es
    return m
def ball(n,loc,sc,m,par=None,seg=32,rot=(0,0,0)):
    import bmesh
    me=bpy.data.meshes.new(n); b=bmesh.new(); bmesh.ops.create_uvsphere(b,u_segments=seg,v_segments=seg//2,radius=1); b.to_mesh(me); b.free(); me.shade_smooth()
    for v in me.vertices: v.co=Vector((v.co.x*sc[0],v.co.y*sc[1],v.co.z*sc[2]))
    o=link(bpy.data.objects.new(n,me)); o.location=loc; o.rotation_euler=rot; me.materials.append(m); o.parent=par; return o
def empty(n,loc=(0,0,0),par=None): o=link(bpy.data.objects.new(n,None)); o.location=loc; o.parent=par; return o
def furmat(n,root,tip):
    m=bpy.data.materials.new(n); t=m.node_tree; N=t.nodes; N.clear(); out=N.new('ShaderNodeOutputMaterial'); h=N.new('ShaderNodeBsdfHairPrincipled'); h.parametrization='COLOR'
    r=N.new('ShaderNodeValToRGB'); i=N.new('ShaderNodeHairInfo'); r.color_ramp.elements[0].color=(*root,1); r.color_ramp.elements[1].color=(*tip,1); r.color_ramp.elements[0].position=.15
    t.links.new(i.outputs['Intercept'],r.inputs[0]); t.links.new(r.outputs[0],h.inputs['Color']); h.inputs['Roughness'].default_value=.45; h.inputs['Radial Roughness'].default_value=.6
    t.links.new(h.outputs[0],out.inputs[0]); return m
def fur(o,m,count,length,kids=30,mask=None,seed=1,comb=(0,0,-.012)):
    o.data.materials.append(m); mo=o.modifiers.new('fur','PARTICLE_SYSTEM'); p=mo.particle_system; p.seed=seed; s=p.settings
    s.type='HAIR'; s.count=count; s.hair_length=length; s.hair_step=4; s.render_step=4; s.display_step=3; s.child_type='INTERPOLATED'; s.rendered_child_count=kids; s.child_percent=2
    s.material=len(o.data.materials); s.radius_scale=.006; s.root_radius=1; s.tip_radius=.15; s.child_length=1; s.child_length_threshold=.3; s.roughness_1=.03; s.roughness_2=.05; s.roughness_endpoint=.03; s.clump_factor=.35; s.clump_shape=.2
    s.use_advanced_hair=True; s.normal_factor=.02; s.object_align_factor=comb; s.brownian_factor=.006; s.distribution='RAND'
    if mask:
        g=o.vertex_groups.new(name='d')
        for v in o.data.vertices: g.add([v.index],max(0,min(1,mask(v.co))),'REPLACE')
        p.vertex_group_density='d'; p.vertex_group_length='d'
    return o
def build(q=1.0):
    F=furmat('furA',(.10,.05,.42),(.34,.42,1.0)); FB=mat('furB',(1,.80,.70),.6,.15,em=(1,.72,.6),es=.10,sheen=.3); 
    A=mat('skinA',(.16,.10,.5),.7); B=mat('skinB',(.9,.66,.66),.6,.1); W=mat('eyew',(.95,.95,.97),.08); K=mat('pup',(.004,.004,.01),.05); IR=mat('iris',(.02,.42,.5),.12,em=(.0,.5,.55),es=.25)
    HL=mat('hl',(1,1,1),.2,em=(1,1,1),es=3); HO=mat('horn',(1,.72,.35),.35,.2,em=(1,.55,.15),es=.35); MO=mat('mouth',(.16,.012,.03),.45); TO=mat('tongue',(.85,.2,.26),.35,.2); PK=mat('blush',(1,.36,.5),.6)
    WG=mat('wing',(.45,.75,1),.35,.2,em=(.25,.5,1),es=.35); GL=mat('glow',(1,.8,.3),.3,em=(1,.62,.14),es=9); TT=mat('tooth',(1,.98,.93),.25,.1)
    R=empty('Zee'); body=empty('body',(0,0,0),R); b=ball('b',(0,0,0),(.70,.62,.78),A,body); fur(b,F,int(1500*q),.17,34,mask=lambda c:1,comb=(0,0,-.03))
    be=ball('belly',(0,-.13,-.06),(.50,.54,.60),B,body); fur(be,FB,int(900*q),.10,26,seed=3,mask=lambda c:1 if c.y<-.18 else 0,comb=(0,0,-.025))
    H=empty('head',(0,-.06,1.18),R); h=ball('h',(0,0,0),(1.0,.88,.86),A,H,48)
    def fm(c):
        ex=min(((c.x-.36)**2+(c.z-.10)**2)**.5,((c.x+.36)**2+(c.z-.10)**2)**.5); m=((c.x/.36)**2+((c.z+.36)/.2)**2)**.5
        return 1 if c.y>-.3 else max(.45 if ex>.31 else 0,min(1,(ex-.27)*5))*max(.7,min(1,(m-.9)*3))
    fur(h,F,int(2600*q),.19,40,seed=5,mask=fm,comb=(0,.03,.012))
    mz=ball('muz',(0,-.70,-.24),(.40,.30,.25),B,H); fur(mz,FB,int(800*q),.055,24,seed=6,mask=lambda c:1 if c.y<.05 and not(abs(c.x)<.24 and c.z<.03 and c.y<-.12) else 0,comb=(0,0,-.006))
    ball('nose',(0,-.985,-.10),(.085,.05,.055),mat('nose',(.10,.05,.22),.25),H)
    M=empty('mouth',(0,-.955,-.30),H); mo=ball('mo',(0,0,0),(.23,.07,.15),MO,M,40)
    for v in mo.data.vertices: v.co.z=(v.co.z*.18 if v.co.z>0 else v.co.z)+1.5*v.co.x**2-.01; v.co.y+=.9*v.co.x**2
    ball('to',(0,-.03,-.085),(.115,.055,.05),TO,M)
    for x in(-.055,.055): ball('tt',(x*1.3,-.058,.0),(.028,.02,.036),TT,M,16)
    lids=[]
    for s in(-1,1):
        E=empty('eye%d'%s,(.36*s,-.62,.10),H); ball('w',(0,0,0),(.285,.27,.31),W,E,40); P=empty('gaze%d'%s,(0,0,0),E)
        ball('i',(-.03*s,-.155,.0),(.205,.14,.225),IR,P,32); ball('p',(-.03*s,-.205,.0),(.148,.10,.17),K,P,32); ball('hl',(.05,-.292,.075),(.040,.018,.046),HL,P,16); ball('hl2',(-.055,-.288,-.055),(.02,.012,.022),HL,P,12)
        import bmesh
        me=bpy.data.meshes.new('lid'); bm=bmesh.new(); bmesh.ops.create_uvsphere(bm,u_segments=32,v_segments=24,radius=1)
        bmesh.ops.delete(bm,geom=[v for v in bm.verts if v.co.z<-.01],context='VERTS'); bm.to_mesh(me); bm.free(); me.shade_smooth()
        for v in me.vertices: v.co=Vector((v.co.x*.305,v.co.y*.30,v.co.z*.33))
        me.materials.append(A); L=link(bpy.data.objects.new('lid%d'%s,me)); L.parent=E; L.rotation_euler=(math.radians(-62),0,0); L.modifiers.new('s','SOLIDIFY').thickness=.02; lids.append(L)
        c=ball('bl',(.66*s,-.60,-.20),(.12,.05,.075),PK,H,20,(0,0,.75*s))
        ho=empty('hornr%d'%s,(.36*s,-.05,.76),H); 
        cu=bpy.data.curves.new('ho','CURVE'); cu.dimensions='3D'; cu.bevel_depth=.13; cu.bevel_resolution=6; cu.use_fill_caps=True; sp=cu.splines.new('BEZIER'); sp.bezier_points.add(2)
        for bp,(cc,rr) in zip(sp.bezier_points,(((0,0,-.1),1),((.10*s,.03,.17),.62),((.02*s,.02,.40),.10))): bp.co=cc; bp.radius=rr; bp.handle_left_type=bp.handle_right_type='AUTO'
        cu.materials.append(HO); hh=link(bpy.data.objects.new('ho',cu)); hh.parent=ho
        ea=empty('ear%d'%s,(.86*s,.0,.34),H); e=ball('ear',(.26*s,0,.10),(.34,.09,.17),A,ea,28,(0,-.42*s,0)); fur(e,F,int(420*q),.12,28,seed=9+s,comb=(.03*s,0,.01)); ball('ein',(.25*s,-.065,.09),(.24,.05,.10),B,ea,24,(0,-.42*s,0))
        a=empty('arm%d'%s,(.58*s,-.16,.34),R); ar=ball('ar',(.20*s,-.05,-.14),(.25,.15,.17),A,a,28,(0,.55*s,0)); fur(ar,F,int(420*q),.10,26,seed=12+s,comb=(.02*s,0,-.015)); 
        for k in(-1,0,1): ball('fi',(.42*s,-.11+.03*abs(k)+k*.06,-.30+.0*k),(.065,.06,.065),B,a,16)
        l=empty('leg%d'%s,(.33*s,-.10,-.62),R); le=ball('le',(0,-.06,-.10),(.24,.27,.22),A,l,28); fur(le,F,int(420*q),.10,26,seed=15+s,comb=(0,0,-.02))
        for k in(-1,0,1): ball('toe',(k*.11,-.31+.03*abs(k),-.20),(.07,.08,.065),B,l,16)
        w=empty('wing%d'%s,(.30*s,.50,.42),R); pts=[(0,0,0),(.28,.05,.42),(.72,.08,.80),(1.18,.12,.92),(1.30,.12,.62),(1.02,.10,.56),(1.08,.10,.28),(.78,.08,.27),(.76,.06,.0),(.46,.04,.04),(.30,.02,-.16)]
        me=bpy.data.meshes.new('wing'); me.from_pydata([(p[0]*s,p[1],p[2]) for p in pts]+[(.52*s,-.03,.34)],[],[(i,(i+1)%11,11) for i in range(11)]); me.materials.append(WG); wo=link(bpy.data.objects.new('wm',me)); wo.parent=w; me.shade_smooth()
        su=wo.modifiers.new('su','SUBSURF'); su.levels=su.render_levels=3; so=wo.modifiers.new('so','SOLIDIFY'); so.thickness=.05; so.offset=0
    par=empty('tail0',(0,.50,-.38),R); T=[par]
    for k in range(7):
        r=.27-.026*k; o=ball('t%d'%k,(0,.10,0),(r,r*1.25,r),A,par,24); fur(o,F,int(260*q),.12,26,seed=30+k,comb=(0,.03,0))
        if k<6: par=empty('tail%d'%(k+1),(0,.24-.008*k,.035*k),par); T.append(par)
    st=empty('star',(0,.34,.10),par); v=[]; 
    for k in range(10): a=math.pi/2+k*math.pi/5; r=.36 if k%2==0 else .185; v.append((math.cos(a)*r,0,math.sin(a)*r))
    me=bpy.data.meshes.new('star'); me.from_pydata(v+[(0,-.12,0),(0,.12,0)],[],[(i,(i+1)%10,10) for i in range(10)]+[((i+1)%10,i,11) for i in range(10)]); me.materials.append(GL); so=link(bpy.data.objects.new('starm',me)); so.parent=st; bv=so.modifiers.new('b','BEVEL'); bv.width=.05; bv.segments=3
    d=bpy.data.lights.new('sl','POINT'); d.color=(1,.65,.25); d.energy=25; d.shadow_soft_size=.3; lo=link(bpy.data.objects.new('sl',d)); lo.parent=st
    # tuft
    for k,(x,z,r) in enumerate(((0,.86,.16),(-.13,.82,.12),(.13,.82,.12))):
        t=ball('tu',(x,-.30,z),(r,)*3,A,H,16); fur(t,FB if k else F,int(110*q),.26,24,seed=50+k,comb=(x*.2,-.01,.05))
    return R,T
