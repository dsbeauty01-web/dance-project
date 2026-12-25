import sys; sys.path.insert(0,'/dev/shm/w'); import bpy,math,random,os
bpy.ops.wm.read_factory_settings(use_empty=True)
from zee import *; import bmesh
from mathutils import noise
Q=float(os.environ.get('Q','1')); random.seed(4)
R,T=build(Q); FPS=24; N=264
def aimq(o,t): return (Vector(t)-Vector(o)).to_track_quat('-Z','Y').to_euler()
def islet(n,loc,r,top,par=None,seed=0):
    g=mat('gr'+n,top,.8,sheen=.4); k=mat('rk'+n,(.20,.13,.30),.85); me=bpy.data.meshes.new(n); b=bmesh.new(); bmesh.ops.create_uvsphere(b,u_segments=200,v_segments=140,radius=1); b.to_mesh(me); b.free(); me.shade_smooth()
    for v in me.vertices:
        c=v.co; ns=noise.noise(Vector((c.x*2+seed,c.y*2,c.z*2))); q=1+.10*ns+.05*noise.noise(c*5+Vector((seed,0,0)))
        if c.z>0: v.co=Vector((c.x*r*q,c.y*r*q,.16*r*c.z**.6+.05*r*ns*(1 if c.z>.3 else 0)))
        else: d=-c.z; v.co=Vector((c.x*r*q*(1-.25*d),c.y*r*q*(1-.25*d),-d*r*1.25*(1+.35*ns)))
    me.materials.append(g); me.materials.append(k)
    for p in me.polygons: p.material_index=0 if p.center.z>-.05*r else 1
    o=link(bpy.data.objects.new(n,me)); o.location=loc; return o
def cyl(loc,r,h,m,par,r2=None,seg=40,rot=(0,0,0),bev=.03):
    me=bpy.data.meshes.new('c'); b=bmesh.new(); bmesh.ops.create_cone(b,cap_ends=True,segments=seg,radius1=r,radius2=r if r2 is None else r2,depth=h); b.to_mesh(me); b.free(); me.shade_smooth(); me.materials.append(m); o=link(bpy.data.objects.new('c',me)); o.location=loc; o.rotation_euler=rot; o.parent=par
    if bev: bb=o.modifiers.new('b','BEVEL'); bb.width=bev; bb.segments=3; bb.limit_method='ANGLE'
    return o
def torus(loc,R_,r,m,par,rot=(0,0,0)):
    cu=bpy.data.curves.new('t','CURVE'); cu.dimensions='3D'; cu.bevel_depth=r; cu.bevel_resolution=6; s=cu.splines.new('NURBS'); s.points.add(15); s.use_cyclic_u=True
    for i,p in enumerate(s.points): a=i*math.tau/16; p.co=(math.cos(a)*R_,math.sin(a)*R_,0,1)
    cu.materials.append(m); o=link(bpy.data.objects.new('t',cu)); o.location=loc; o.rotation_euler=rot; o.parent=par; return o
def lamp(loc,c,e,par=None,s=.6): d=bpy.data.lights.new('p','POINT'); d.color=c; d.energy=e; d.shadow_soft_size=s; o=link(bpy.data.objects.new('p',d)); o.location=loc; o.parent=par; return o
wake=[]   # (emission inputs, light, on frame)
def glowmat(n,c,es,on): m=mat(n,tuple(x*.5 for x in c),.35,em=c,es=es); wake.append((m,es,on)); return m
ISL=[]
def reg(o,on,c,e,h=2.2): l=lamp((0,-.6,h),c,e,o,.8); wake.append((l,e,on)); ISL.append(o)
# 1 dance island
o=islet('dance',(-5.2,5.5,-.6),2.7,(.55,.20,.62),seed=1); g1=glowmat('d1',(1,.15,.65),7,150); g2=glowmat('d2',(.1,.8,1),7,150); dk=mat('stage',(.10,.05,.20),.25)
cyl((0,0,.50),1.75,.22,dk,o,seg=64); torus((0,0,.60),1.76,.05,g1,o); torus((0,.95,1.85),1.45,.075,g2,o,(math.pi/2,0,0)); torus((0,.98,1.85),1.18,.05,g1,o,(math.pi/2,0,0))
for i,(x,y) in enumerate(((-.7,-.5),(0,-.5),(.7,-.5),(-.7,.2),(0,.2),(.7,.2))): cyl((x,y,.64),.29,.05,(g1,g2)[i%2],o,seg=6)
db=ball('db',(0,.4,3.05),(.38,)*3,mat('mir',(.9,.9,1),.05),o,24); db.data.materials[0].node_tree.nodes['Principled BSDF'].inputs['Metallic'].default_value=1; [setattr(p,'use_smooth',False) for p in db.data.polygons]
reg(o,150,(1,.3,.8),420)
# 2 band island
o=islet('band',(5.0,6.2,.5),2.6,(.95,.52,.18),seed=5); wd=mat('wood',(.85,.18,.16),.35); cr=mat('skin',(.98,.93,.84),.5); go=mat('gold',(1,.68,.2),.25); go.node_tree.nodes['Principled BSDF'].inputs['Metallic'].default_value=1; g3=glowmat('b1',(1,.62,.12),7,164)
for x,y,r,h in((-.95,-.2,.55,.75),(.05,-.55,.42,.5),(.95,-.1,.62,.95)): cyl((x,y,.45+h/2),r,h,wd,o); cyl((x,y,.47+h),r*1.02,.07,cr,o); torus((x,y,.45+h),r*1.03,.045,go,o); torus((x,y,.50),r*1.03,.045,go,o)
for x in(-1.35,1.35):
    for k in range(3): cyl((x,1.0,.75+k*.72),.5,.7,dk,o,seg=6,rot=(0,0,.5)); torus((x,.55,.75+k*.72),.27,.045,g3,o,(math.pi/2,0,0)); ball('cn',(x,.60,.75+k*.72),(.2,.1,.2),cr,o,20)
for i in range(7): 
    x=-.75+i*.25; cyl((x,.75,1.35+.12*abs(3-i)),.085,1.0+.24*abs(3-i),go,o,seg=20)
reg(o,164,(1,.7,.3),420)
# 3 ice island
o=islet('ice',(-2.6,11.5,2.4),2.7,(.62,.85,1.0),seed=9); ic=glowmat('ice',(.25,.75,1),1.3,178); ib=ic.node_tree.nodes['Principled BSDF']; ib.inputs['Transmission Weight'].default_value=.6; ib.inputs['Roughness'].default_value=.12; ib.inputs['Base Color'].default_value=(.6,.88,1,1)
for i in range(17):
    a=random.uniform(.0,math.pi)*1.0; r=random.uniform(.9,1.9); h=random.uniform(.9,2.5)*(1.15 if r>1.2 else .7); cyl((math.cos(a)*r,math.sin(a)*r*.8+.1,.3+h/2),.30,h,ic,o,.03,6,(random.uniform(-.25,.25),math.cos(a)*.35,random.random()),0)
pd=mat('pond',(.35,.75,.95),.04); cyl((0,-.7,.44),1.15,.06,pd,o,seg=48)
for x,z in((.0,.75),): 
    sn=mat('snow',(.95,.97,1),.7,.3); ball('s1',(1.0,-.9,.72),(.36,)*3,sn,o,24); ball('s2',(1.0,-.92,1.2),(.25,)*3,sn,o,24); cyl((1.0,-1.2,1.2),.05,.22,mat('car',(1,.4,.05),.6),o,.005,12,(math.pi/2,0,0),0)
    for s in(-.08,.08): ball('e',(1.0+s,-1.155,1.27),(.03,)*3,mat('ey',(0,0,0),.2),o,10)
reg(o,178,(.4,.8,1),460)
# 4 mushroom jungle
o=islet('jungle',(3.6,12.6,3.0),2.9,(.16,.62,.30),seed=13); g4=glowmat('j1',(.25,1,.45),5,192); st=mat('stem',(.95,.88,.78),.6,.2)
for x,y,h,r,c in((-1.1,.2,2.2,1.05,(.95,.16,.22)),(.9,.5,3.0,1.25,(.55,.22,.95)),(.1,-.7,1.1,.6,(1,.55,.12)),(1.7,-.5,1.3,.62,(.1,.75,.85)),(-1.9,-.4,1.0,.5,(1,.4,.7))):
    cyl((x,y,.3+h/2),.17*r+.06,h,st,o,.12*r+.04); cm=mat('cap',c,.35,.15); ca=ball('cap',(x,y,.28+h),(r,r,r*.62),cm,o,40)
    for v in ca.data.vertices:
        if v.co.z<0: v.co.z*=.22
    for k in range(9): a=k*2.4; e=.35+.07*(k%4)*1.6; ball('sp',(x+math.cos(a)*math.sin(e*1.6)*r*.98,y+math.sin(a)*math.sin(e*1.6)*r*.98,.28+h+math.cos(e*1.6)*r*.61),(.11*r,.11*r,.06*r),st,o,14)
for i in range(26): a=random.random()*math.tau; r=random.uniform(.6,2.5); ball('gl',(math.cos(a)*r,math.sin(a)*r,.40+random.random()*.12),(.06,)*3,g4,o,10)
reg(o,192,(.4,1,.6),420)
# clouds
cm=mat('cloud',(.80,.72,1.0),.9,.6); 
def cloud(loc,s,k=9):
    e=empty('cl',loc)
    for i in range(k): x=random.uniform(-1.6,1.6); ball('c',(x*s,random.uniform(-.4,.4)*s,(random.uniform(0,.35)*(1.6-abs(x)))*s),((.55-.14*abs(x)+random.random()*.18)*s,)*3,cm,e,24)
    return e
CL=[cloud((-7.5,8,-3),1.8),cloud((7.5,9,-3.2),2.0),cloud((0,9,-4.0),2.6,14),cloud((-8,16,1.6),2),cloud((9,17,2.4),2.2),cloud((0,19,-1),3.2,14),cloud((-3.2,2.2,-3.4),1.2),cloud((3.6,2.4,-3.7),1.3)]
# star stones path + stars + moon
gs=mat('gs',(1,.8,.35),.3,em=(1,.62,.18),es=5)
path=[Vector((-5.2,5.5,-.1)),Vector((-1.5,5.2,-1.0)),Vector((2.0,5.4,-.7)),Vector((5.0,6.2,.8)),Vector((3.0,9.0,1.3)),Vector((.6,9.6,1.6)),Vector((-2.6,11.0,2.6)),Vector((.5,12.6,2.6)),Vector((3.6,12.6,3.2))]
for i in range(len(path)-1):
    for k in range(1,7): p=path[i].lerp(path[i+1],k/7)+Vector((0,0,-.35*math.sin(k/7*math.pi))); ball('gs',p,(.085,.085,.05),gs,None,12)
sm=[mat('s%d'%i,(1,1,1),.5,em=c,es=e) for i,(c,e) in enumerate((((1,1,1),14),((.6,.8,1),16),((1,.8,.6),14)))]
for i in range(260):
    x=random.uniform(-26,26); z=random.uniform(-9,27); s=random.choice((.035,.05,.05,.075,.11)); ball('st',(x,random.uniform(30,34),z),(s,)*3,sm[i%3],None,8)
mm=mat('moon',(1,.93,.78),.8,em=(1,.84,.62),es=2.6); ball('moon',(7.0,29,14.5),(3.1,)*3,mm,None,64); lamp((6,25,13),(1,.85,.65),900,s=3)
# sky gradient
S.world=bpy.data.worlds.new('w'); t=S.world.node_tree; bg=t.nodes['Background']; tc=t.nodes.new('ShaderNodeTexCoord'); se=t.nodes.new('ShaderNodeSeparateXYZ'); rp=t.nodes.new('ShaderNodeValToRGB'); t.links.new(tc.outputs['Generated'],se.inputs[0]); t.links.new(se.outputs['Z'],rp.inputs[0]); t.links.new(rp.outputs[0],bg.inputs[0]); E=rp.color_ramp.elements
E[0].position=0; E[0].color=(.50,.13,.40,1); E[1].position=.62; E[1].color=(.018,.02,.13,1); m=E.new(.22); m.color=(.16,.08,.40,1); bg.inputs[1].default_value=.42
sun=bpy.data.lights.new('sun','SUN'); sun.energy=.9; sun.color=(.72,.78,1); sun.angle=.15; so=link(bpy.data.objects.new('sun',sun)); so.rotation_euler=(.9,-.35,-.5)
# ---- animation
def ease(a,b,f0,f1,f): u=max(0,min(1,(f-f0)/(f1-f0))); u=u*u*(3-2*u); return a+(b-a)*u
def key(o,p,f): o.keyframe_insert(p,frame=f)
P=[(1,(5.5,15,5.2)),(36,(-3.2,9.5,3.6)),(66,(2.6,4.6,1.6)),(92,(.4,.4,.05)),(104,(0,0,0)),(206,(0,0,0)),(232,(.5,2.2,1.0)),(264,(1.2,5.5,2.6))]
def pos(f):
    for (a,p),(b,q) in zip(P,P[1:]):
        if a<=f<=b:
            i=P.index((a,p)); p0=Vector(P[i-1][1]) if i else Vector(p); p3=Vector(P[i+2][1]) if i+2<len(P) else Vector(q); p,q=Vector(p),Vector(q); u=(f-a)/(b-a)
            if a in(104,): return p
            return .5*((2*p)+(q-p0)*u+(2*p0-5*p+4*q-p3)*u*u+(3*p-p0-3*q+p3)*u**3)
    return Vector(P[-1][1])
BL=[112,150,176,199]; HP='head eye1'
ob=bpy.data.objects; H=ob['head']; wv=lambda f:max(0,min(1,(f-112)/10))*max(0,min(1,(152-f)/10)); pt=lambda f:max(0,min(1,(f-158)/10))*max(0,min(1,(212-f)/12))
for f in range(1,N+1):
    p=pos(f); v=(pos(min(N,f+1))-pos(max(1,f-1)))/2; sp=v.length; fly=min(1,sp/.09); hov=1-fly; tt=f/FPS
    R.location=p+Vector((0,0,.10*math.sin(tt*3.6)*(.4+.6*hov))); yaw=math.atan2(v.x,-v.y) if sp>.02 else 0

    target=yaw*fly*.85; R['y']=R.get('y',target)+(target-R.get('y',target))*.22; bank=-v.x*1.6*fly
    R.rotation_euler=(-.55*fly*(1 if v.y<0 else -.4),bank,R['y']); key(R,'location',f); key(R,'rotation_euler',f)
    H.rotation_euler=(.42*fly*(1 if v.y<0 else 0)+.05*math.sin(tt*2.3)*hov-.05*wv(f),.16*math.sin(tt*3.1)*wv(f)+.10*pt(f),.10*math.sin(tt*1.4)*hov-.42*pt(f)); key(H,'rotation_euler',f)
    fl=math.sin(tt*math.tau*(3.1))
    for s in(-1,1):
        w=ob['wing%d'%s]; w.rotation_euler=(0,-s*(.10+.62*fl*(.55+.45*fly)),s*.25); key(w,'rotation_euler',f)
        a=ob['arm%d'%s]; up=(wv(f)*(1.75+.42*math.sin(tt*math.tau*2.4)) if s==1 else 0)+(pt(f)*1.05 if s==-1 else 0)
        a.rotation_euler=(-.7*fly,-s*(up+.12*math.sin(tt*3.6+s)+.35*fly),s*.35*pt(f)); key(a,'rotation_euler',f)
        l=ob['leg%d'%s]; l.rotation_euler=(.75*fly+.16*math.sin(tt*4+s*1.2),0,0); key(l,'rotation_euler',f)
        e=ob['ear%d'%s]; e.rotation_euler=(0,-s*(.16*math.sin(tt*3.6-.6)+.22*fly),s*(.35*fly)); key(e,'rotation_euler',f)
        bl=max([max(0,1-abs(f-b)/3.2) for b in BL]); L=ob['lid%d'%s]; L.rotation_euler=(math.radians(-62+ (96*min(1,bl*1.25))),0,0); key(L,'rotation_euler',f)
        g=ob['gaze%d'%s]; g.rotation_euler=(.07+.04*math.sin(tt*1.3)-.10*pt(f),0,-.30*pt(f)+.05*math.sin(tt*.9)); key(g,'rotation_euler',f)
    talk=max(0,min(1,(f-108)/6))*max(0,min(1,(210-f)/8)); M=ob['mouth']; o_=.42+.58*(.5+.5*math.sin(tt*17)*math.sin(tt*5.3+1))*talk+.35*fly; M.scale=(1+.10*math.sin(tt*6)*talk,1,max(.28,min(1.15,o_))); key(M,'scale',f)
    for i,t_ in enumerate(T): t_.rotation_euler=(.10+.05*math.sin(tt*3.2-i*.5)-.05*fly,0,(.30 if i<4 else .12)*hov+.20*math.sin(tt*2.6-i*.6)*(.6+.4*fly)); key(t_,'rotation_euler',f)
    ob['star'].rotation_euler=(0,tt*1.5,0); key(ob['star'],'rotation_euler',f)
# sparkle trail
spk=mat('spk',(1,.9,.6),.3,em=(1,.70,.28),es=14)
for f in range(4,N,2):
    if 108<f<206 and f%8: continue
    for k in range(2):
        q=pos(f)+Vector((random.uniform(-.35,.35),random.uniform(-.1,.6)+.5,random.uniform(-.7,.1))); s=random.uniform(.022,.055); o=ball('spk',q,(1,1,1),spk,None,8); o.scale=(0,0,0); key(o,'scale',f); o.scale=(s,s,s); key(o,'scale',f+3); o.scale=(0,0,0); key(o,'scale',f+3+random.randint(16,40)); key(o,'location',f); o.location=q+Vector((0,0,-random.uniform(.2,.7))); key(o,'location',f+40)
# islands float and wake
for i,o in enumerate(ISL):
    z=o.location.z
    for f in range(1,N+1,12): o.location.z=z+.13*math.sin(f/FPS*1.1+i*1.7); key(o,'location',f)
for m,e,on in wake:
    if isinstance(m,bpy.types.Material): i=m.node_tree.nodes['Principled BSDF'].inputs['Emission Strength']; f=lambda v,fr:(setattr(i,'default_value',v),i.keyframe_insert('default_value',frame=fr))
    else: d=m.data; f=lambda v,fr:(setattr(d,'energy',v),d.keyframe_insert('energy',frame=fr))
    f(e*.10,1); f(e*.10,on); f(e*1.9,on+7); f(e,on+20)
for i,c in enumerate(CL): c.location.x-=.5; key(c,'location',1); c.location.x+=1.0*(1 if i%2 else -1)+.5; key(c,'location',N)
# lights that follow the star
def area(loc,e,s,c,t): d=bpy.data.lights.new('a','AREA'); d.energy=e; d.size=s; d.color=c; o=link(bpy.data.objects.new('a',d)); o.location=loc; o.rotation_euler=aimq(loc,t); return o
area((-3.4,-4.2,4.4),300,2.6,(1,.86,.74),(0,0,.7)); area((4.4,-3.0,1.2),110,3,(.55,.7,1),(0,0,.7)); area((2.6,3.2,3.6),420,1.6,(.9,.55,1),(0,0,.8)); area((-3.4,2.8,1.0),260,1.6,(.25,.85,1),(0,0,.8))
C=link(bpy.data.objects.new('cam',bpy.data.cameras.new('cam'))); S.camera=C; C.data.dof.use_dof=True; C.data.dof.aperture_fstop=.9; C.data.lens=34; C.data.sensor_fit='HORIZONTAL'; C.data.sensor_width=24
for f in range(1,N+1):
    c=Vector((ease(2.4,.0,1,96,f)+ease(0,.9,206,264,f),ease(-13.5,-5.2,1,104,f)+ease(0,1.1,112,150,f)*-0.0+ease(0,-5.6,204,264,f),ease(5.4,1.15,1,100,f)+ease(0,2.6,204,264,f)))
    a=Vector((ease(.6,0,1,100,f)+ease(0,.25,204,264,f),ease(9,0,1,100,f)+ease(0,7,204,264,f),ease(1.1,.92,1,100,f)+ease(0,.5,204,264,f))); C.location=c; C.rotation_euler=aimq(c,a); key(C,'location',f); key(C,'rotation_euler',f)
    C.data.dof.focus_distance=max(3,(pos(f)-c).length-.8); C.data.dof.keyframe_insert('focus_distance',frame=f)
r=S.render; r.engine='CYCLES'; r.fps=FPS; S.frame_start,S.frame_end=1,N; cy=S.cycles; cy.use_denoising=True; cy.denoiser='OPENIMAGEDENOISE'; cy.max_bounces=6; cy.transparent_max_bounces=6; cy.caustics_reflective=cy.caustics_refractive=False; cy.sample_clamp_indirect=4; cy.use_adaptive_sampling=True; cy.adaptive_threshold=.03
S.view_settings.view_transform='AgX'; S.view_settings.look='AgX - Medium High Contrast'; S.view_settings.exposure=.45; r.use_motion_blur=False; r.image_settings.file_format='PNG'
W,Hh,sm_=[int(x) for x in os.environ.get('RES','360,640,20').split(',')]; r.resolution_x,r.resolution_y=W,Hh; cy.samples=sm_
if os.environ.get('SAVE'): bpy.ops.wm.save_as_mainfile(filepath=os.environ['SAVE'],compress=True)
if os.environ.get('GPU'):
    pr=bpy.context.preferences.addons['cycles'].preferences
    for ty in('OPTIX','CUDA'):
        try: pr.compute_device_type=ty; pr.get_devices(); ok=[d for d in pr.devices if d.type==ty]
        except Exception as e: ok=[]; print(e)
        if ok: 
            for d in pr.devices: d.use=d.type==ty
            cy.device='GPU'; print('GPU',ty,[d.name for d in ok],flush=True); break
    r.use_persistent_data=False
for f in eval(os.environ.get('F','[130]')):
    p=os.environ.get('O','/tmp/fr')+'/%04d.png'%f
    if os.path.exists(p): continue
    S.frame_set(f); r.filepath=p; bpy.ops.render.render(write_still=True); print('DONE',f,flush=True)
