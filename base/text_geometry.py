"""Retained font input with guarded Curve / Planar / Solid output rebuilds."""
import bpy,bmesh,json,hashlib,math
from pathlib import Path
from bpy.app.handlers import persistent
BUSY=False
DEFAULT=dict(body='3D Text',font='Arial',font_size=10.,bold=False,italic=False,align='LEFT',single=True,width=200.,auto=True,
 method='FIT',ratio=10.,fit_size=4.,character=0.,line=0.,contour=3,holes=3,create_holes=True,filter=True,min_angle=178.,max_angle=5.,offset=0.,
 tessellation='NGON',length=.5,backward=False,subdivisions=1,front=True,back=True,tube=True,bevel=0.,bevel_steps=2,update_transforms=True)
import windows_fonts

def params(obj):return dict(obj['openxsi_text_params'])
def source(obj):return obj.get('openxsi_text_source')

def signature(obj):
 d=obj.data
 if obj.type=='MESH':
  value=([tuple(v.co) for v in d.vertices],[(tuple(p.vertices),p.material_index,p.use_smooth) for p in d.polygons],[(a.name,a.domain,a.data_type) for a in d.attributes],[[tuple(v.uv) for v in a.data] for a in d.uv_layers])
 else:value=[(s.type,s.use_cyclic_u,[(tuple(p.co),tuple(p.handle_left),tuple(p.handle_right)) for p in s.bezier_points], [tuple(p.co) for p in s.points]) for s in d.splines]
 return hashlib.sha256(repr(value).encode()).hexdigest()

def editable(obj):
 return bool(obj and source(obj) and obj.mode=='OBJECT' and not obj.get('openxsi_text_frozen') and not obj.data.shape_keys and not obj.vertex_groups and signature(obj)==obj.get('openxsi_text_signature'))

def font(p):
 path=windows_fonts.resolve(p['font'],p['bold'],p['italic'])
 if path is None:
  # Preserve legacy default scenes; missing explicitly selected fonts are errors.
  if p['font']=='Arial':return bpy.data.fonts.get('Bfont')
  raise ValueError('Font is not installed: '+p['font'])
 try:return bpy.data.fonts.load(str(path),check_existing=True)
 except RuntimeError as error:raise ValueError('Font cannot be used for outline text: '+p['font']) from error


def configure(src,p,c):
 d=src.data;d.body=p['body'].replace('\n',' ') if p['single'] else p['body'];d.font=font(p);d.size=max(.001,p['font_size']/max(.001,p['ratio'])) if p['method']=='RATIO' else 1.
 d.align_x=p['align'];d.space_character=max(.01,1+p['character']);d.space_line=max(.01,1+p['line']);d.resolution_u=max(1,int(p['contour']));d.fill_mode='BOTH';d.extrude=0.;d.bevel_depth=0.
 d.text_boxes[0].width=0. if p['single'] else max(.01,p['width']/max(1.,p['font_size'])*d.size)
 c.view_layer.update()
 if p['method']=='FIT' and d.body.strip():
  ev=src.evaluated_get(c.evaluated_depsgraph_get());height=max(v[1] for v in ev.bound_box)-min(v[1] for v in ev.bound_box)
  if height>1e-8:d.size=p['fit_size']/height
  d.text_boxes[0].width=0. if p['single'] else max(.01,p['width']/max(1.,p['font_size'])*d.size)
 c.view_layer.update()

def convert_input(c,src,p,style):
 """Temporary conversion is isolated; retained input remains a FONT datablock."""
 selected=list(c.selected_objects);active=c.view_layer.objects.active;tmp=src.copy();tmp.data=src.data.copy();c.scene.collection.objects.link(tmp);tmp.hide_set(False);tmp.hide_viewport=False
 try:
  for o in c.selected_objects:o.select_set(False)
  tmp.select_set(True);c.view_layer.objects.active=tmp
  bpy.ops.object.convert(target='CURVE');tmp=c.view_layer.objects.active;d=tmp.data;d.dimensions='2D';d.resolution_u=max(1,int(p['contour']))
  # Font contour winding separates hole loops; sample hole loops independently.
  areas=[]
  for s in d.splines:
   pts=[v.co for v in s.bezier_points] if s.type=='BEZIER' else [v.co for v in s.points]
   area=sum(a.x*b.y-b.x*a.y for a,b in zip(pts,pts[1:]+pts[:1])) if pts else 0.;areas.append(area)
  outer=max(areas,key=abs,default=0.)
  for s,area in zip(list(d.splines),areas):
   hole=area*outer<0
   if hole and not p['create_holes']:d.splines.remove(s);continue
   s.resolution_u=max(1,int(p['holes'] if hole else p['contour']))
  length=p['length'] if style!='CURVE' else 0.;d.extrude=max(0.,length)/2;d.offset=p['offset'];d.bevel_depth=max(0.,p['bevel']) if style!='CURVE' else 0.;d.bevel_resolution=max(0,int(p['bevel_steps']))
  d.fill_mode='NONE' if style=='CURVE' else 'BOTH' if p['front'] and p['back'] else 'FRONT' if p['front'] else 'BACK' if p['back'] else 'NONE'
  if style=='CURVE':d.extrude=0.;d.bevel_depth=0.;return d.copy()
  bpy.ops.object.convert(target='MESH');tmp=c.view_layer.objects.active;mesh=tmp.data.copy();bm=bmesh.new();bm.from_mesh(mesh);bm.normal_update()
  # Shift symmetric Blender extrusion to a one-direction native-style extent.
  shift=(-1 if p['backward'] else 1)*length/2
  for v in bm.verts:v.co.z+=shift
  if not p['tube']:bmesh.ops.delete(bm,geom=[f for f in bm.faces if abs(f.normal.z)<1e-6],context='FACES')
  if p['filter']:bmesh.ops.dissolve_limit(bm,angle_limit=math.radians(max(.001,180-p['min_angle'])),use_dissolve_boundaries=False,verts=list(bm.verts),edges=list(bm.edges))
  if p['tessellation']=='TRIANGLES':bmesh.ops.triangulate(bm,faces=list(bm.faces))
  if style!='CURVE' and p['subdivisions']>1:
   vertical=[e for e in bm.edges if abs((e.verts[1].co-e.verts[0].co).normalized().z)>.999]
   if vertical:bmesh.ops.subdivide_edges(bm,edges=vertical,cuts=min(31,int(p['subdivisions'])-1),use_grid_fill=True)
  bm.to_mesh(mesh);bm.free();mesh.update();return mesh
 finally:
  data=tmp.data;bpy.data.objects.remove(tmp,do_unlink=True)
  if data.users==0:(bpy.data.meshes if isinstance(data,bpy.types.Mesh) else bpy.data.curves).remove(data)
  for o in selected:
   if o.name in c.view_layer.objects and not o.hide_get():o.select_set(True)
  c.view_layer.objects.active=active

def fit_resize(obj,p):
 """Fit changes scale the planar outlines; fixed depth stays unchanged.

 Filtering can change topology with font tessellation; it needs conversion.
 Offset/bevel need fresh conversion because their dimensions are independent
 of font height. Keep that route explicit rather than scaling their widths.
 """
 old=params(obj)
 if old.get('method')!='FIT' or {k for k in p if p[k]!=old.get(k)}!={'fit_size'} or not p['body'].strip() or p['offset'] or obj['openxsi_text_style']!='CURVE' and (p['bevel'] or p['filter']):return False
 factor=p['fit_size']/old['fit_size'];src=source(obj);src.data.size*=factor
 if src.data.text_boxes[0].width:src.data.text_boxes[0].width*=factor
 if obj.type=='MESH':
  for v in obj.data.vertices:v.co.x*=factor;v.co.y*=factor
  obj.data.update()
 else:
  for spline in obj.data.splines:
   positions=[(point,point.co.copy(),point.handle_left.copy(),point.handle_right.copy()) for point in spline.bezier_points]
   for point,co,left,right in positions:
    for v in [co,left,right]:v.x*=factor;v.y*=factor
    point.co=co;point.handle_left=left;point.handle_right=right
   for point in spline.points:point.co.x*=factor;point.co.y*=factor
 obj['openxsi_text_params']=p;obj['openxsi_text_signature']=signature(obj)
 return True


def rebuild(obj,p=None,c=None,force=False):
 global BUSY
 c=c or bpy.context
 if not force and not editable(obj):raise ValueError('Keep authored geometry, UVs, shapes and clusters: freeze or use a new text object')
 src=source(obj)
 if not src:raise ValueError('Text input has been deleted')
 p=dict(p or params(obj))
 for key,value in DEFAULT.items():
  if key not in p:p[key]=value
  if isinstance(value,float):
   p[key]=float(p[key])
   if not math.isfinite(p[key]):raise ValueError('Text parameters must be finite')
 for key in ['fit_size','ratio','font_size','width']:
  if p[key]<=0:raise ValueError(key+' must be positive')
 for key in ['length','bevel']:
  if p[key]<0:raise ValueError(key+' must not be negative')
 if p['method'] not in {'FIT','RATIO'} or p['tessellation'] not in {'NGON','TRIANGLES'}:raise ValueError('Unknown text conversion method')
 previous=BUSY;BUSY=True
 try:
  if fit_resize(obj,p):return obj
  configure(src,p,c);new=convert_input(c,src,p,obj['openxsi_text_style']);old=obj.data
  new.materials.clear()
  for mat in old.materials:new.materials.append(mat)
  obj.data=new;obj['openxsi_text_last_body']=src.data.body;obj['openxsi_text_last_matrix']=[v for row in src.matrix_world for v in row];obj['openxsi_text_params']=p;obj['openxsi_text_signature']=signature(obj)
  if old.users==0:(bpy.data.meshes if isinstance(old,bpy.types.Mesh) else bpy.data.curves).remove(old)
 finally:BUSY=previous
 for w in c.window_manager.windows:
  for a in w.screen.areas:a.tag_redraw()
 return obj

def create(c,style,body='3D Text'):
 from coordinates import C
 d=bpy.data.curves.new('Text Input','FONT');src=bpy.data.objects.new('Text_Input',d);c.scene.collection.objects.link(src);src.matrix_world=C.to_4x4();src.location=c.scene.cursor.location;src.hide_render=True
 data=bpy.data.curves.new('Text Curves','CURVE') if style=='CURVE' else bpy.data.meshes.new('Text Mesh');obj=bpy.data.objects.new('crvlist' if style=='CURVE' else 'polymsh',data);c.scene.collection.objects.link(obj);obj.matrix_world=src.matrix_world.copy()
 obj['openxsi_text_source']=src;obj['openxsi_text_style']=style;p=dict(DEFAULT);p['body']=body
 if style=='PLANAR':p['length']=0.
 obj['openxsi_text_params']=p
 try:rebuild(obj,p,c,True)
 except Exception:
  bpy.data.objects.remove(obj,do_unlink=True);bpy.data.objects.remove(src,do_unlink=True);raise
 src.hide_set(True)
 for o in c.selected_objects:o.select_set(False)
 obj.select_set(True);c.view_layer.objects.active=obj;return obj

def polygon_clusters(obj,depth=False):
 if obj.type!='MESH':raise ValueError('Polygon clusters need a mesh output')
 import uuid
 bm=bmesh.new();bm.from_mesh(obj.data);remaining=set(bm.verts);groups=[]
 while remaining:
  pending=[remaining.pop()];group=set(pending)
  while pending:
   for e in pending.pop().link_edges:
    for v in e.verts:
     if v in remaining:remaining.remove(v);group.add(v);pending.append(v)
  groups.append(group)
 if depth:
  levels=sorted({round(f.calc_center_median().z,5) for f in bm.faces});face_groups=[{f for f in bm.faces if round(f.calc_center_median().z,5)==z} for z in levels]
 else:face_groups=[{f for f in bm.faces if all(v in g for v in f.verts)} for g in groups]
 items=[]
 for i,g in enumerate(face_groups):
  key='openxsi_cluster_'+uuid.uuid4().hex;layer=bm.faces.layers.int.new(key)
  for f in bm.faces:f[layer]=int(f in g)
  items.append(dict(name=('Text Depth ' if depth else 'Text Island ')+str(i+1),domain='FACE',attribute=key))
 bm.to_mesh(obj.data);bm.free();obj.data['openxsi_clusters']=json.dumps(items);obj['openxsi_text_frozen']=True

@persistent
def animated(scene,*_):
 if BUSY:return
 for obj in list(scene.objects):
  if obj.get('openxsi_text_params') and obj.animation_data and editable(obj):
   try:
    p=params(obj)
    for f in __import__('sphere_window').curves(obj):
     prefix='["openxsi_text_params"]["'
     if f.data_path.startswith(prefix):
      key=f.data_path[len(prefix):-2]
      if key in DEFAULT and isinstance(DEFAULT[key],(int,float)) and not isinstance(DEFAULT[key],bool):p[key]=f.evaluate(scene.frame_current+scene.frame_subframe)
    rebuild(obj,p,c=bpy.context)
   except (ValueError,RuntimeError):pass

@persistent
def sync(scene,*_):
 global BUSY
 if BUSY:return
 from mathutils import Matrix
 for o in list(scene.objects):
  if not o.get('openxsi_text_params') or not source(o) or o.get('openxsi_text_frozen'):continue
  src=source(o);p=params(o);now=[v for row in src.matrix_world for v in row];old=o.get('openxsi_text_last_matrix')
  if old is not None and any(abs(a-b)>1e-6 for a,b in zip(now,old)):
   BUSY=True
   try:
    if p['update_transforms']:o.matrix_world=src.matrix_world@Matrix([list(old)[i:i+4] for i in range(0,16,4)]).inverted_safe()@o.matrix_world
    o['openxsi_text_last_matrix']=now
   finally:BUSY=False
  if src.mode=='OBJECT' and src.data.body!=o.get('openxsi_text_last_body') and editable(o):
   try:p['body']=src.data.body;rebuild(o,p,c=bpy.context)
   except (ValueError,RuntimeError):pass

def explode(c,obj):
 if obj.type!='MESH' or not editable(obj):raise ValueError('Explode needs an unchanged text mesh')
 for o in c.selected_objects:o.select_set(False)
 obj.select_set(True);c.view_layer.objects.active=obj;before=set(bpy.data.objects)
 bpy.ops.object.mode_set(mode='EDIT');bpy.ops.mesh.select_all(action='SELECT');bpy.ops.mesh.separate(type='LOOSE');bpy.ops.object.mode_set(mode='OBJECT')
 for o in set(bpy.data.objects)-before|{obj}:o['openxsi_text_frozen']=True

def register():
 bpy.app.handlers.frame_change_post.append(animated);bpy.app.handlers.depsgraph_update_post.append(sync)
def unregister():
 if animated in bpy.app.handlers.frame_change_post:bpy.app.handlers.frame_change_post.remove(animated)
 if sync in bpy.app.handlers.depsgraph_update_post:bpy.app.handlers.depsgraph_update_post.remove(sync)
