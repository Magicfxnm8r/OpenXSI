"""Material Manager shelf with a real pinned Shader Editor, in its own window.
Native layout reference: supplied screenshot + installed TheMaterialManager guide.
"""
import bpy,blf,math,re,gpu,time
from gpu_extras.batch import batch_for_shader
from types import SimpleNamespace
STATES={};PENDING=set();HANDLE=None;NODE_HANDLE=None;KEYS=[];PREVIEWS={};PREVIEW_QUEUE={};REQUESTED=set()

def users(scene,mat):
 return [o for o in scene.objects if getattr(o.data,'materials',None) is not None and any(s.material==mat for s in o.material_slots)]
CLUSTER_SELECTION = None
CLUSTER_VIEW_LAYER = None

def usage_rows(scene, material):
 for obj in scene.objects:
  if not getattr(obj.data, 'materials', None):
   continue
  assignments = {}
  for index, slot in enumerate(obj.material_slots):
   assigned = slot.material
   if not assigned:
    continue
   binding = assigned.get('openxsi_native_texture_binding', '')
   source = assigned.get('openxsi_import_source_material')
   # Old conversions retained the source datablock and named the local copy
   # after the source and object. Require the imported binding as evidence.
   legacy_name = material.name + ' [' + obj.name + ']'
   legacy_copy = (source is None and binding.startswith(obj.name + '.') and
                  re.fullmatch(re.escape(legacy_name) + r'(?:\.\d{3,})?', assigned.name))
   if assigned == material or source == material.name or legacy_copy:
    assignments.setdefault(assigned, set()).add(index)
  used_slots = {p.material_index for p in obj.data.polygons} if assignments and obj.type == 'MESH' else set()
  for assigned, slots in assignments.items():
   binding = assigned.get('openxsi_native_texture_binding', '')
   native = binding.split('.polymsh.cls.', 1)
   cluster = native[1].rsplit('.', 1)[0] if len(native) == 2 and native[0] == obj.name else ''
   if slots & used_slots and (cluster or used_slots - slots) and not binding.startswith(obj.name + '.branchcurrent.'):
    yield obj, obj.name + '.' + (cluster or 'Polygon'), assigned
   elif assigned == material:
    yield obj, obj.name, None
   elif obj.type != 'MESH' or slots & used_slots:
    yield obj, obj.name, None

def select_usage(context, obj, material):
 global CLUSTER_SELECTION, CLUSTER_VIEW_LAYER
 if not obj.visible_get(view_layer=context.view_layer):
  return
 for old in context.selected_objects:
  old.select_set(False)
 obj.select_set(True)
 context.view_layer.objects.active = obj
 CLUSTER_SELECTION = (context.scene, obj, material) if material else None
 CLUSTER_VIEW_LAYER = context.view_layer if material else None
 for window in context.window_manager.windows:
  if window.scene == context.scene:
   for area in window.screen.areas:
    area.tag_redraw()

def clear_cluster_selection(context):
 global CLUSTER_SELECTION, CLUSTER_VIEW_LAYER
 if CLUSTER_SELECTION is None:
  return
 scene = CLUSTER_SELECTION[0]
 CLUSTER_SELECTION = CLUSTER_VIEW_LAYER = None
 for window in context.window_manager.windows:
  if window.scene == scene:
   for area in window.screen.areas:
    area.tag_redraw()

def cluster_triangles(evaluated, material):
 mesh = evaluated.data
 slots = {i for i, slot in enumerate(evaluated.material_slots)
          if slot.material and slot.material.original == material.original}
 mesh.calc_loop_triangles()
 return [tuple(evaluated.matrix_world @ mesh.vertices[i].co for i in tri.vertices)
         for tri in mesh.loop_triangles if mesh.polygons[tri.polygon_index].material_index in slots]

def imported_clusters(obj):
 if obj.type != 'MESH':
  return
 used_slots = {p.material_index for p in obj.data.polygons}
 seen = set()
 for i, slot in enumerate(obj.material_slots):
  material = slot.material
  if i not in used_slots or not material or material in seen:
   continue
  binding = material.get('openxsi_native_texture_binding', '')
  prefix = obj.name + '.polymsh.cls.'
  if binding.startswith(prefix) and '.' in binding[len(prefix):]:
   seen.add(material)
   yield binding[len(prefix):].rsplit('.', 1)[0], material

def cluster_opacity(shading):
 return .14 if shading.type == 'WIREFRAME' else .22

def draw_cluster(context):
 if not CLUSTER_SELECTION:
  return
 scene, obj, material = CLUSTER_SELECTION
 try:
  if context.scene != scene or not obj.visible_get(view_layer=context.view_layer, viewport=context.space_data):
   return
  if CLUSTER_VIEW_LAYER.objects.active != obj or not obj.select_get(view_layer=CLUSTER_VIEW_LAYER):
   clear_cluster_selection(context)
   return
  triangles = cluster_triangles(obj.evaluated_get(context.evaluated_depsgraph_get()), material)
 except ReferenceError:
  return
 from bpy_extras.view3d_utils import location_3d_to_region_2d
 view = context.space_data.region_3d
 vertices = []
 for triangle in triangles:
  points = tuple(location_3d_to_region_2d(context.region, view, co) for co in triangle)
  if all(point is not None for point in points):
   vertices.extend(points)
 if not vertices:
  return
 opacity = cluster_opacity(context.space_data.shading)
 shader = gpu.shader.from_builtin('UNIFORM_COLOR')
 blend = gpu.state.blend_get()
 try:
  gpu.state.blend_set('ALPHA')
  shader.bind()
  shader.uniform_float('color', (1, 1, 1, opacity))
  batch_for_shader(shader, 'TRIS', {'pos': vertices}).draw(shader)
 finally:
  gpu.state.blend_set(blend)

def _inferred_scene_library(scene=None):
 sc = scene or getattr(bpy.context, 'scene', None)
 if sc and sc.get('openxsi_primary_material_library'):
  return str(sc['openxsi_primary_material_library'])
 for m in bpy.data.materials:
  ln = m.get('openxsi_library_name')
  if ln and ln != 'DefaultLib':
   return str(ln)
 return ''

def library_key(material):
 if material is None:
  return ''
 ln = material.get('openxsi_library_name')
 if ln:
  return str(ln)
 sg = material.get('openxsi_source_shader_graph', '')
 if sg and 'Sources.Materials.' in sg:
  m = re.search(r'Sources\.Materials\.([^."\\/\s]+)\.', sg)
  if m:
   return m.group(1)
 if material.library:
  return material.library.filepath
 return _inferred_scene_library()

def shelf_materials(scene):
 local_copies = set()
 replaced = set()
 for obj in scene.objects:
  for slot in obj.material_slots:
   assigned = slot.material
   if not assigned or assigned.library:
    continue
   binding = assigned.get('openxsi_native_texture_binding', '')
   source = assigned.get('openxsi_import_source_material', '')
   if not source and binding.startswith(obj.name + '.'):
    match = re.fullmatch(r'(.+) \[' + re.escape(obj.name) + r'\](?:\.\d{3,})?', assigned.name)
    source = match[1] if match else ''
   original = bpy.data.materials.get(source)
   if not original or original == assigned or original.library:
    continue
   # Never hide a Redshift-converted material behind an unconverted FBX stub!
   if assigned.get('openxsi_redshift_conversion') and not original.get('openxsi_redshift_conversion'):
    replaced.add(original)
    continue
   local_copies.add(assigned)
   native_name = binding.rsplit('.', 1)[-1]
   orphan = bpy.data.materials.get(native_name)
   if (orphan and not orphan.library and not orphan.users and
       re.fullmatch(re.escape(native_name) + r'\.\d{3,}', original.name)):
    replaced.add(orphan)
 return [m for m in bpy.data.materials if m not in local_copies and m not in replaced and not m.get('openxsi_internal_material') and not m.name.startswith('Fabric Shaver | ')]


def consolidate_imported_materials(scene):
 """Merge duplicate [Model:Object] Redshift material copies back onto clean shared Softimage materials."""
 by_base = {}
 for obj in scene.objects:
  if obj.type != 'MESH':
   continue
  for idx, slot in enumerate(obj.material_slots):
   mat = slot.material
   if not mat or not (mat.get('openxsi_redshift_conversion') or mat.get('openxsi_native_texture_binding')):
    continue
   m = re.fullmatch(r'(.+) \[.+\](?:\.\d{3,})?', mat.name)
   if not m:
    continue
   base_name = m.group(1)
   by_base.setdefault(base_name, []).append((obj, idx, mat))
 merged = 0
 for base_name, entries in by_base.items():
  # Group by identical source shader surface signature so truly different shaders stay separate.
  groups = {}
  for obj, idx, mat in entries:
   raw = mat.get('openxsi_source_shader_graph', '')
   sig = ''
   if raw:
    try:
     g = __import__('json').loads(raw)
     root = g['nodes'][g['root']]
     surf = g['nodes'].get(root.get('links', {}).get('surface', ''), {})
     clips = sorted(
      (n.get('parameters', {}).get('SourceFileName', '').rsplit('\\', 1)[-1].lower())
      for n in g['nodes'].values() if n.get('progid') == 'ImageClip'
     )
     sparams = {k: v for k, v in (surf.get('parameters') or {}).items() if k not in {'anisotropy_uvChannel', 'tspace_id', 'UV'}}
     sig = __import__('json').dumps({'p': sparams, 'c': clips}, sort_keys=True)
    except Exception:
     sig = mat.name
   groups.setdefault(sig, []).append((obj, idx, mat))
  for gi, (_, grp) in enumerate(groups.items()):
   canonical = grp[0][2]
   target_name = base_name if gi == 0 else f'{base_name}_{gi+1}'
   old_stub = bpy.data.materials.get(target_name)
   if old_stub and old_stub != canonical and not (old_stub.get('openxsi_redshift_conversion') or old_stub.get('openxsi_native_texture_binding')):
    # Replace unconverted FBX stub on both object slots and underlying mesh datablocks so canonical takes its clean Softimage name.
    for o in scene.objects:
     if o.type == 'MESH':
      for sl in o.material_slots:
       if sl.material == old_stub:
        sl.material = canonical
    for me in bpy.data.meshes:
     for mi in range(len(me.materials)):
      if me.materials[mi] == old_stub:
       me.materials[mi] = canonical
    if old_stub.users == 0:
     bpy.data.materials.remove(old_stub)
   for obj, idx, dup_mat in grp:
    if obj.material_slots[idx].material != canonical:
     obj.material_slots[idx].material = canonical
     merged += 1
    if obj.data and idx < len(obj.data.materials) and obj.data.materials[idx] != canonical:
     obj.data.materials[idx] = canonical
    if dup_mat != canonical and dup_mat.users == 0:
     bpy.data.materials.remove(dup_mat)
   if bpy.data.materials.get(target_name) is None:
    canonical.name = target_name
 return merged

MANAGER_BACKGROUND=(.695,.69,.68,1)
TRAY_BACKGROUND=(.61,.605,.595,1)
CANVAS_BACKGROUND=(.675,.67,.66,1)


def tree_uses_image(tree,image):
 pending=[tree]
 visited=set()
 while pending:
  current=pending.pop()
  if not current or current in visited:continue
  visited.add(current)
  for node in current.nodes:
   if getattr(node,'image',None)==image:return True
   if node.type=='GROUP':pending.append(node.node_tree)
 return False


def is_user_image(image):
 if image is None or image.source=='VIEWER':return False
 nm=image.name
 if nm.startswith('_OpenXSI_') or nm.endswith(' [Redshift data]') or nm in {'OpenXSI Matte Composite','Render Result','Viewer Node'}:return False
 return True


def material_has_keyword(scene,mat,kw):
 if not kw or kw=='All Keywords':return True
 if kw=='Favorites':return bool(mat.get('openxsi_favorite',False))
 if kw=='Redshift':return bool(mat.get('openxsi_redshift_conversion') or 'redshift' in mat.name.casefold())
 if not mat.use_nodes or not mat.node_tree:return False
 nodes=mat.node_tree.nodes
 if kw=='Textured':return any(n.type=='TEX_IMAGE' and n.image for n in nodes)
 if kw=='Transparent':
  for n in nodes:
   if n.type=='BSDF_PRINCIPLED':
    tw=n.inputs.get('Transmission Weight');al=n.inputs.get('Alpha')
    if (tw and (tw.is_linked or float(tw.default_value)>0.01)) or (al and (al.is_linked or float(al.default_value)<0.99)):
     return True
   elif n.type in {'BSDF_GLASS','BSDF_TRANSPARENT','BSDF_REFRACTION'}:return True
  return False
 if kw=='Emissive':
  for n in nodes:
   if n.type=='EMISSION':return True
   if n.type=='BSDF_PRINCIPLED':
    es=n.inputs.get('Emission Strength')
    if es and (es.is_linked or float(es.default_value)>0.01):return True
  return False
 return True


def materials(scene,s):
 result=[m for m in shelf_materials(scene) if s.library is None or library_key(m)==s.library]
 clip_filter=getattr(s,'clip_filter',None)
 if clip_filter:
  image=bpy.data.images.get(clip_filter)
  result=[m for m in result if image and tree_uses_image(m.node_tree,image)]
 layer_filter=getattr(s,'layer_filter','All Layers')
 if layer_filter and layer_filter!='All Layers':
  col=bpy.data.collections.get(layer_filter)
  if col is not None:
   col_mats={sl.material for o in col.all_objects for sl in getattr(o,'material_slots',()) if sl.material}
   result=[m for m in result if m in col_mats]
 kw_filter=getattr(s,'keyword_filter','All Keywords')
 if kw_filter and kw_filter!='All Keywords':
  result=[m for m in result if material_has_keyword(scene,m,kw_filter)]
 if s.search:result=[m for m in result if s.search.casefold() in m.name.casefold()]
 if s.favorite:result=[m for m in result if m.get('openxsi_favorite',False)]
 if s.filter=='Used Materials':result=[m for m in result if any(usage_rows(scene,m))]
 elif s.filter=='Unused Materials':result=[m for m in result if not any(usage_rows(scene,m))]
 elif s.filter=='Highlighted Material':result=[m for m in result if m.as_pointer() in s.selected]
 def natural(m):return [int(x) if x.isdigit() else x.casefold() for x in re.split(r'(\d+)',m.name)]
 if s.sort!='None (Creation)':result.sort(key=natural,reverse=s.sort=='Reverse Sorting Order')
 if s.sort=='Used + Alphabetical':result.sort(key=lambda m:not any(usage_rows(scene,m)))
 return result

def preview(mat,force=False):
 if mat.library:return
 import material_preview_apple as mpa
 if force:
  mpa.invalidate(mat)
 if force or mpa.get_cached_apple(mat) is None:
  try:
   mpa.render_apple_previews([mat],size=128)
  except RuntimeError:
   pass

def draw_texture(texture,x,y,width,height,scale,h):
 shader=gpu.shader.from_builtin('IMAGE')
 shader.bind();shader.uniform_sampler('image',texture)
 coords=[(x*scale,(h-y-height)*scale),((x+width)*scale,(h-y-height)*scale),((x+width)*scale,(h-y)*scale),(x*scale,(h-y)*scale)]
 batch_for_shader(shader,'TRI_FAN',{'pos':coords,'texCoord':[(0,0),(1,0),(1,1),(0,1)]}).draw(shader)

def draw_clip(image,x,y,size,scale,h):
 try:
  width,height=image.size
  if not width or not height:return False
  factor=size/max(width,height);width*=factor;height*=factor
  draw_texture(gpu.texture.from_image(image),x+(size-width)/2,y+(size-height)/2,width,height,scale,h)
  return True
 except RuntimeError:return False

def draw_preview(mat,x,y,size,scale,h):
 import material_preview_apple as mpa
 tex=mpa.get_cached_apple(mat)
 if tex is not None:
  blend=gpu.state.blend_get()
  try:
   gpu.state.blend_set('ALPHA')
   draw_texture(tex,x,y,size,size,scale,h)
  finally:gpu.state.blend_set(blend)
  return True
 return False

def active(s):return next((m for m in bpy.data.materials if m.as_pointer()==s.current),None)

VIEWPORT_GRAPHS = {}

def viewport_graph(c):
 if c.window and c.area and c.area.ui_type=='ShaderNodeTree':
  return VIEWPORT_GRAPHS.get((c.window.as_pointer(),c.area.as_pointer()))
 return None

def sync_viewport_material(s):
 space=s.bottom.spaces.active
 tree=space.edit_tree if space.shader_type=='OBJECT' and not getattr(s,'graph_cleared',False) else None
 material=next((m for m in bpy.data.materials if tree and m.node_tree==tree),None)
 key=material.as_pointer() if material else 0
 if key!=s.current:
  s.current=key
  s.graph_offsets=s.material_offsets.setdefault(key,{})
  s.graph_drag=s.graph_wire=s.last_node_click=s.graph_clip=s.node_placement=s.browser_drag=None
  s.graph_pan=(0,0)
  s.graph_zoom=1
  s.graph_pan_drag=None

def attach_viewport_graph(c,area):
 if bpy.app.background or not c.window:return
 key=(c.window.as_pointer(),area.as_pointer())
 if key in VIEWPORT_GRAPHS:return
 s=SimpleNamespace(session=object(),window=c.window,bottom=area,left=None,shelf=None,
                   tab='Render Tree',native_graph=False,current=0,graph_offsets={},material_offsets={},
                   graph_sections={'Transparency'},graph_show=False,graph_thumbnails=True,
                   graph_ports=False,graph_drag=None,graph_wire=None,hits={},menu=None,
                   searching=False,scroll_drag=None,browser_open=False,browser_query='',
                   browser_category='ALL',browser_offset=0,browser_limit=0)
 VIEWPORT_GRAPHS[key]=s
 with c.temp_override(area=area):
  bpy.ops.openxsi.material_manager_input('INVOKE_DEFAULT',viewport=True)


class ViewportGraphMode(bpy.types.Operator):
 bl_idname='openxsi.viewport_graph_mode';bl_label='Switch Render Tree Canvas'
 @classmethod
 def poll(cls,c):return viewport_graph(c) is not None
 def execute(self,c):
  s=viewport_graph(c)
  s.native_graph=not s.native_graph
  s.graph_cleared=False
  s.graph_drag=s.graph_wire=None
  c.area.tag_redraw()
  return {'FINISHED'}
SHELF_KEYS={'LEFT_ARROW','RIGHT_ARROW','UP_ARROW','DOWN_ARROW','HOME','END'}

def shelf_target(order,neighbors,current,key):
 if not order:return None
 if key=='END':return order[-1]
 if key=='HOME' or current not in order:return order[0]
 if key in {'UP_ARROW','DOWN_ARROW'}:return neighbors.get((current,key),current)
 index=order.index(current)+(1 if key=='RIGHT_ARROW' else -1)
 return order[min(len(order)-1,max(0,index))]

def reveal_offset(offset,top,height,viewport,limit):
 if top<offset:offset=top
 elif top+height>offset+viewport:offset=min(top,top+height-viewport)
 return min(limit,max(0,offset))

def selection_range(order, anchor, target):
 if anchor not in order or target not in order:
  return {target}
 start,end=sorted((order.index(anchor),order.index(target)))
 return set(order[start:end+1])

def select(s,mat,toggle=False,range_order=None):
 key=mat.as_pointer()
 if range_order is not None:
  selected=selection_range(range_order,s.selection_anchor,key)
  s.selected=s.selected|selected if toggle else selected
 elif toggle:
  if key in s.selected:s.selected.remove(key)
  else:s.selected.add(key)
 else:s.selected={key}
 if range_order is None:s.selection_anchor=key
 s.current=key;s.clip=None;preview(mat)
 clear_cluster_selection(bpy.context)
 for a in s.window.screen.areas:
  if a==s.bottom and a.type=='NODE_EDITOR':
   a.spaces.active.shader_type='OBJECT';a.spaces.active.pin=True;a.spaces.active.node_tree=mat.node_tree
  a.tag_redraw()
 if s.tab=='Render Tree':bottom(s,s.tab)

def state(c):return STATES.get(c.window.as_pointer()) if c.window else None

def assign(c,mat):
 targets=[o for o in c.selected_objects if o.type in {'MESH','CURVE','SURFACE','FONT'} and not o.library and not o.data.library]
 if not targets:raise ValueError('Select editable geometry in the scene first')
 for o in targets:
  # Assignment must not change another object sharing this mesh.
  if o.data.users>1:o.data=o.data.copy()
  if o.data.materials:o.data.materials[min(o.active_material_index,len(o.data.materials)-1)]=mat
  else:o.data.materials.append(mat)
 __import__('viewport_behavior').manage(mat)
 return targets

class Action(bpy.types.Operator):
 bl_idname='openxsi.material_manager_action';bl_label='Material';bl_options={'REGISTER','UNDO'}
 action:bpy.props.StringProperty()
 def execute(self,c):
  s=state(c)
  if not s:return {'CANCELLED'}
  mat=active(s)
  try:
   if self.action=='new':
    mat,node=__import__('phong_material').new_material();mat.use_fake_user=True;select(s,mat)
   elif self.action=='lambert':
    mat=bpy.data.materials.new('Lambert');mat.use_nodes=True;mat.use_fake_user=True
    bsdf=next((n for n in mat.node_tree.nodes if n.type=='BSDF_PRINCIPLED'),None)
    if bsdf:bsdf.inputs['Roughness'].default_value=0.95;bsdf.inputs['Specular IOR Level'].default_value=0.05
    select(s,mat)
   elif self.action=='blinn':
    mat=bpy.data.materials.new('Blinn');mat.use_nodes=True;mat.use_fake_user=True
    bsdf=next((n for n in mat.node_tree.nodes if n.type=='BSDF_PRINCIPLED'),None)
    if bsdf:bsdf.inputs['Roughness'].default_value=0.28;bsdf.inputs['Specular IOR Level'].default_value=0.6
    select(s,mat)
   elif self.action=='constant':
    mat=bpy.data.materials.new('Constant');mat.use_nodes=True;mat.use_fake_user=True;nt=mat.node_tree;nt.nodes.clear()
    out=nt.nodes.new('ShaderNodeOutputMaterial');em=nt.nodes.new('ShaderNodeEmission')
    em.inputs['Color'].default_value=(0.75,0.75,0.75,1.0);nt.links.new(em.outputs['Emission'],out.inputs['Surface'])
    select(s,mat)
   elif self.action=='principled':
    mat=bpy.data.materials.new('Principled');mat.use_nodes=True;mat.use_fake_user=True;select(s,mat)
   elif self.action.startswith('rs_'):
    kind=self.action[3:]
    labels={'arch':'Redshift_Architectural','material':'Redshift_Material','carpaint':'Redshift_CarPaint','hair':'Redshift_Hair','incand':'Redshift_Incandescent','matte':'Redshift_MatteShadow'}
    mat=bpy.data.materials.new(labels.get(kind,'Redshift_Material'));mat.use_nodes=True;mat.use_fake_user=True
    mat['openxsi_redshift_conversion']=f'native-{kind}'
    nt=mat.node_tree;bsdf=next((n for n in nt.nodes if n.type=='BSDF_PRINCIPLED'),None)
    if bsdf:
     bsdf.label=labels.get(kind,'Redshift_Material')
     if kind=='carpaint':
      bsdf.inputs['Base Color'].default_value=(0.06,0.14,0.34,1.0);bsdf.inputs['Metallic'].default_value=0.72;bsdf.inputs['Roughness'].default_value=0.22
      if 'Coat Weight' in bsdf.inputs:bsdf.inputs['Coat Weight'].default_value=1.0;bsdf.inputs['Coat Roughness'].default_value=0.04
     elif kind=='incand':
      if 'Emission Strength' in bsdf.inputs:bsdf.inputs['Emission Strength'].default_value=2.0
      if 'Emission Color' in bsdf.inputs:bsdf.inputs['Emission Color'].default_value=(1.0,0.92,0.78,1.0)
     elif kind=='arch':
      bsdf.inputs['Roughness'].default_value=0.18;bsdf.inputs['Specular IOR Level'].default_value=0.5
    select(s,mat)
   elif self.action=='preview' and mat:preview(mat,True)
   elif self.action=='help':
    __import__('openxsi_docs').open_help('material-manager',context=c)
    return {'FINISHED'}
   elif self.action=='refresh_all':
    import material_preview_apple as mpa
    mpa.clear_cache();REQUESTED.clear();PREVIEW_QUEUE.clear()
    for m in materials(c.scene,s):
     if not m.library:PREVIEW_QUEUE[m.as_pointer()]=m.name
   elif self.action=='purge_unused':
    removed=0
    for m in list(bpy.data.materials):
     if not m.library and not any(usage_rows(c.scene,m)):
      if m.as_pointer()==s.current:s.current=0
      s.selected.discard(m.as_pointer())
      m.use_fake_user=False
      bpy.data.materials.remove(m);removed+=1
    self.report({'INFO'},f'Removed {removed} unused material(s)')
   elif self.action=='duplicate' and mat:
    dup=mat.copy();dup.use_fake_user=True;select(s,dup)
   elif self.action=='assign' and mat:assign(c,mat)
   elif self.action=='select_users' and mat:
    matched=[o for o in users(c.scene,mat) if o.visible_get(view_layer=c.view_layer)]
    for o in c.selected_objects:o.select_set(False)
    for o in matched:o.select_set(True)
    if matched:c.view_layer.objects.active=matched[0]
   elif self.action=='favorite' and mat:mat['openxsi_favorite']=not mat.get('openxsi_favorite',False)
   elif self.action=='highlight':
    mats={slot.material for o in c.selected_objects for slot in o.material_slots if slot.material};s.selected={m.as_pointer() for m in mats}
    if mats:select(s,next(iter(sorted(mats,key=lambda m:m.name))),True);s.selected={m.as_pointer() for m in mats}
   elif self.action=='delete' and mat:
    if mat.library:raise ValueError('Linked material is read only')
    if any(usage_rows(c.scene,mat)):raise ValueError('Remove assignments before deleting a used material')
    mat.use_fake_user=False
    bpy.data.materials.remove(mat);s.current=0;s.selected.clear()
   elif self.action=='properties' and mat:
    obj=next(iter(users(c.scene,mat)),c.active_object)
    output=next((n for n in mat.node_tree.nodes if n.type=='OUTPUT_MATERIAL' and n.is_active_output),None) if mat.use_nodes and mat.node_tree else None
    surface=output.inputs.get('Surface') if output else None;node=surface.links[0].from_node if surface and surface.is_linked else None
    if __import__('phong_material').compatible(node):
     __import__('material_canvas').open_editor(c,obj,mat,node)
    else:
     __import__('shader_node_ppg').open_node_ppg(c,mat)
   elif self.action=='rename' and mat:bpy.ops.openxsi.material_manager_name('INVOKE_DEFAULT',value=mat.name)
  except (ValueError,RuntimeError) as error:self.report({'WARNING'},str(error));return {'CANCELLED'}
  for a in c.screen.areas:a.tag_redraw()
  return {'FINISHED'}

class Name(bpy.types.Operator):
 bl_idname='openxsi.material_manager_name';bl_label='Rename Material';bl_options={'REGISTER','UNDO'}
 value:bpy.props.StringProperty(name='Name')
 def invoke(self,c,event):
  if not bpy.app.background:
   try:
    s=state(c);m=active(s) if s else None
    if m and not m.library:
     mat_ptr=m.as_pointer()
     def _do_ren(val):
      mt=next((x for x in bpy.data.materials if x.as_pointer()==mat_ptr),None)
      if mt and not mt.library and val.strip():
       mt.name=val.strip()
       for st in STATES.values():
        try:st.left.tag_redraw();st.shelf.tag_redraw();st.bottom.tag_redraw()
        except Exception:pass
     if __import__('softimage_submenus').open_text_prompt_ppg(c,'Rename Material','Material Name',self.value or m.name,_do_ren,group_title='Rename Material',ok_label='Rename')=={'FINISHED'}:
      return {'FINISHED'}
   except Exception:pass
  return __import__('generic_ppg').open_operator_ppg(c,self,width=360)
 def draw(self,c):self.layout.prop(self,'value')
 def execute(self,c):
  s=state(c);m=active(s) if s else None
  if m and not m.library and self.value.strip():m.name=self.value.strip()
  return {'FINISHED'}

class Menu(bpy.types.Menu):
 bl_idname='OPENXSI_MT_material_manager';bl_label='Materials'
 def draw(self,c):
  for label,action in [('New Material','new'),('Duplicate','duplicate'),('Rename…','rename'),('Assign to Selected Objects','assign'),('Get Material from Selected Objects','highlight'),('Add / Remove Favorite','favorite'),('Properties','properties'),('Update Shaderball','preview'),('Delete Unused Material','delete')]:self.layout.operator(Action.bl_idname,text=label).action=action

def frame_material_graph(s):
 if s.bottom.type != 'NODE_EDITOR' or not s.bottom.spaces.active.node_tree:
  return
 from render_tree import frame_graph
 with bpy.context.temp_override(window=s.window,area=s.bottom):
  frame_graph(bpy.context,s.bottom)


def bottom(s,tab):
 s.tab=tab
 s.graph_show=False
 s.graph_wire=None
 s.graph_offsets=s.material_offsets.setdefault(s.current,{})
 s.bottom.type='NODE_EDITOR' if tab=='Render Tree' and s.native_graph else 'VIEW_3D'
 if s.bottom.type=='NODE_EDITOR':
  space=s.bottom.spaces.active;space.tree_type='ShaderNodeTree';space.shader_type='OBJECT';space.pin=True
  m=active(s)
  space.node_tree=m.node_tree if m else None
  frame_material_graph(s)
 else:
  sp=s.bottom.spaces.active;sp.show_region_toolbar=False;sp.show_region_ui=False;sp.show_region_tool_header=False;sp.show_region_header=False
 clear_cluster_selection(bpy.context)
 s.bottom.tag_redraw()

class Tab(bpy.types.Operator):
 bl_idname='openxsi.material_manager_tab';bl_label='Material View'
 tab:bpy.props.StringProperty()
 def execute(self,c):bottom(state(c),self.tab);return {'FINISHED'}

VIEWS=('Render Tree','Texture Layers','Image Clips','Who Uses?')
PREVIEW_SIZES={'List':0,'Small':44,'Medium':64,'Large':90}
OPTIONS={
 'libraries':[('Import Material Library...','append'),('Import Library by Reference...','link'),
              ('Show All Libraries',('library',None)),('Show DefaultLib (Local)',('library','')),
              ('Refresh All Shaderballs','refresh_all')],
 'create':[('Phong','new'),('Lambert','lambert'),('Blinn','blinn'),('Constant','constant'),
           ('Principled (Cycles)','principled'),
           ('Redshift Material','rs_material'),
           ('Redshift Car Paint','rs_carpaint'),('Redshift Hair','rs_hair'),
           ('Redshift Incandescent','rs_incand'),
           ('Redshift Architectural (Deprecated)','rs_arch'),
           ('Redshift Matte Shadow Catcher (Deprecated)','rs_matte')],
 'cycles_create':[('Principled BSDF (Cycles)','principled'),
                  ('Redshift Architectural','rs_arch'),('Redshift Material','rs_material'),
                  ('Redshift Car Paint','rs_carpaint'),('Redshift Hair','rs_hair'),
                  ('Redshift Incandescent','rs_incand'),('Redshift Matte Shadow Catcher','rs_matte')],
 'layout':[(label,('layout',label)) for label in PREVIEW_SIZES],
 'menu':[('Create New Material','new'),('Duplicate Material','duplicate'),('Assign to Selected Objects','assign'),
         ('Select Objects Using Material','select_users'),('Get from Selected Objects','highlight'),
         ('Add / Remove Favorite','favorite'),('Rename...','rename'),('Properties','properties'),
         ('Update Shaderball','preview'),('Delete Unused Material','delete'),('Purge All Unused Materials','purge_unused')],
 'filter':[(label,('filter',label)) for label in ('All Materials','Used Materials','Unused Materials','Highlighted Material')],
 'sort':[(label,('sort',label)) for label in ('None (Creation)','Alphabetical','Used + Alphabetical','Reverse Sorting Order')],
 'keywords':[(label,('keyword_filter',label)) for label in ('All Keywords','Redshift','Textured','Transparent','Emissive','Favorites')],
 'find':[('Find Material...','search'),('Clear Search','clear')],
}
def menu_choices(s):
 if s.menu=='library_scope':
  paths=sorted({library_key(mat) for mat in bpy.data.materials if library_key(mat)})
  return [('All Libraries',('library',None))]+[(path,('library',path)) for path in paths]
 if s.menu=='layers':
  cols=sorted({c.name for c in bpy.data.collections if c.all_objects},key=str.casefold)
  return [('All Layers',('layer_filter','All Layers'))]+[(nm,('layer_filter',nm)) for nm in cols]
 return OPTIONS[s.menu]

def scroll_metrics(start,end,offset,limit):
 span=end-start
 if span<=0 or limit<=0:return None
 thumb=min(span,max(12,span*span/(span+limit)))
 return start+(span-thumb)*offset/limit,thumb

def scroll_offset(pointer,start,end,thumb,grab,limit):
 travel=end-start-thumb
 if travel<=0:return 0
 return min(limit,max(0,(pointer-start-grab)*limit/travel))

def menu_rows(s,height):
 return max(1,min(len(menu_choices(s)),int((height-29)//23)))

def dispatch(s,key):
 if isinstance(key,tuple):
  field,value=key;setattr(s,field,value);s.offset=0
  if field in ('library','filter','sort'):s.selection_anchor=None
 elif key in {'append','link'}:
  getattr(bpy.ops.wm,key)('INVOKE_DEFAULT')
 elif key=='search':s.searching='search'
 elif key=='clear':s.search='';s.offset=0
 else:bpy.ops.openxsi.material_manager_action(action=key)

def title_window(before):
 handles=__import__('sphere_window').native_windows()-before
 if len(handles)==1:
  _,types,user,_,_=__import__('window_chrome')._api()
  user.SetWindowTextW.argtypes=[types.HWND,types.LPCWSTR]
  handle=handles.pop()
  user.SetWindowTextW(handle,'Material Manager')
  return handle

def draw_node_dock(s, width, height, box, text, button, hits, ball):
 from render_tree import NODE_CATEGORIES, matching_nodes
 split=min(106,width*.41)
 box(0,28,width,height-28,(.81,.82,.81,1))
 box(0,56,split,height-56,(.72,.74,.73,1))
 box(split,56,1,height-56,(.52,.57,.60,1))
 box(width-1,28,1,height-28,(.47,.52,.55,1))
 hits.append((0,28,width,height,('browser_body',)))
 button(6,31,width-12,'Search: '+s.browser_query,('browser_search',),s.searching=='browser_query')
 for index,(category,label) in enumerate([('ALL','All Nodes')]+[(name,name) for name,_ in NODE_CATEGORIES]):
  y=60+index*24
  if y+22>height:break
  button(4,y,split-7,label,('browser_category',category),s.browser_category==category)
 rows=[item for _,items in matching_nodes(s.browser_query,s.browser_category) for item in items]
 columns=2 if width-split>=132 else 1
 tile_width=(width-split-8)/columns
 visible=max(0,int((height-60)//72))*columns
 s.browser_limit=max(0,len(rows)-visible)
 s.browser_offset=min(s.browser_offset,s.browser_limit)
 for index,(label,node_type) in enumerate(rows[s.browser_offset:s.browser_offset+visible]):
  x=split+4+(index%columns)*tile_width
  y=60+(index//columns)*72
  selected=getattr(s,'browser_selected',None)==node_type
  box(x,y,tile_width-3,68,(1,1,1,1) if selected else (.60,.65,.67,1))
  box(x+2,y+2,tile_width-7,64,(.81,.84,.86,1))
  ball(x+(tile_width-3)/2,y+25,node_type)
  text(x+4,y+49,label,tile_width-10)
  hits.append((x,y,x+tile_width-3,y+68,('browser_add',node_type)))
 if not rows:text(split+7,64,'No matching nodes',width-split-12)


def frame_compact_graph(s, area, width, height, selected_only=False):
 from material_schematic import card_selected, graph_view
 material=active(s)
 hits=s.hits.get(area.as_pointer(),[])
 cards=[hit for hit in hits if isinstance(hit[4],tuple) and hit[4][0]=='graph_node'
        and (not selected_only or material and card_selected(s,material,hit[4][1]))]
 if not cards:
  return
 dock=next((hit[2] for hit in hits if hit[4]==('browser_body',)),0)
 left,top=min(hit[0] for hit in cards),min(hit[1] for hit in cards)
 right,bottom=max(hit[2] for hit in cards),max(hit[3] for hit in cards)
 zoom,dx,dy=graph_view(s)
 ratio=min(1.5/zoom,max(.1,min((width-dock-36)/max(1,right-left),(height-68)/max(1,bottom-top))))
 s.graph_zoom=zoom*ratio
 s.graph_pan=((width+dock)/2-((left+right)/2-dx)*ratio,
              (height+28)/2-((top+bottom)/2-dy)*ratio)


COMPACT_MENUS = {
 'SHOW': (('THUMBNAILS','Image Thumbnails'),('PORTS','All Ports'),
          ('ORTHOGONAL','Right-angle Wires'),('MAP',"Bird's Eye View"),('BROWSER','Node Browser')),
 'TOOLS': (('FRAME_ALL','Frame All'),('FRAME_SELECTED','Frame Selection'),
           ('REARRANGE','Reset Node Positions'),('UPDATE_BALL','Update Shaderball'),('CLEAR','Clear View')),
 'COMPOUNDS': (('ADD_COLOR2SCALAR','Color to Scalar (RGB to BW)'),('ADD_INVERT','Invert'),
               ('ADD_BUMP','Redshift Bump Map'),('ADD_NORMAL','Redshift Normal Map'),
               ('ADD_DISP','Redshift Displacement'),('ADD_FRESNEL','Fresnel (Layer Weight)')),
 'USER_TOOLS': (('EDIT_NODE','Edit Selected Node / Clip PPG'),('UPDATE_BALL','Update Shaderball'),
                ('REFRESH_ALL','Refresh All Shaderballs'),('PURGE_UNUSED','Purge Unused Materials'),
                ('OPEN_SHADER_EDITOR','Open Blender Shader Editor')),
}


class CompactGraphAction(bpy.types.Operator):
 bl_idname='openxsi.compact_graph_action'
 bl_label='Render Tree Action'
 action:bpy.props.StringProperty()

 def execute(self,c):
  pane=viewport_graph(c) or state(c)
  if pane and (pane.bottom!=c.area or pane.tab!='Render Tree'):return {'CANCELLED'}
  if not pane or pane.native_graph:return {'CANCELLED'}
  toggles={'THUMBNAILS':('graph_thumbnails',True),'PORTS':('graph_ports',False),
           'ORTHOGONAL':('graph_orthogonal',False),'MAP':('graph_show_map',True),
           'BROWSER':('browser_open',True)}
  add_map={'ADD_COLOR2SCALAR':'ShaderNodeRGBToBW','ADD_INVERT':'ShaderNodeInvert',
           'ADD_BUMP':'ShaderNodeBump','ADD_NORMAL':'ShaderNodeNormalMap',
           'ADD_DISP':'ShaderNodeDisplacement','ADD_FRESNEL':'ShaderNodeLayerWeight'}
  if self.action in toggles:
   field,default=toggles[self.action]
   setattr(pane,field,not getattr(pane,field,default))
  elif self.action in add_map:
   if bpy.ops.openxsi.render_tree_add_node.poll():
    bpy.ops.openxsi.render_tree_add_node(node_type=add_map[self.action])
  elif self.action=='UPDATE_BALL':
   mat=active(pane)
   if mat:preview(mat,True)
  elif self.action=='REFRESH_ALL':
   bpy.ops.openxsi.material_manager_action(action='refresh_all')
  elif self.action=='PURGE_UNUSED':
   bpy.ops.openxsi.material_manager_action(action='purge_unused')
  elif self.action=='OPEN_SHADER_EDITOR':
   pane.native_graph=True;bottom(pane,'Render Tree');return {'FINISHED'}
  elif self.action=='EDIT_NODE':
   mat=active(pane)
   if mat and mat.node_tree:
    clip=getattr(pane,'graph_clip',None)
    if clip and clip[0]==mat.as_pointer():
     bpy.ops.openxsi.material_stage('INVOKE_DEFAULT',material=mat.name,stage=clip[1])
    else:
     nd=mat.node_tree.nodes.active or next((n for n in mat.node_tree.nodes if n.select),None)
     if nd:
      bpy.ops.openxsi.material_stage('INVOKE_DEFAULT',material=mat.name,stage='node:'+nd.name)
     else:
      bpy.ops.openxsi.material_manager_action(action='properties')
  elif self.action in {'FRAME_ALL','FRAME_SELECTED'}:
   region=next(r for r in c.area.regions if r.type=='WINDOW')
   scale=c.preferences.system.ui_scale or 1
   frame_compact_graph(pane,c.area,region.width/scale,region.height/scale,self.action=='FRAME_SELECTED')
  elif self.action=='REARRANGE':
   pane.graph_offsets.clear()
   pane.graph_zoom,pane.graph_pan=1,(0,0)
  elif self.action=='CLEAR':
   return bpy.ops.openxsi.render_tree_target(action='CLEAR')
  else:return {'CANCELLED'}
  c.area.tag_redraw()
  return {'FINISHED'}


def draw_birds_eye(width,height,dock,box,hits):
 cards=[hit[:4] for hit in hits if hit[4][0]=='graph_node']
 if not cards or width-dock<220 or height<155:
  return
 left=min(dock,min(card[0] for card in cards))
 top=min(28,min(card[1] for card in cards))
 right=max(width,max(card[2] for card in cards))
 bottom=max(height-24,max(card[3] for card in cards))
 bw,bh=56,36
 ratio=min((bw-4)/max(1,right-left),(bh-4)/max(1,bottom-top))
 x,y=width-bw-12,38
 box(x,y,bw,bh,(.66,.66,.65,.78))
 for ax,ay,aw,ah in ((x,y,bw,1),(x,y+bh-1,bw,1),(x,y,1,bh),(x+bw-1,y,1,bh)):
  box(ax,ay,aw,ah,(.84,.84,.83,1))
 def project(px,py):
  return x+2+(px-left)*ratio,y+2+(py-top)*ratio
 for x1,y1,x2,y2 in cards:
  box(*project(x1,y1),max(2,(x2-x1)*ratio),max(2,(y2-y1)*ratio),(.25,.26,.27,1))
 hits.append((x,y,x+bw,y+bh,
              ('graph_map',x+2,y+2,left,top,ratio,(width+dock)/2,(height+4)/2)))


_SOURCE_HIER_CACHE=(0,0,None)
_LAST_SEL_SYNC=None

def _scene_selected_objects(c):
 vl=c.view_layer
 vis=[o for o in vl.objects if o.select_get(view_layer=vl) and not o.get('openxsi_bone_shadow') and not o.get('ox_shape_helper')]
 try:
  import viewport_behavior as vb
  old=[o for o in vb.remembered(c) if not o.get('openxsi_bone_shadow') and not o.get('ox_shape_helper')]
  act=vl.objects.active
  if act in old and any(o.hide_get(view_layer=vl) for o in old):
   return old
  if vis:return vis
  if act in old:return old
  if act and act.hide_get(view_layer=vl) and not act.get('openxsi_bone_shadow') and not act.get('ox_shape_helper'):
   return [act]
 except Exception:
  pass
 return vis

def _scene_hierarchy_maps(scene):
 global _SOURCE_HIER_CACHE
 raw=scene.get('openxsi_source_hierarchy','')
 key=(scene.as_pointer(),len(raw) if isinstance(raw,str) else 0,hash(raw) if isinstance(raw,str) else 0)
 if _SOURCE_HIER_CACHE[0]==key[0] and _SOURCE_HIER_CACHE[1]==key[1] and _SOURCE_HIER_CACHE[2] is not None and _SOURCE_HIER_CACHE[2][0]==key[2]:
  parsed_rows=_SOURCE_HIER_CACHE[2][1]
 else:
  parsed_rows=[]
  if raw and isinstance(raw,str):
   try:
    import json
    data=json.loads(raw)
    if isinstance(data,list):parsed_rows=data
   except Exception:
    parsed_rows=[]
  _SOURCE_HIER_CACHE=(key[0],key[1],(key[2],parsed_rows))
 objs=[o for o in scene.objects if not o.get('openxsi_bone_shadow') and not o.get('ox_shape_helper')]
 by_name={o.name:o for o in objs}
 def _resolve(nm):
  if not nm or nm=='Scene_Root':return None
  o=by_name.get(nm)
  if o is not None:return o
  if '.' in nm:
   o=by_name.get(nm.replace('.',':'))
   if o is not None:return o
  o=by_name.get(f'{nm}:{nm}')
  if o is not None:return o
  return None
 src_parent={}
 is_model=set()
 for entry in parsed_rows:
  if not isinstance(entry,dict):continue
  nm=entry.get('name','')
  obj=_resolve(nm)
  if obj is None:continue
  if entry.get('type')=='#model':
   is_model.add(obj)
  par_nm=entry.get('parent','')
  par_obj=_resolve(par_nm)
  src_parent[obj]=par_obj
 parent_of={}
 children_of={}
 for o in objs:
  par=src_parent[o] if o in src_parent else o.parent
  if par is o:par=None
  parent_of[o]=par
  if par is not None:
   children_of.setdefault(par,[]).append(o)
 return parent_of,children_of,is_model

def _scene_display_label(obj,depth):
 nm=obj.name
 if depth==0:
  if ':' in nm:
   head,tail=nm.split(':',1)
   if head==tail:return head
   return nm.replace(':','.')
  return nm
 return nm.rsplit(':',1)[-1]

@bpy.app.handlers.persistent
def sync_selection_change(scene=None,*_):
 global _LAST_SEL_SYNC
 if not STATES:return
 try:
  c=bpy.context
  if not c or not c.view_layer:return
  sel=_scene_selected_objects(c)
  act=c.view_layer.objects.active
  sig=(tuple(o.as_pointer() for o in sel),act.as_pointer() if act else 0)
  if sig==_LAST_SEL_SYNC:return
  _LAST_SEL_SYNC=sig
  single_mat=None
  if len(sel)==1:
   o0=sel[0]
   single_mat=o0.active_material or next((sl.material for sl in getattr(o0,'material_slots',()) if sl.material),None)
  live={w.as_pointer() for w in bpy.context.window_manager.windows}
  for k,st in list(STATES.items()):
   if k not in live:continue
   st.scene_expand_overrides={}
   st.scene_focus_obj=None
   st.left_offset=0
   if single_mat and single_mat.node_tree and st.current!=single_mat.as_pointer():
    try:select(st,single_mat)
    except Exception:pass
   try:
    st.left.tag_redraw();st.shelf.tag_redraw()
   except Exception:pass
 except Exception:
  pass


def draw():
 c=bpy.context
 if c.window and c.window.as_pointer() in PENDING and c.region.type=='WINDOW':
  import xsi_layout as ui
  rect,_,_=ui.gpu_shapes()
  rect(0,0,c.region.width,c.region.height,(.64,.63,.61,1))
  return
 viewport=viewport_graph(c)
 s=viewport or state(c)
 if not s or c.region.type!='WINDOW' or c.area not in {s.left,s.shelf,s.bottom} or c.area.type not in {'VIEW_3D','NODE_EDITOR'}:return
 if viewport and s.native_graph:return
 if viewport:sync_viewport_material(s)
 import xsi_layout as ui
 rect,rounded,poly=ui.gpu_shapes();scale=c.preferences.system.ui_scale or 1;w=c.region.width/scale;h=c.region.height/scale;hits=[]
 font=ui.FONT if ui.FONT is not None and ui.FONT>=0 else 0
 def box(x,y,ww,hh,col):rect(x*scale,(h-y-hh)*scale,(x+ww)*scale,(h-y)*scale,col)
 def text(x,y,value,width=None,col=(.05,.05,.05,1),size=11.5,center=False,bold=False):
  blf.size(font,size*scale);blf.color(font,*col);blf.disable(font,blf.CLIPPING);value=str(value)
  if width:
   while value and blf.dimensions(font,value)[0]>width*scale:value=value[:-2]+'…' if len(value)>2 else ''
  tx=x*scale
  if center and width:
   tw=blf.dimensions(font,value)[0]
   tx=x*scale+max(0.0,(width*scale-tw)*0.5)
  ty=(h-y-size-2)*scale
  blf.position(font,tx,ty,0);blf.draw(font,value)
  if bold:
   blf.position(font,tx+0.7*scale,ty,0);blf.draw(font,value)
 def tri_down(cx,cy,col=(.08,.08,.08,1),sz=3.0):
  px,py=cx*scale,(h-cy)*scale
  poly([(px-sz*scale,py+sz*0.55*scale),(px+sz*scale,py+sz*0.55*scale),(px,py-sz*0.75*scale)],col)
 def bevel_box(x,y,ww,hh,fill,hi=(.84,.84,.83,1),lo=(.42,.42,.41,1),border=(.32,.32,.31,1)):
  box(x,y,ww,hh,border)
  box(x+1,y+1,ww-2,hh-2,fill)
  box(x+1,y+1,ww-2,1,hi);box(x+1,y+1,1,hh-2,hi)
  box(x+1,y+hh-2,ww-2,1,lo);box(x+ww-2,y+1,1,hh-2,lo)
 def button(x,y,ww,label,key,on=False,hh=20,disabled=False):
  hov=getattr(s,'btn_hover',None)==(c.area.as_pointer(),key)
  if on:
   bevel_box(x,y,ww,hh,(.80,.80,.79,1),hi=(.45,.45,.44,1),lo=(.92,.92,.91,1))
  elif hov and not disabled:
   bevel_box(x,y,ww,hh,(.76,.76,.75,1),hi=(.90,.90,.89,1),lo=(.44,.44,.43,1))
  elif disabled:
   bevel_box(x,y,ww,hh,(.70,.70,.69,1),hi=(.77,.77,.76,1),lo=(.56,.56,.55,1),border=(.48,.48,.47,1))
  else:
   bevel_box(x,y,ww,hh,(.71,.71,.70,1),hi=(.84,.84,.83,1),lo=(.46,.46,.45,1))
  fg=(.48,.48,.47,1) if disabled else (.04,.04,.04,1)
  text(x+5,y+3,label,ww-10,fg,size=11.0)
  hits.append((x,y,x+ww,y+hh,key))
 def flat_menu_item(x,y,ww,label,key,on=False,hh=20):
  hov=getattr(s,'btn_hover',None)==(c.area.as_pointer(),key)
  if on:
   bevel_box(x,y,ww,hh,(.78,.78,.77,1),hi=(.46,.46,.45,1),lo=(.90,.90,.89,1))
  elif hov:
   bevel_box(x,y,ww,hh,(.76,.76,.75,1),hi=(.89,.89,.88,1),lo=(.48,.48,.47,1))
  text(x+2,y+3,label,ww-4,(.04,.04,.04,1),size=11.5,center=True)
  hits.append((x,y,x+ww,y+hh,key))
 def draw_view_mode_icon(ix,iy,mode_name):
  """Draw Softimage's exact 4 Material Manager view-size icons (List, 4x4 Small, 3x3 Medium, 2x2 Large)."""
  if mode_name=='List':
   for r in range(4):
    ry=iy+r*3.5
    box(ix,ry,2.5,2.2,(.22,.23,.24,1))
    box(ix+4.2,ry,9.5,2.0,(.36,.37,.38,1))
  elif mode_name=='Small':
   for r in range(4):
    for cc in range(4):
     dx,dy=ix+cc*3.4,iy+r*3.4
     box(dx,dy,2.3,2.3,(.26,.27,.28,1))
     box(dx,dy,1.1,1.1,(.76,.77,.78,1))
  elif mode_name=='Large':
   for r in range(2):
    for cc in range(2):
     dx,dy=ix+1+cc*6.5,iy+1+r*6.5
     box(dx,dy,5.0,5.0,(.26,.27,.28,1))
     box(dx+0.7,dy+0.7,2.2,2.2,(.82,.83,.84,1))
  else:  # Medium (3x3)
   for r in range(3):
    for cc in range(3):
     dx,dy=ix+0.5+cc*4.5,iy+0.5+r*4.5
     box(dx,dy,3.2,3.2,(.26,.27,.28,1))
     box(dx+0.4,dy+0.4,1.4,1.4,(.80,.81,.82,1))

 def dropdown(x,y,ww,label,key,on=False,hh=20,disabled=False,icon=None):
  hov=getattr(s,'btn_hover',None)==(c.area.as_pointer(),key)
  if on:
   bevel_box(x,y,ww,hh,(.79,.79,.78,1),hi=(.46,.46,.45,1),lo=(.90,.90,.89,1))
  elif hov:
   bevel_box(x,y,ww,hh,(.76,.76,.75,1),hi=(.89,.89,.88,1),lo=(.45,.45,.44,1))
  elif disabled:
   bevel_box(x,y,ww,hh,(.71,.71,.70,1),hi=(.79,.79,.78,1),lo=(.56,.56,.55,1),border=(.48,.48,.47,1))
  else:
   bevel_box(x,y,ww,hh,(.71,.71,.70,1),hi=(.84,.84,.83,1),lo=(.45,.45,.44,1))
  if icon in {'List','Small','Medium','Large'}:
   draw_view_mode_icon(x+5,y+3.5,icon)
  elif icon=='grid':
   draw_view_mode_icon(x+5,y+3.5,'Medium')
  elif icon=='list':
   draw_view_mode_icon(x+5,y+3.5,'List')
  else:
   if disabled:
    text(x+6,y+3.5,label,max(4,ww-20),(.88,.88,.87,1),size=11.0)
    text(x+5,y+2.5,label,max(4,ww-20),(.48,.48,.47,1),size=11.0)
   else:
    text(x+5,y+3,label,max(4,ww-20),(.04,.04,.04,1),size=11.0)
  if ww>=26:
   arrow_col=(.06,.42,.74,1) if on else ((.38,.38,.37,1) if disabled else (.06,.06,.06,1))
   tri_down(x+ww-8,y+hh*0.5,arrow_col,2.8)
  hits.append((x,y,x+ww,y+hh,key))
 def folder_tab(x,y,ww,hh,label,key,is_active=False,bottom_tab=False,bold_active=True):
  hov=getattr(s,'btn_hover',None)==(c.area.as_pointer(),key)
  fill=(.74,.74,.73,1) if is_active else ((.71,.71,.70,1) if hov else (.64,.64,.63,1))
  bd=(.34,.34,.33,1)
  hi=(.88,.88,.87,1) if is_active else (.76,.76,.75,1)
  if not bottom_tab:
   rounded(x*scale,(h-y-hh)*scale,(x+ww)*scale,(h-y)*scale,4*scale,bd)
   rounded((x+1)*scale,(h-y-hh)*scale,(x+ww-1)*scale,(h-y-1)*scale,3.2*scale,fill)
   box(x+3,y+1,ww-6,1,hi)
   if is_active:
    box(x+1,y+hh-2,ww-2,4,fill)
   else:
    box(x,y+hh-1,ww,1,bd)
  else:
   rounded(x*scale,(h-y-hh)*scale,(x+ww)*scale,(h-y)*scale,4*scale,bd)
   rounded((x+1)*scale,(h-y-hh+1)*scale,(x+ww-1)*scale,(h-y)*scale,3.2*scale,fill)
   if is_active:
    box(x+1,y-2,ww-2,4,fill)
   else:
    box(x,y,ww,1,bd)
  text(x+3,y+(3 if not bottom_tab else 4),label,ww-6,(.03,.03,.03,1),size=11.0,center=True,bold=(is_active and bold_active))
  hits.append((x,y,x+ww,y+hh,key))
 def draw_mini_sphere(cx,cy,rad,base_rgb):
  for step in range(6,0,-1):
   fr=step/6.0;sh=(1.0-fr)*rad*0.32
   lt=0.30+0.70*math.sqrt(max(0.0,1.0-(fr*0.95)**2))
   col=tuple(min(1.0,ch*lt+0.25*(1.0-fr)) for ch in base_rgb)+(1.0,)
   poly([((cx-sh+math.cos(i*math.tau/14)*rad*fr)*scale,(h-cy+sh+math.sin(i*math.tau/14)*rad*fr)*scale) for i in range(14)],col)
 def icon_btn(x,y,ww,hh,kind,key,on=False,flat=False):
  hov=getattr(s,'btn_hover',None)==(c.area.as_pointer(),key)
  if on:
   bevel_box(x,y,ww,hh,(.80,.80,.79,1),hi=(.45,.45,.44,1),lo=(.91,.91,.90,1))
  elif hov:
   bevel_box(x,y,ww,hh,(.78,.78,.77,1),hi=(.92,.92,.91,1),lo=(.45,.45,.44,1))
  elif not flat:
   bevel_box(x,y,ww,hh,(.70,.70,.69,1),hi=(.84,.84,.83,1),lo=(.46,.46,.45,1))
  cx,cy=x+ww*0.5,y+hh*0.5
  if kind=='new_mat':
   draw_mini_sphere(cx-1,cy+1,5.6,(.46,.42,.82))
   box(cx+2,cy-6,5,1.5,(.95,.95,.95,1));box(cx+3.8,cy-7.8,1.5,5,(.95,.95,.95,1))
  elif kind=='dup_mat':
   draw_mini_sphere(cx-3.2,cy+1.2,4.1,(.46,.42,.82))
   draw_mini_sphere(cx+3.0,cy-0.5,4.1,(.56,.52,.88))
  elif kind=='del_mat':
   for d in (-1,0,1):
    poly([((cx-4.5)*scale,(h-(cy-4.5+d*0.6))*scale),((cx-3.0)*scale,(h-(cy-5.5+d*0.6))*scale),
          ((cx+4.5)*scale,(h-(cy+4.5+d*0.6))*scale),((cx+3.0)*scale,(h-(cy+5.5+d*0.6))*scale)],(.16,.17,.19,1))
    poly([((cx+4.5)*scale,(h-(cy-4.5+d*0.6))*scale),((cx+3.0)*scale,(h-(cy-5.5+d*0.6))*scale),
          ((cx-4.5)*scale,(h-(cy+4.5+d*0.6))*scale),((cx-3.0)*scale,(h-(cy+5.5+d*0.6))*scale)],(.16,.17,.19,1))
  elif kind=='assign_mat':
   draw_mini_sphere(cx-1,cy+1.5,5.5,(.44,.52,.66))
   box(cx+1.5,cy-6.5,5.5,1.6,(.96,.96,.96,1));box(cx+3.5,cy-8.5,1.6,5.5,(.96,.96,.96,1))
  elif kind=='select_users':
   # White pointer arrow + tiny blue square
   box(cx+1,cy-4,6,6,(.24,.38,.72,1));box(cx+2,cy-3,4,4,(.82,.86,.94,1))
   poly([((cx-5)*scale,(h-(cy-5))*scale),((cx-5)*scale,(h-(cy+4))*scale),((cx-2)*scale,(h-(cy+1.5))*scale),((cx+1)*scale,(h-(cy+1.5))*scale)],(.95,.95,.95,1))
   poly([((cx-5)*scale,(h-(cy-5))*scale),((cx-4)*scale,(h-(cy+3))*scale),((cx-2)*scale,(h-(cy+1))*scale)],(.12,.14,.16,1))
  elif kind=='refresh_mat':
   draw_mini_sphere(cx-4,cy,4.2,(.46,.42,.82))
   # Swap arrows
   box(cx+0.5,cy-3.5,6.5,1.8,(.16,.24,.46,1));box(cx+0.5,cy+1.8,6.5,1.8,(.16,.24,.46,1))
   poly([((cx+7.5)*scale,(h-(cy-2.6))*scale),((cx+4.5)*scale,(h-(cy-5.2))*scale),((cx+4.5)*scale,(h-(cy-0.2))*scale)],(.16,.24,.46,1))
   poly([((cx-0.5)*scale,(h-(cy+2.6))*scale),((cx+2.5)*scale,(h-(cy+0.2))*scale),((cx+2.5)*scale,(h-(cy+5.2))*scale)],(.16,.24,.46,1))
  elif kind=='ppg_wand':
   # Small wand / sparkle
   poly([((cx-5)*scale,(h-(cy+5))*scale),((cx-3.5)*scale,(h-(cy+6))*scale),
         ((cx+4)*scale,(h-(cy-3.5))*scale),((cx+2.5)*scale,(h-(cy-4.5))*scale)],(.22,.24,.32,1))
   draw_mini_sphere(cx+2.8,cy-3.5,2.6,(.45,.62,.95))
  elif kind=='help_q':
   text(x+1,y+2,'?',ww-2,(.12,.14,.16,1),size=13.5,center=True,bold=True)
  elif kind=='mag_glass':
   # Crisp magnifying glass
   poly([((cx-1.5+math.cos(i*math.tau/14)*4.2)*scale,(h-(cy-1.5)+math.sin(i*math.tau/14)*4.2)*scale) for i in range(14)],(.16,.18,.20,1))
   poly([((cx-1.5+math.cos(i*math.tau/14)*2.8)*scale,(h-(cy-1.5)+math.sin(i*math.tau/14)*2.8)*scale) for i in range(14)],(.84,.88,.90,1))
   poly([((cx+1.2)*scale,(h-(cy+1.2))*scale),((cx+2.6)*scale,(h-(cy+0.2))*scale),
         ((cx+6.2)*scale,(h-(cy+4.6))*scale),((cx+4.8)*scale,(h-(cy+5.8))*scale)],(.15,.16,.18,1))
  elif kind=='rt_update':
   draw_mini_sphere(cx-0.5,cy+1.0,5.6,(.38,.56,.62))
   box(cx+1.5,cy-6.2,5,1.5,(.95,.95,.95,1));box(cx+3.2,cy-7.9,1.5,5,(.95,.95,.95,1))
  elif kind=='rt_apple':
   draw_mini_sphere(cx,cy+1.0,5.2,(.58,.58,.58))
   box(cx-0.6,cy-6.2,1.6,3.0,(.25,.22,.18,1))
  elif kind=='rt_back':
   # Blue left-pointing Softimage arrow
   poly([((cx-5.5)*scale,(h-cy)*scale),((cx-0.2)*scale,(h-(cy-5.2))*scale),((cx-0.2)*scale,(h-(cy+5.2))*scale)],(.28,.40,.66,1))
   box(cx-0.5,cy-2.4,6.2,4.8,(.28,.40,.66,1))
   poly([((cx-3.8)*scale,(h-cy)*scale),((cx-0.6)*scale,(h-(cy-3.0))*scale),((cx-0.6)*scale,(h-(cy+3.0))*scale)],(.72,.80,.94,1))
  hits.append((x,y,x+ww,y+hh,key))
 def search_bar(x,y,ww,val,search_key,clear_key,is_active):
  fw=max(24,ww-40)
  box(x,y,fw,20,(.18,.18,.18,1))
  box(x+1,y+1,fw-2,18,(.21,.22,.23,1) if is_active else (.26,.26,.26,1))
  box(x+1,y+19,fw-2,1,(.80,.80,.79,1))
  text(x+5,y+3,val if val else 'Search',fw-8,(.96,.96,.95,1) if val else (.66,.67,.68,1),size=11.0)
  hits.append((x,y,x+fw,y+20,search_key))
  icon_btn(x+fw+2,y,18,20,'mag_glass',search_key,flat=True)
  button(x+fw+22,y,18,('C'),clear_key,on=False,hh=20,disabled=(not bool(val)))
 def node_ball(x,y,node_type):
  tint=(.67,.83,.88) if 'Tex' in node_type else (.88,.89,.92)
  for index in range(10,0,-1):
   fraction=index/10
   radius=19*fraction
   shift=(1-fraction)*6
   light=.25+.72*math.sqrt(1-fraction**2)
   poly([((x-shift+radius*math.cos(i*math.tau/20))*scale,
          (h-y+shift+radius*math.sin(i*math.tau/20))*scale) for i in range(20)],
        tuple(light*channel for channel in tint)+(1,))
 def scrollbar(start,offset,limit,end_y=None):
  sb_end=h if end_y is None else end_y
  sb_w=13
  # Authentic Softimage pale-gray scrollbar track with crisp center grip line
  box(w-sb_w-1,start,sb_w,max(0,sb_end-start),(.58,.58,.57,1))
  box(w-sb_w-1,start,1,max(0,sb_end-start),(.44,.44,.43,1))
  metrics=scroll_metrics(start+1,sb_end-1,offset,limit)
  if not metrics:
   th=max(0,sb_end-start-2)
   box(w-sb_w,start+1,sb_w-2,th,(.93,.93,.92,1))
   if th>20:box(w-sb_w+int((sb_w-2)/2),start+10,1,th-20,(.46,.46,.45,1))
   return
  top,thumb=metrics
  box(w-sb_w,top,sb_w-2,thumb,(.46,.46,.45,1))
  box(w-sb_w+1,top+1,sb_w-4,max(1,thumb-2),(.93,.93,.92,1))
  if thumb>20:box(w-sb_w+int((sb_w-2)/2),top+8,1,thumb-16,(.46,.46,.45,1))
  hits.append((w-sb_w-2,start,w,sb_end,('scrollbar',start,top,thumb)))
 if c.area.type=='VIEW_3D' or viewport:box(0,0,w,h,MANAGER_BACKGROUND)
 def backdrop(x,y,size):
  # Bright Softimage studio grid behind Apple material icons so dark & translucent shaders read clearly.
  box(x,y,size,size,(.93,.93,.92,1))
  step=max(8.0,size/5.0)
  i=step
  while i<size-1:
   box(x+i,y,1,size,(.64,.65,.66,1))
   box(x,y+i,size,1,(.64,.65,.66,1))
   i+=step
  box(x,y,size,1,(.46,.47,.48,1));box(x,y+size-1,size,1,(.46,.47,.48,1))
  box(x,y,1,size,(.46,.47,.48,1));box(x+size-1,y,1,size,(.46,.47,.48,1))
 def assigned_badge(x,y,size):
  # Softimage bottom-right double-checkmark badge indicating material is assigned in scene.
  bx,by=x+size-13,y+size-13
  box(bx,by,12,12,(.90,.90,.89,1))
  box(bx,by,12,1,(.35,.36,.37,1));box(bx,by+11,12,1,(.35,.36,.37,1))
  box(bx,by,1,12,(.35,.36,.37,1));box(bx+11,by,1,12,(.35,.36,.37,1))
  for dy in (0,3):
   poly([((bx+2.5)*scale,(h-(by+5.0+dy))*scale),((bx+5.2)*scale,(h-(by+7.8+dy))*scale),
         ((bx+9.8)*scale,(h-(by+2.8+dy))*scale),((bx+9.0)*scale,(h-(by+2.0+dy))*scale),
         ((bx+5.2)*scale,(h-(by+6.2+dy))*scale),((bx+3.3)*scale,(h-(by+4.2+dy))*scale)],(.12,.14,.16,1))
 def shaderball(mat,x,y,size,show_badge=False):
  backdrop(x,y,size)
  if draw_preview(mat,x,y,size,scale,h):
   if show_badge:assigned_badge(x,y,size)
   return
  pointer=mat.as_pointer()
  if pointer not in REQUESTED and not mat.library:PREVIEW_QUEUE[pointer]=mat.name
  color=tuple(mat.diffuse_color);radius=size*.41;cx=x+size*.5;cy=y+size*.52
  for step in range(15,0,-1):
   fraction=step/15;shift=(1-fraction)*size*.12
   light=.24+.72*math.sqrt(1-(fraction*.97)**2)
   tint=tuple(min(1,channel*light+.034*(1-fraction)) for channel in color[:3])+(1,)
   poly([((cx-shift+math.cos(i*math.pi/16)*radius*fraction)*scale,(h-cy+shift-math.sin(i*math.pi/16)*radius*fraction)*scale) for i in range(32)],tint)
  if show_badge:assigned_badge(x,y,size)
 if c.area==s.left:
  # Softimage Left Sidebar:
  # - Scene tab: single "Applied Material ▾" dropdown + hierarchical Explorer-style tree tracking the currently selected object(s)
  # - Image Clips tab: 5-row Softimage filter stack + inset clip list
  overrides=getattr(s,'scene_expand_overrides',None)
  if overrides is None:
   s.scene_expand_overrides={};overrides=s.scene_expand_overrides
  def draw_mesh_icon(ix,iy):
   # Softimage zigzag polygon-mesh icon (crisp black outline + bright white facets)
   poly([((ix+1)*scale,(h-(iy+1))*scale),((ix+7)*scale,(h-(iy+1))*scale),((ix+5)*scale,(h-(iy+5))*scale),
         ((ix+11)*scale,(h-(iy+5))*scale),((ix+9)*scale,(h-(iy+11))*scale),((ix+3)*scale,(h-(iy+11))*scale),
         ((ix+5)*scale,(h-(iy+7))*scale),((ix+1)*scale,(h-(iy+7))*scale)],(.08,.08,.08,1))
   poly([((ix+2.2)*scale,(h-(iy+2.2))*scale),((ix+5.8)*scale,(h-(iy+2.2))*scale),((ix+4.2)*scale,(h-(iy+5.8))*scale),
         ((ix+2.2)*scale,(h-(iy+5.8))*scale)],(.94,.94,.93,1))
   poly([((ix+5.5)*scale,(h-(iy+6.0))*scale),((ix+9.6)*scale,(h-(iy+6.0))*scale),((ix+8.0)*scale,(h-(iy+9.8))*scale),
         ((ix+4.2)*scale,(h-(iy+9.8))*scale)],(.86,.88,.90,1))
  def draw_null_icon(ix,iy):
   # Crisp Softimage black 3D-star (*) Null icon
   cx,cy=ix+6.0,iy+6.0
   ink=(.06,.06,.06,1)
   def _seg(x1,y1,x2,y2,w_ln=1.15):
    dx,dy=x2-x1,y2-y1;ln=max(.001,math.hypot(dx,dy));nx,ny=-dy/ln*w_ln*0.5,dx/ln*w_ln*0.5
    poly([((x1+nx)*scale,(h-(y1+ny))*scale),((x2+nx)*scale,(h-(y2+ny))*scale),
          ((x2-nx)*scale,(h-(y2-ny))*scale),((x1-nx)*scale,(h-(y1-ny))*scale)],ink)
   _seg(cx,iy+0.8,cx,iy+11.2,1.2)
   _seg(ix+0.8,cy,ix+11.2,cy,1.2)
   _seg(ix+2.2,iy+2.2,ix+9.8,iy+9.8,1.1)
   _seg(ix+9.8,iy+2.2,ix+2.2,iy+9.8,1.0)
   poly([((cx+math.cos(i*math.tau/10)*2.0)*scale,(h-(cy+math.sin(i*math.tau/10)*2.0))*scale) for i in range(10)],ink)
  def draw_model_icon(ix,iy):
   # Crisp Softimage #model figure icon
   cx=ix+6.0;ink=(.06,.06,.06,1)
   poly([((cx+math.cos(i*math.tau/10)*1.7)*scale,(h-(iy+2.2+math.sin(i*math.tau/10)*1.7))*scale) for i in range(10)],ink)
   box(cx-0.7,iy+3.8,1.4,4.8,ink)
   box(ix+2.0,iy+5.0,8.0,1.3,ink)
   poly([((cx-0.6)*scale,(h-(iy+8.2))*scale),((cx+0.6)*scale,(h-(iy+8.2))*scale),
         ((ix+3.2)*scale,(h-(iy+12.0))*scale),((ix+2.0)*scale,(h-(iy+12.0))*scale)],ink)
   poly([((cx-0.6)*scale,(h-(iy+8.2))*scale),((cx+0.6)*scale,(h-(iy+8.2))*scale),
         ((ix+10.0)*scale,(h-(iy+12.0))*scale),((ix+8.8)*scale,(h-(iy+12.0))*scale)],ink)
  def draw_hidden_badge(ix,iy):
   # Softimage tiny yellow [H] hidden-object overlay badge
   bx,by=ix+4.5,iy+4.5
   box(bx,by,8.5,8.0,(.08,.08,.08,1))
   box(bx+1,by+1,6.5,6.0,(1.0,.91,.16,1))
   box(bx+2.0,by+1.8,1.2,4.4,(.08,.08,.08,1))
   box(bx+5.3,by+1.8,1.2,4.4,(.08,.08,.08,1))
   box(bx+3.2,by+3.5,2.1,1.1,(.08,.08,.08,1))
  def draw_mat_tree_icon(ix,iy):
   # Softimage purple/blue glossy sphere + double black checkmark overlay
   draw_mini_sphere(ix+5.2,iy+6.2,5.0,(.42,.40,.84))
   for dy in (0.0,3.2):
    poly([((ix+4.2)*scale,(h-(iy+5.2+dy))*scale),((ix+6.8)*scale,(h-(iy+7.8+dy))*scale),
          ((ix+11.2)*scale,(h-(iy+2.6+dy))*scale),((ix+10.2)*scale,(h-(iy+1.8+dy))*scale),
          ((ix+6.8)*scale,(h-(iy+6.0+dy))*scale),((ix+5.0)*scale,(h-(iy+4.2+dy))*scale)],(.05,.05,.05,1))
  def draw_toggle_box(bx,by,is_open,key):
   box(bx,by,9,9,(.24,.24,.24,1))
   box(bx+1,by+1,7,7,(.73,.73,.72,1))
   box(bx+2,by+4,5,1,(.12,.12,.12,1))
   if not is_open:
    box(bx+4,by+2,1,5,(.12,.12,.12,1))
   hits.append((bx-2,by-2,bx+11,by+11,key))
  def draw_dotted_v(x_pos,y1,y2):
   yy=int(y1)
   while yy<=int(y2):
    box(x_pos,yy,1,1,(.25,.25,.25,1));yy+=2
  def draw_dotted_h(x1,x2,y_pos):
   xx=int(x1)
   while xx<=int(x2):
    box(xx,y_pos,1,1,(.25,.25,.25,1));xx+=2

  rows=[]
  if s.lefttab=='Scene':
   sc_mode=getattr(s,'scene_mode','Applied Material')
   if sc_mode not in {'Local Material','Applied Material'}:
    sc_mode='Applied Material';s.scene_mode=sc_mode
   parent_of,children_of,is_model=_scene_hierarchy_maps(c.scene)
   sel_objs=_scene_selected_objects(c)
   sel_names={o.name for o in sel_objs}
   def _obj_materials(obj):
    local_mats=list(dict.fromkeys(sl.material for sl in getattr(obj,'material_slots',()) if sl.material))
    if local_mats or sc_mode=='Local Material':
     return local_mats
    # In Applied Material mode, a geometry object without a local slot inherits from an ancestor or Scene_Material
    if obj.type in {'MESH','CURVE','SURFACE','FONT'}:
     par=parent_of.get(obj)
     seen_p=set()
     while par is not None and par not in seen_p:
      seen_p.add(par)
      pm=[sl.material for sl in getattr(par,'material_slots',()) if sl.material]
      if pm:return list(dict.fromkeys(pm))
      par=parent_of.get(par)
     def_mat=bpy.data.materials.get('Scene_Material')
     if def_mat:return [def_mat]
    return []
   _mat_sub_memo={}
   def _has_mat_or_geo(obj,vis_guard=None):
    if obj in _mat_sub_memo:return _mat_sub_memo[obj]
    if vis_guard is None:vis_guard=set()
    if obj in vis_guard:return False
    vis_guard.add(obj)
    if sc_mode=='Local Material':
     res=any(sl.material for sl in getattr(obj,'material_slots',()))
    else:
     res=any(sl.material for sl in getattr(obj,'material_slots',())) or (obj.type in {'MESH','CURVE','SURFACE','FONT'})
    if not res:
     for ch in children_of.get(obj,()):
      if _has_mat_or_geo(ch,vis_guard):
       res=True;break
    _mat_sub_memo[obj]=res
    return res
   # Always track currently selected object(s) in both Applied Material and Local Material modes
   sel_set=set(sel_objs)
   roots=[]
   for o in sel_objs:
    par=parent_of.get(o)
    anc_sel=False
    seen_p=set()
    while par is not None and par not in seen_p:
     seen_p.add(par)
     if par in sel_set:anc_sel=True;break
     par=parent_of.get(par)
    if not anc_sel:roots.append(o)
   roots.sort(key=lambda obj:(0 if obj.type=='EMPTY' else 1,_scene_display_label(obj,0).casefold()))
   sel_sig=tuple(o.name for o in roots)
   if sel_sig!=getattr(s,'_last_scene_sel_sig',None):
    s._last_scene_sel_sig=sel_sig
    overrides.clear()
    s.scene_focus_obj=None
    s.left_offset=0
   def _kids_for(o):
    kids=[ch for ch in children_of.get(o,()) if _has_mat_or_geo(ch)]
    return sorted(kids,key=lambda obj:(0 if obj.type=='EMPTY' else 1,_scene_display_label(obj,1).casefold()))
   seen_walk=set()
   def _append_obj(obj,depth,anc_more):
    if obj in seen_walk:return
    seen_walk.add(obj)
    obj_mats=_obj_materials(obj)
    kids=[ch for ch in _kids_for(obj) if ch not in seen_walk]
    has_sub=bool(obj_mats or kids)
    default_open=(depth==0)
    is_open=overrides.get(obj.name,default_open)
    lbl=_scene_display_label(obj,depth)
    is_hid=bool(obj.hide_get(view_layer=c.view_layer))
    is_container_green=(depth>0 and obj.type=='EMPTY' and not obj_mats)
    rows.append(('scene_obj',lbl,obj,depth,has_sub,is_open,list(anc_more),obj in is_model,is_hid,is_container_green))
    if has_sub and is_open:
     total_sub=len(obj_mats)+len(kids)
     for mi,mat in enumerate(obj_mats):
      is_last=(mi==total_sub-1)
      rows.append(('scene_mat',mat.name,mat,depth+1,False,False,list(anc_more)+[not is_last],False,False,False))
     for ki,ch in enumerate(kids):
      is_last=(len(obj_mats)+ki==total_sub-1)
      _append_obj(ch,depth+1,list(anc_more)+[not is_last])
   for ro in roots:
    _append_obj(ro,0,[])
   header_h=54
   row_h_sc=20
   total=len(rows)*row_h_sc
   s.left_limit=max(0,total-max(0,h-(header_h+4)))
   s.left_offset=min(s.left_offset,s.left_limit)
   # Clean Softimage flat gray Explorer body
   box(3,header_h,w-17,max(0,h-header_h-3),(.66,.66,.65,1))
   box(3,header_h,w-17,1,(.50,.50,.49,1));box(3,header_h,1,max(0,h-header_h-3),(.50,.50,.49,1))
   y=header_h+3-s.left_offset
   focus_obj=getattr(s,'scene_focus_obj',None)
   for kind,label,item,depth,has_sub,is_open,anc_more,is_mdl,is_hid,is_green in rows:
    if header_h-row_h_sc<=y<h:
     indent_x=9+depth*16
     mid_y=y+9
     # Draw vertical ancestor continuation lines
     for d_i in range(len(anc_more)-1):
      if anc_more[d_i]:
       draw_dotted_v(9+d_i*16+4,y,y+row_h_sc-1)
     # Draw L-connector from immediate parent vertical guide
     if depth>0:
      par_vx=9+(depth-1)*16+4
      more_after=anc_more[-1] if anc_more else False
      draw_dotted_v(par_vx,y,y+row_h_sc-1 if more_after else mid_y)
      draw_dotted_h(par_vx,indent_x+(0 if has_sub else 12),mid_y)
     if kind=='scene_obj':
      if has_sub:
       draw_toggle_box(indent_x,y+5,is_open,('scene_toggle',item.name,is_open))
       draw_dotted_h(indent_x+9,indent_x+15,mid_y)
      icon_x=indent_x+15
      if is_mdl:
       draw_model_icon(icon_x,y+3)
      elif item.type=='EMPTY':
       draw_null_icon(icon_x,y+3)
      else:
       draw_mesh_icon(icon_x,y+3)
      if is_hid:
       draw_hidden_badge(icon_x,y+3)
      lbl_x=icon_x+16
      is_root_sel=(depth==0 and item.name in sel_names and not focus_obj)
      is_focus=(focus_obj==item.name)
      if is_root_sel:
       blf.size(font,11.5*scale)
       tw=min(max(24.0,w-lbl_x-18),blf.dimensions(font,label)[0]/scale+8.0)
       box(lbl_x-3,y+1,tw,row_h_sc-2,(1,1,1,1))
      elif is_focus:
       box(lbl_x-3,y+1,max(24,w-lbl_x-16),row_h_sc-2,(.57,.75,.77,1))
      fg=(.03,.38,.03,1) if (is_green and not is_root_sel) else (.04,.04,.04,1)
      text(lbl_x,y+3,label,max(12,w-lbl_x-18),fg,size=11.5)
      hits.append((icon_x,y,w-15,min(h,y+row_h_sc-1),('scene_obj_sel',item.name,depth)))
     else:
      icon_x=indent_x+12
      draw_mat_tree_icon(icon_x,y+3)
      lbl_x=icon_x+16
      is_mat_sel=(item.as_pointer()==s.current or item.as_pointer() in s.selected)
      if is_mat_sel:
       blf.size(font,11.5*scale)
       tw=min(max(24.0,w-lbl_x-18),blf.dimensions(font,label)[0]/scale+8.0)
       box(lbl_x-3,y+1,tw,row_h_sc-2,(1,1,1,1))
      text(lbl_x,y+3,label,max(12,w-lbl_x-18),(.03,.03,.03,1),size=11.5)
      hits.append((icon_x,y,w-15,min(h,y+row_h_sc-1),('select',item.as_pointer())))
    y+=row_h_sc
   # Paint crisp top chrome panel over scrolled tree overflow
   box(0,0,w,header_h,MANAGER_BACKGROUND)
   box(0,24,w,1,(.40,.40,.39,1))
   tab1_w=min(62,max(42,w*0.35))
   tab2_w=min(92,max(58,w-tab1_w-10))
   folder_tab(4,4,tab1_w,21,'Scene','scene',True)
   folder_tab(4+tab1_w+1,4,tab2_w,21,'Image Clips','clips',False)
   dd_w=min(126,max(64,w-14))
   dd_open=bool(getattr(s,'scene_mode_menu',False))
   dropdown(6,28,dd_w,sc_mode,'scene_mode_toggle',on=dd_open)
   if dd_open and dd_w>=26:
    tri_down(6+dd_w-8,28+10,(.10,.42,.68,1),3.0)
   if not rows:
    text(10,header_h+8,'No object selected',w-24,(.20,.20,.20,1),size=11.0)
   scrollbar(header_h,s.left_offset,s.left_limit,h-3)
   if dd_open:
    # Authentic Softimage popup dropdown menu: Local Material / Applied Material with radio dot
    mx,my=6,49
    mw=min(max(134,dd_w+10),max(100,w-10))
    row_mh=20
    opts=('Local Material','Applied Material')
    mh=len(opts)*row_mh+6
    rounded(mx*scale,(h-my-mh)*scale,(mx+mw)*scale,(h-my)*scale,3.5*scale,(.12,.12,.12,1))
    rounded((mx+1)*scale,(h-my-mh+1)*scale,(mx+mw-1)*scale,(h-my-1)*scale,2.8*scale,(.91,.91,.90,1))
    for oi,opt in enumerate(opts):
     ry=my+3+oi*row_mh
     opt_key=('scene_mode_set',opt)
     is_hov=(getattr(s,'btn_hover',None)==(c.area.as_pointer(),opt_key))
     if is_hov:
      box(mx+2,ry,mw-4,row_mh,(.73,.82,.89,1))
     if opt==sc_mode:
      dcx,dcy,dr=mx+13,ry+row_mh*0.5,3.2
      poly([((dcx+math.cos(i*math.tau/14)*dr)*scale,(h-(dcy+math.sin(i*math.tau/14)*dr))*scale) for i in range(14)],(.04,.04,.04,1))
     text(mx+26,ry+3,opt,mw-30,(.03,.03,.03,1),size=11.5)
     hits.append((mx,ry,mx+mw,ry+row_mh,opt_key))
  else:
   clip_f=getattr(s,'clip_mode','All')
   used_imgs={n.image for m in bpy.data.materials if m.use_nodes and m.node_tree for n in m.node_tree.nodes if n.type=='TEX_IMAGE' and n.image}
   clip_list=[im for im in bpy.data.images if is_user_image(im) and s.clip_search.casefold() in im.name.casefold()
              and (clip_f=='All' or (clip_f=='Used' and im in used_imgs) or (clip_f=='Unused' and im not in used_imgs))]
   clip_rev=(getattr(s,'clip_sort','Alphabetical')=='Reverse')
   clip_list.sort(key=lambda im:im.name.casefold(),reverse=clip_rev)
   rows=[('clip',im.name,im) for im in clip_list]
   header_h=153
   row_h_cl=24
   total=len(rows)*row_h_cl
   s.left_limit=max(0,total-max(0,h-(header_h+4)))
   s.left_offset=min(s.left_offset,s.left_limit)
   box(3,header_h,w-17,max(0,h-header_h-3),TRAY_BACKGROUND)
   box(3,header_h,w-17,1,(.42,.42,.41,1));box(3,header_h,1,max(0,h-header_h-3),(.42,.42,.41,1))
   y=header_h+3-s.left_offset
   for kind,label,item in rows:
    if header_h-row_h_cl<=y<h:
     highlighted=(s.clip==item.name)
     if highlighted:
      box(4,y,w-19,row_h_cl-1,(.50,.63,.73,1))
     box(7,y+2,19,19,(.70,.70,.69,1))
     box(8,y+3,17,17,(.24,.24,.24,1))
     draw_clip(item,8,y+3,17,scale,h)
     label_x=31
     clean_lbl=re.sub(r'\s*\[Redshift[^\]]*\]$','',label)
     if not highlighted:
      plate_w=min(max(30,len(clean_lbl)*6.5+10),max(30,w-label_x-20))
      box(label_x-3,y+2,plate_w,19,(.67,.67,.66,1))
     text(label_x,y+4,clean_lbl,w-label_x-18,(.04,.04,.04,1),size=11.0)
     hits.append((4,y,w-15,min(h,y+row_h_cl-1),('clip',item.name)))
    y+=row_h_cl
   box(0,0,w,header_h,MANAGER_BACKGROUND)
   box(0,24,w,1,(.40,.40,.39,1))
   tab1_w=min(62,max(42,w*0.35))
   tab2_w=min(92,max(58,w-tab1_w-10))
   folder_tab(4,4,tab1_w,21,'Scene','scene',False)
   folder_tab(4+tab1_w+1,4,tab2_w,21,'Image Clips','clips',True)
   sort_val=getattr(s,'clip_sort','Alphabetical')
   sort_lbl='Alphabetical' if sort_val=='Alphabetical' else 'Reverse (Z-A)'
   list_w=min(46,max(30,w*0.26))
   mode_w=min(72,max(44,w-list_w-16))
   dropdown(5,28,list_w,'','left_sort_cycle',icon='list')
   dropdown(5+list_w+5,28,mode_w,getattr(s,'clip_mode','All'),'left_mode_cycle')
   dropdown(5,51,w-11,sort_lbl,'left_sort_cycle')
   box(4,75,w-8,1,(.52,.52,.51,1));box(4,76,w-8,1,(.80,.80,.79,1))
   dropdown(6,80,max(64,w-24),'All Layers','clip_noop',disabled=True)
   dropdown(5,103,max(64,w-42),'All Keywords','clip_noop')
   box(4,126,w-8,1,(.52,.52,.51,1));box(4,127,w-8,1,(.80,.80,.79,1))
   search_bar(5,130,w-11,s.clip_search,'clip_search','left_clear',s.searching=='clip_search')
   if not rows:text(8,header_h+8,'No matching image clips',w-24,(.20,.20,.20,1),size=11.0)
   scrollbar(header_h,s.left_offset,s.left_limit,h-3)
 elif c.area==s.shelf:
  # Softimage Top Shelf Row 1: Flat menus (Libraries, Create, Materials) + Grid icon + Dropdowns + Cycles Create
  x=4
  row1_items=[
   ('flat','Libraries','libraries',56),('flat','Create','create',44),('flat','Materials','menu',58),
   ('icon_dd','','layout',36),
   ('dd',s.filter,'filter',100),('dd',s.sort,'sort',104),
   ('dd',getattr(s,'layer_filter','All Layers'),'layers',92),
   ('dd',getattr(s,'keyword_filter','All Keywords'),'keywords',96),
   ('flat','Cycles Create','cycles_create',84),
  ]
  total_r1=sum(it[3]+3 for it in row1_items)
  fit_r1=min(1.0,(w-8)/max(1,total_r1))
  for kind,label,key,base_w in row1_items:
   iw=base_w*fit_r1
   if kind=='flat':
    flat_menu_item(x,3,iw,label,key,s.menu==key,hh=20)
   elif kind=='icon_dd':
    cur_lay=s.layout if s.layout in PREVIEW_SIZES else 'Medium'
    dropdown(x,3,iw,'',key,s.menu==key,hh=20,icon=cur_lay)
   else:
    is_dis=(key=='layers' and label=='All Layers')
    dropdown(x,3,iw,label,key,s.menu==key,hh=20,disabled=is_dis)
   x+=iw+3
  # Softimage Top Shelf Row 2: Crisp vector Softimage icon toolbar + dark Search + magnifying glass + C
  tb_x=4
  for ic_kind,ic_act in (('new_mat','new'),('dup_mat','duplicate'),('del_mat','delete'),('assign_mat','assign')):
   icon_btn(tb_x,26,21,20,ic_kind,('choice',ic_act),flat=True);tb_x+=22
  box(tb_x+2,28,1,16,(.46,.46,.45,1));box(tb_x+3,28,1,16,(.84,.84,.83,1));tb_x+=7
  for ic_kind,ic_act in (('select_users','select_users'),('refresh_mat','preview'),('ppg_wand','properties'),('help_q','help')):
   icon_btn(tb_x,26,21,20,ic_kind,('choice',ic_act),flat=True);tb_x+=22
  if w-tb_x>=86:
   sw_tot=min(148,max(82,w-tb_x-12))
   search_bar(tb_x+6,26,sw_tot,s.search,'find',('choice','clear'),s.searching=='search')
  # Softimage Top Shelf Row 3: Compact All / Favorites folder tabs
  box(0,68,w,1,(.42,.42,.41,1))
  folder_tab(4,49,38,20,'All','all',not s.favorite)
  folder_tab(43,49,70,20,'Favorites','favorites',s.favorite)
  # Compute materials & groups before drawing Row 4 library tab header so count is exact
  mats=materials(c.scene,s);groups={}
  for m in mats:groups.setdefault(library_key(m) or 'DefaultLib',[]).append(m)
  s.material_order=[mat.as_pointer() for items in groups.values() for mat in items]
  primary_lib=next(iter(groups.keys()),'DefaultLib')
  lib_tab_lbl=f'{primary_lib} ({len(mats)})' if s.library is None else f'{(bpy.path.basename(s.library) or "DefaultLib")} ({len(mats)})'
  # Row 4: Softimage DefaultLib (N) tab sitting flush atop the inset material tray
  grid_top=92
  box(4,grid_top,w-19,max(0,h-grid_top-2),TRAY_BACKGROUND)
  box(4,grid_top,w-19,1,(.42,.42,.41,1));box(4,grid_top,1,max(0,h-grid_top-2),(.42,.42,.41,1))
  box(4,h-3,w-19,1,(.84,.84,.83,1))
  folder_tab(4,71,max(106,min(180,len(lib_tab_lbl)*7.2+20)),22,lib_tab_lbl,'library_scope',is_active=True,bold_active=True)
  size=min(PREVIEW_SIZES.get(s.layout,64),max(0,w-42))
  card_width=size+14 if size else max(1,w-24)
  card_height=size+22 if size else 22
  columns=max(1,int((w-24)//(card_width+6))) if size else 1
  total_height=sum((0 if gi==0 else 22)+((len(items)+columns-1)//columns)*(card_height+6)
                   for gi,items in enumerate(groups.values()))
  s.limit=max(0,grid_top+10+total_height-h)
  s.offset=min(s.offset,s.limit)
  s.shelf_neighbors={}
  section_top=6
  for gi,items in enumerate(groups.values()):
   if gi>0:section_top+=22
   keys=[mat.as_pointer() for mat in items]
   for index,key in enumerate(keys):
    if index>=columns:s.shelf_neighbors[key,'UP_ARROW']=keys[index-columns]
    if index+columns<len(keys):s.shelf_neighbors[key,'DOWN_ARROW']=keys[index+columns]
    elif (index//columns+1)*columns<len(keys):s.shelf_neighbors[key,'DOWN_ARROW']=keys[-1]
    if key==s.reveal_material:
     top=section_top+(index//columns)*(card_height+6)
     s.offset=reveal_offset(s.offset,top,card_height,h-grid_top,s.limit)
   section_top+=((len(items)+columns-1)//columns)*(card_height+6)
  s.reveal_material=None
  y=grid_top+6-s.offset
  for gi,(group,items) in enumerate(groups.items()):
   if gi>0:
    if y>=grid_top-2:text(10,y,group+' ('+str(len(items))+')',w-28,(.08,.08,.08,1),size=11.0,bold=True)
    y+=22
   for index,mat in enumerate(items):
    row,col=divmod(index,columns)
    x=10+col*(card_width+6)
    top=y+row*(card_height+6)
    if grid_top-card_height<=top<h:
     key=mat.as_pointer()
     is_used=bool(any(usage_rows(c.scene,mat)))
     is_sel=(key==s.current or key in s.selected)
     if size:
      ax,ay=x+7,top+2
      shaderball(mat,ax,ay,size,show_badge=is_used)
      if is_sel:
       # Authentic Softimage crisp WHITE border around selected apple + solid WHITE name plate underneath
       ox,oy,os=ax-2,ay-2,size+4
       box(ox,oy,os,2,(1,1,1,1));box(ox,oy+os-2,os,2,(1,1,1,1))
       box(ox,oy,2,os,(1,1,1,1));box(ox+os-2,oy,2,os,(1,1,1,1))
       box(ox,oy+os,os,18,(1,1,1,1))
       text(ox+2,oy+os+2,mat.name,os-4,(.03,.03,.03,1),size=11.0,center=True)
      else:
       # Frameless apple tile: centered dark label directly on the gray tray!
       text(x,top+size+5,mat.name,card_width,(.04,.04,.04,1),size=11.0,center=True)
     else:
      if is_sel:box(x,top,card_width,20,(1,1,1,1))
      text(x+4,top+3,mat.name,card_width-8,(.04,.04,.04,1),size=11.0)
     hits.append((x,top,x+card_width,min(h,top+card_height),('select',key)))
   y+=((len(items)+columns-1)//columns)*(card_height+6)
  # Mask scrolled tiles that slide above grid_top cleanly under the chrome header
  box(0,0,w,grid_top,MANAGER_BACKGROUND)
  box(4,grid_top,w-19,1,(.42,.42,.41,1))
  # Re-draw top shelf chrome over the mask so scrolled tiles never bleed into tabs/menus
  x=4
  for kind,label,key,base_w in row1_items:
   iw=base_w*fit_r1
   if kind=='flat':flat_menu_item(x,3,iw,label,key,s.menu==key,hh=20)
   elif kind=='icon_dd':dropdown(x,3,iw,'',key,s.menu==key,hh=20,icon=s.layout if s.layout in PREVIEW_SIZES else 'Medium')
   else:dropdown(x,3,iw,label,key,s.menu==key,hh=20,disabled=(key=='layers' and label=='All Layers'))
   x+=iw+3
  tb_x=4
  for ic_kind,ic_act in (('new_mat','new'),('dup_mat','duplicate'),('del_mat','delete'),('assign_mat','assign')):
   icon_btn(tb_x,26,21,20,ic_kind,('choice',ic_act),flat=True);tb_x+=22
  box(tb_x+2,28,1,16,(.46,.46,.45,1));box(tb_x+3,28,1,16,(.84,.84,.83,1));tb_x+=7
  for ic_kind,ic_act in (('select_users','select_users'),('refresh_mat','preview'),('ppg_wand','properties'),('help_q','help')):
   icon_btn(tb_x,26,21,20,ic_kind,('choice',ic_act),flat=True);tb_x+=22
  if w-tb_x>=86:
   sw_tot=min(148,max(82,w-tb_x-12))
   search_bar(tb_x+6,26,sw_tot,s.search,'find',('choice','clear'),s.searching=='search')
  box(0,68,w,1,(.42,.42,.41,1))
  folder_tab(4,49,38,20,'All','all',not s.favorite)
  folder_tab(43,49,70,20,'Favorites','favorites',s.favorite)
  folder_tab(4,71,max(106,min(180,len(lib_tab_lbl)*7.2+20)),22,lib_tab_lbl,'library_scope',is_active=True,bold_active=True)
  if not mats:text(12,grid_top+8,'No matching materials',w-30,(.15,.15,.15,1),size=11.0)
  scrollbar(grid_top,s.offset,s.limit,h-2)
  if s.menu:
   anchor=next((hit for hit in reversed(hits) if hit[4]==s.menu),None)
   if anchor is None:
    s.menu=None
    s.hits[c.area.as_pointer()]=hits
    return
   popup_top=anchor[3]+1
   choices=menu_choices(s)
   if s.menu=='layout':
    # Authentic Softimage compact icon-only ball-size popup (List, Small 4x4, Medium 3x3, Large 2x2)
    pw=38
    row_h=24
    ph=len(choices)*row_h+6
    px=min(anchor[0],w-pw-3)
    rounded(px*scale,(h-popup_top-ph)*scale,(px+pw)*scale,(h-popup_top)*scale,4*scale,(.12,.12,.12,1))
    rounded((px+1)*scale,(h-popup_top-ph+1)*scale,(px+pw-1)*scale,(h-popup_top-1)*scale,3*scale,(.87,.87,.86,1))
    for row,(label,value) in enumerate(choices):
     top=popup_top+3+row*row_h
     key=('choice',value)
     is_sel=(isinstance(value,tuple) and getattr(s,value[0])==value[1])
     is_hov=(s.menu_hover==key)
     sq_x,sq_y,sq_w,sq_h=px+6,top+2,26,20
     if is_hov:
      box(sq_x-2,sq_y-1,sq_w+4,sq_h+2,(.50,.63,.73,1))
     elif is_sel:
      bevel_box(sq_x-1,sq_y-1,sq_w+2,sq_h+2,(.74,.74,.73,1),hi=(.42,.42,.41,1),lo=(.92,.92,.91,1))
     else:
      box(sq_x,sq_y,sq_w,sq_h,(.78,.78,.77,1))
     draw_view_mode_icon(sq_x+6,sq_y+3,label)
     hits.append((px+2,top,px+pw-2,top+row_h,key))
   else:
    width=min(230,w-6)
    x=min(anchor[0],w-width-3)
    count=menu_rows(s,h-popup_top+25)
    s.menu_scroll=min(s.menu_scroll,len(choices)-count)
    box(x,popup_top,width,count*22+4,(.24,.25,.26,1))
    for row,(label,value) in enumerate(choices[s.menu_scroll:s.menu_scroll+count]):
     top=popup_top+2+row*22
     key=('choice',value)
     if s.menu_hover==key:box(x+2,top,width-4,21,(.50,.63,.73,1))
     else:box(x+2,top,width-4,21,(.78,.78,.77,1))
     if isinstance(value,tuple) and getattr(s,value[0])==value[1]:
      box(x+7,top+8,4,4,(.14,.32,.44,1))
     text(x+17,top+3,label,width-22,(.04,.04,.04,1),size=11.0)
     hits.append((x+2,top,x+width-2,top+21,key))
 elif c.area.type=='VIEW_3D' or viewport:
  mat=active(s)
  if s.tab!='Render Tree':text(12,10,s.tab+(' - '+mat.name if mat else ''))
  if s.tab=='Image Clips' and s.clip and (clip:=bpy.data.images.get(s.clip)):
   text(12,33,f'{clip.name}  ({clip.size[0]} x {clip.size[1]})',w-110)
   button(w-98,30,86,'Edit Clip PPG',('open_clip_ppg',clip.name))
   size=min(w-24,h-86,360)
   if size>0:
    backdrop(12,58,size)
    if not draw_clip(clip,12,58,size,scale,h):text(18,64,'Preview unavailable',size-12)
  elif s.tab=='Render Tree':
   box(0,28,w,max(0,h-28-(0 if viewport else 24)),CANVAS_BACKGROUND)
   from material_schematic import draw_graph
   dock=min(330,w*.30) if viewport and s.browser_open and w>=480 and h>=105 else 0
   draw_graph(s,mat,w,h,scale,box,rounded,text,hits,draw_clip,left=dock)
   if dock:draw_node_dock(s,dock,h,box,text,button,hits,node_ball)
   if getattr(s,'graph_show_map',True):
    draw_birds_eye(w,h,dock,box,hits)
   # Authentic Softimage Render Tree top toolbar (single cohesive bar)
   box(0,0,w,28,MANAGER_BACKGROUND)
   box(0,0,w,1,(.85,.85,.84,1))
   box(0,27,w,1,(.42,.42,.41,1))
   rx=6
   for m_lbl,m_key,m_w,m_on in (
    ('Show',('graph_show',),38,s.graph_show=='Show'),
    ('Tools',('graph_tools',),38,s.graph_show=='Tools'),
    ('Nodes',('viewport_nodes',),42,False),
    ('Clips',('viewport_clips',),34,False),
    ('Compounds',('graph_compounds',),78,s.graph_show=='Compounds'),
    ('User Tools',('graph_user_tools',),70,s.graph_show=='User Tools'),
   ):
    if rx+m_w<w-16:
     flat_menu_item(rx,4,m_w,m_lbl,m_key,m_on,hh=20);rx+=m_w+2
   if viewport and rx+58<w:
    flat_menu_item(rx,4,54,'Browser',('browser_toggle',),bool(dock),hh=20);rx+=56
   # 4 compact Softimage recessed Memo Slots
   if rx+48<w:
    rx+=4
    memos=getattr(s,'graph_memos',{})
    for slot in range(4):
     has_m=slot in memos
     bevel_box(rx,4,10,20,(.74,.78,.80,1) if has_m else (.63,.63,.62,1),hi=(.45,.45,.44,1),lo=(.83,.83,.82,1),border=(.40,.40,.39,1))
     hits.append((rx,4,rx+10,24,('graph_memo',slot)))
     rx+=11
   # 4 crisp Softimage Render Tree icon buttons (Update Ball, Apple/Thumbnails, Frame All Back Arrow, Help/Edit)
   if rx+92<w:
    rx+=5
    icon_btn(rx,4,21,20,'rt_update',('compact_act','UPDATE_BALL'),flat=True);rx+=22
    icon_btn(rx,4,21,20,'rt_apple',('compact_act','THUMBNAILS'),on=not getattr(s,'graph_thumbnails',True),flat=True);rx+=22
    icon_btn(rx,4,21,20,'rt_back',('compact_act','FRAME_ALL'),flat=True);rx+=22
    rx+=4
    icon_btn(rx,4,20,20,'help_q',('graph_help',),flat=True);rx+=24
   # Softimage recessed material/node selector pill + Edit + New ▾
   if w-rx>=118:
    pill_w=min(180,max(44,w-rx-100))
    rounded(rx*scale,(h-22)*scale,(rx+pill_w)*scale,(h-6)*scale,7*scale,(.44,.44,.43,1))
    rounded((rx+1)*scale,(h-21)*scale,(rx+pill_w-1)*scale,(h-7)*scale,6*scale,(.57,.57,.56,1))
    # Active material / node name inside subtle pill + right circle dropdown indicator
    pill_lbl=''
    if mat and mat.node_tree:
     act_n=mat.node_tree.nodes.active
     if act_n and act_n.select:
      pill_lbl=act_n.label or act_n.name
    if pill_lbl:
     text(rx+8,7,pill_lbl,pill_w-26,(.15,.15,.15,1),size=10.5)
    # Small circular down-arrow button at right end of pill
    pcx,pcy=rx+pill_w-9,14
    poly([((pcx+math.cos(i*math.tau/14)*5.5)*scale,(h-pcy+math.sin(i*math.tau/14)*5.5)*scale) for i in range(14)],(.72,.72,.71,1))
    tri_down(pcx,pcy+0.5,(.40,.40,.39,1),2.4)
    hits.append((rx,5,rx+pill_w,23,('graph_edit_active',)))
    rx+=pill_w+5
    button(rx,4,36,'Edit',('graph_edit_active',),hh=20);rx+=39
    dropdown(rx,4,52,'New',('viewport_nodes',),hh=20)
   if s.graph_show in {'Show','Tools','Compounds','User Tools'}:
    menu_keys={'Show':('SHOW',6,176),'Tools':('TOOLS',46,176),'Compounds':('COMPOUNDS',162,202),'User Tools':('USER_TOOLS',232,208)}
    m_code,mx,mw=menu_keys[s.graph_show]
    entries=[(act,lbl) for act,lbl in COMPACT_MENUS[m_code] if viewport or act not in {'CLEAR','BROWSER'}]
    mx=min(mx,max(4,w-mw-4))
    mh=len(entries)*22+4
    box(mx,28,mw,mh,(.24,.25,.26,1))
    for idx,(act,lbl) in enumerate(entries):
     ry=30+idx*22
     ck=('compact_act',act)
     is_hov=(getattr(s,'btn_hover',None)==(c.area.as_pointer(),ck))
     box(mx+2,ry,mw-4,21,(.50,.63,.73,1) if is_hov else (.78,.78,.77,1))
     text(mx+10,ry+3,lbl,mw-16,(.04,.04,.04,1),size=11.0)
     hits.append((mx+2,ry,mx+mw-2,ry+21,ck))
   if viewport and getattr(s,'browser_drag',None) and getattr(s,'browser_pointer',None):
    from render_tree import NODE_CATEGORIES
    label=next((label for _,entries in NODE_CATEGORIES for label,key in entries if key==s.browser_drag),'')
    px,py=s.browser_pointer
    if dock<=px<w and 28<=py<h:
     width=min(170,w-px-8)
     if width>=24:
      box(px+8,py, width,23,(.91,.94,.95,1))
      text(px+12,py+3,label,width-8)
  elif not mat:text(12,44,'Selection list is empty')
  elif s.tab=='Who Uses?':
   y=44
   for obj,label,material in usage_rows(c.scene,mat):
    selected = bool(material and CLUSTER_SELECTION == (c.scene, obj, material))
    button(12,y,w-25,label,('usage',obj.name,material.name if material else ''),selected)
    y+=26
   if y==44:text(12,y,'No objects in this scene use this material')
  elif s.tab=='Texture Layers':
   names=sorted({layer.name for obj in users(c.scene,mat)
                 for layer in getattr(obj.data,'uv_layers',())})
   for index,name in enumerate(names):
    if 44+index*24<h-47:text(12,44+index*24,name,w-24)
   if not names:text(12,44,'No UV layers on objects using this material',w-24)
  elif s.tab=='Image Clips':
   nodes=mat.node_tree.nodes if mat.use_nodes else []
   images=list(dict.fromkeys(n.image for n in nodes if n.type=='TEX_IMAGE' and n.image))
   for i,image in enumerate(images):text(12,44+i*24,image.name,w-24)
   if not images:text(12,44,'No image texture nodes in this material')
 if c.area==s.bottom and not viewport:
  box(0,h-24,w,24,(.66,.66,.65,1))
  box(0,h-24,w,1,(.42,.42,.41,1))
  x=6
  for label,width in zip(VIEWS,(84,96,80,76)):
   width*=min(1,(w-12)/342)
   folder_tab(x,h-24,width,21,label,('view',label),is_active=(s.tab==label),bottom_tab=True,bold_active=True)
   x+=width+1
  if s.tab=='Render Tree' and c.area.type=='NODE_EDITOR':
   button(x+4,h-22,min(116,max(0,w-x-8)),'Compact View',('native_graph',False),hh=19)
 if c.area==s.bottom and getattr(s,'connect_picker',None):
  draw_connect_picker(s,w,h-(0 if viewport else 25),box,text,hits)
 s.hits[c.area.as_pointer()]=hits

def draw_connect_picker(s,w,h,box,text,hits):
 _,inputs,px,py=s.connect_picker
 row_height=20
 count=min(len(inputs),max(1,int((h-58)/row_height)))
 width=min(240,w)
 height=24+row_height*count
 x=max(0,min(px,w-width))
 y=max(28,min(py,h-height))
 s.connect_scroll=max(0,min(s.connect_scroll,len(inputs)-count))
 box(x,y,width,height,(.24,.25,.26,1))
 box(x+1,y+1,width-2,height-2,(.87,.87,.87,1))
 box(x+1,y+1,width-2,21,(.72,.73,.73,1))
 text(x+9,y+3,'Connect To',width-32)
 if count<len(inputs):
  text(x+width-48,y+3,f'{s.connect_scroll+1}/{len(inputs)}',44)
 for index,(label,identifier,color,enabled) in enumerate(inputs[s.connect_scroll:s.connect_scroll+count]):
  top=y+22+row_height*index
  hovered=enabled and s.connect_hover==identifier
  if hovered:
   box(x+2,top,width-4,row_height,(.05,.36,.69,1))
  box(x+10,top+6,4,8,color)
  fg=(1,1,1,1) if hovered else (.05,.05,.05,1) if enabled else (.39,.39,.39,1)
  text(x+21,top+2,label,width-26,fg)
  if enabled:
   hits.append((x+2,top,x+width-2,top+row_height,('connect_choice',identifier)))

class Input(bpy.types.Operator):
 bl_idname='openxsi.material_manager_input';bl_label='Material Manager Input'
 viewport:bpy.props.BoolProperty(options={'SKIP_SAVE'})
 def invoke(self,c,event):
  self.window=c.window.as_pointer()
  self.pane=c.area.as_pointer() if self.viewport else None
  s=viewport_graph(c) if self.viewport else state(c)
  self.session=s.session
  c.window_manager.modal_handler_add(self)
  return {'RUNNING_MODAL'}
 def modal(self,c,event):
  s=VIEWPORT_GRAPHS.get((self.window,self.pane)) if self.viewport else STATES.get(self.window)
  if not s or s.session is not self.session:return {'FINISHED'}
  if self.viewport:
   pane=next((a for a in c.screen.areas if a.as_pointer()==self.pane),None) if c.screen else None
   if not pane or pane.ui_type!='ShaderNodeTree':
    VIEWPORT_GRAPHS.pop((self.window,self.pane),None)
    return {'FINISHED'}
   if s.native_graph:return {'PASS_THROUGH'}
   sync_viewport_material(s)
  area=next((a for a in [s.left,s.shelf,s.bottom] if a and a.x<=event.mouse_x<a.x+a.width and a.y<=event.mouse_y<a.y+a.height),None)
  picker=getattr(s,'connect_picker',None)
  clip_drag=getattr(s,'clip_wire_drag',None)
  if picker or clip_drag:
   region=next((r for r in s.bottom.regions if r.type=='WINDOW'),None)
   scale=c.preferences.system.ui_scale or 1
   key=None
   if region:
    x=(event.mouse_x-region.x)/scale
    y=(region.y+region.height-event.mouse_y)/scale
    if area==s.bottom:
     key=next((key for l,t,r,b,key in reversed(s.hits.get(area.as_pointer(),[]))
               if l<=x<=r and t<=y<b),None)
   mat=active(s)
   cancel=not region or not mat or event.type=='WINDOW_DEACTIVATE' or (
    event.type in {'ESC','RIGHTMOUSE'} and event.value=='PRESS')
   if picker:
    source_args,_,_,_=picker
    choice=key[1] if key and key[0]=='connect_choice' else None
    if cancel or mat.name!=source_args[0]:
     s.connect_picker=None
    elif event.type=='MOUSEMOVE':
     s.connect_hover=choice
    elif event.type in {'WHEELUPMOUSE','WHEELDOWNMOUSE'}:
     s.connect_scroll+=-1 if event.type=='WHEELUPMOUSE' else 1
     s.connect_hover=None
    elif event.type=='LEFTMOUSE' and event.value=='PRESS':
     s.connect_picker=None
     if choice:
      with c.temp_override(window=s.window,area=area,region=region):
       bpy.ops.openxsi.material_wire(material=source_args[0],source_node=source_args[1],
            source_port=source_args[2],target_node=choice[0],target_port=choice[1])
   else:
    material_name,source_name,image_name,_=clip_drag
    if cancel or mat.name!=material_name:
     s.clip_wire_drag=None
    elif event.type=='MOUSEMOVE':
     s.clip_wire_drag=(material_name,source_name,image_name,(x,y))
    elif event.type=='LEFTMOUSE' and event.value=='RELEASE':
     s.clip_wire_drag=None
     if key and key[0] in {'clip_input','graph_node'}:
      from material_schematic import node_for_role
      node=mat.node_tree.nodes.get(key[1]) if key[0]=='clip_input' else node_for_role(mat,key[1])
      if node and node.type=='TEX_IMAGE' and key[1]!='clip' and not key[1].startswith('clip:'):
       with c.temp_override(window=s.window,area=area,region=region):
        bpy.ops.openxsi.material_clip_wire(material=material_name,target_node=node.name,image=image_name)
   s.bottom.tag_redraw()
   return {'RUNNING_MODAL'}
  if getattr(s,'pending_clips_menu',False):
   if event.type=='WINDOW_DEACTIVATE' or (event.type in {'ESC','RIGHTMOUSE'} and event.value=='PRESS'):
    s.pending_clips_menu=False
    return {'RUNNING_MODAL'}
   if event.type=='LEFTMOUSE' and event.value=='RELEASE':
    s.pending_clips_menu=False
    if area==s.bottom and s.tab=='Render Tree' and not s.native_graph:
     region=next((r for r in area.regions if r.type=='WINDOW'),None)
     if region:
      scale=c.preferences.system.ui_scale or 1
      x=(event.mouse_x-region.x)/scale
      y=(region.y+region.height-event.mouse_y)/scale
      if any(key==('viewport_clips',) and l<=x<=r and t<=y<=b
             for l,t,r,b,key in s.hits.get(area.as_pointer(),[])):
       with c.temp_override(window=s.window,area=area,region=region):
        bpy.ops.wm.call_menu(name='OPENXSI_MT_render_tree_clips')
    return {'RUNNING_MODAL'}
  pan_drag=getattr(s,'graph_pan_drag',None)
  if pan_drag:
   start_x,start_y,dx,dy,button,multiplier=pan_drag
   if event.type==button and event.value=='RELEASE' or event.type=='WINDOW_DEACTIVATE':
    s.graph_pan_drag=None
   elif event.type=='MOUSEMOVE':
    scale=c.preferences.system.ui_scale or 1
    s.graph_pan=(dx+(event.mouse_x-start_x)*multiplier/scale,
                 dy-(event.mouse_y-start_y)*multiplier/scale)
    s.bottom.tag_redraw()
   return {'RUNNING_MODAL'}
  browser_drag=getattr(s,'browser_drag',None)
  if browser_drag:
   if (event.type in {'ESC','RIGHTMOUSE'} and event.value=='PRESS') or event.type=='WINDOW_DEACTIVATE':
    s.browser_drag=None
    s.bottom.tag_redraw()
    return {'RUNNING_MODAL'}
   if event.type=='LEFTMOUSE' and event.value=='RELEASE':
    s.browser_drag=None
    s.bottom.tag_redraw()
    if area==s.bottom:
     region=next((r for r in area.regions if r.type=='WINDOW'),None)
     if region:
      scale=c.preferences.system.ui_scale or 1
      x=(event.mouse_x-region.x)/scale
      y=(region.y+region.height-event.mouse_y)/scale
      target=next((key for l,t,r,b,key in reversed(s.hits.get(area.as_pointer(),[])) if l<=x<=r and t<=y<=b),None)
      socket=target[1] if target and target[0]=='graph_port' and not target[1].is_output else None
      if 0<=x<region.width/scale and 28<=y<region.height/scale and (target is None or socket is not None):
       with c.temp_override(window=s.window,area=area,region=region):
        if bpy.ops.openxsi.render_tree_add_node.poll():
         if socket is None:
          bpy.ops.openxsi.render_tree_add_node(node_type=browser_drag,drop=True,canvas_position=(x,y))
         else:
          bpy.ops.openxsi.render_tree_add_node(node_type=browser_drag,input_node=socket.node.name,
                                             input_socket=socket.identifier)
    return {'RUNNING_MODAL'}
   if event.type=='MOUSEMOVE':
    region=next((r for r in s.bottom.regions if r.type=='WINDOW'),None)
    if region:
     scale=c.preferences.system.ui_scale or 1
     s.browser_pointer=((event.mouse_x-region.x)/scale,
                        (region.y+region.height-event.mouse_y)/scale)
     s.bottom.tag_redraw()
    return {'RUNNING_MODAL'}
  tail=getattr(s,'pending_wire_end',None)
  if tail:
   material_name,source,target,start_x,start_y=tail
   if event.type=='WINDOW_DEACTIVATE' or (event.type in {'ESC','RIGHTMOUSE'} and event.value=='PRESS') or (event.type=='LEFTMOUSE' and event.value=='RELEASE'):
    s.pending_wire_end=None
    return {'RUNNING_MODAL'}
   if event.type=='MOUSEMOVE':
    scale=c.preferences.system.ui_scale or 1
    if max(abs(event.mouse_x-start_x),abs(event.mouse_y-start_y))>=4*scale:
     s.pending_wire_end=None
     region=next((r for r in s.bottom.regions if r.type=='WINDOW'),None)
     mat=active(s)
     if region and mat and mat.name==material_name:
      with c.temp_override(window=s.window,area=s.bottom,region=region):
       result=bpy.ops.openxsi.material_wire(material=material_name,source_node=source.node.name,
              source_port=source.identifier,target_node=target.node.name,target_port=target.identifier,
              disconnect='LINK')
      if result=={'FINISHED'}:
       s.graph_wire=(source,((event.mouse_x-region.x)/scale,(region.y+region.height-event.mouse_y)/scale))
       s.bottom.tag_redraw()
    return {'RUNNING_MODAL'}
  if s.graph_wire:
   source,_=s.graph_wire
   region=next((r for r in s.bottom.regions if r.type=='WINDOW'),None)
   cancel=(event.type in {'ESC','RIGHTMOUSE'} and event.value=='PRESS') or event.type=='WINDOW_DEACTIVATE'
   released=event.type=='LEFTMOUSE' and event.value=='RELEASE'
   if cancel or released:s.graph_wire=None
   if region and (event.type=='MOUSEMOVE' or released):
    scale=c.preferences.system.ui_scale or 1
    x=(event.mouse_x-region.x)/scale
    y=(region.y+region.height-event.mouse_y)/scale
    if not released:s.graph_wire=(source,(x,y))
    elif area==s.bottom:
     key=next((hit[4] for hit in reversed(s.hits.get(area.as_pointer(),[]))
               if hit[0]<=x<=hit[2] and hit[1]<=y<=hit[3]),None)
     target=key[1] if isinstance(key,tuple) and key[0]=='graph_port' else None
     mat=active(s)
     if mat and target and not target.is_output:
      with c.temp_override(window=s.window,area=area,region=region):
       bpy.ops.openxsi.material_wire(material=mat.name,source_node=source.node.name,source_port=source.identifier,
                                    target_node=target.node.name,target_port=target.identifier)
     elif mat and isinstance(key,tuple) and key[0]=='graph_node':
      from material_schematic import node_for_role, connect_menu_inputs
      role=key[1]
      node=node_for_role(mat,role) if role!='clip' and not role.startswith('clip:') else None
      if node:
       inputs=[]
       for name,identifier,color,enabled in connect_menu_inputs(source,node):
        inputs.append((name,(node.name,identifier),color,enabled))
       if role=='lambert':
        adapter=mat.node_tree.nodes.get('Group')
        for name,identifier,color,enabled in connect_menu_inputs(source,adapter):
         inputs.append(('Transparency',(adapter.name,identifier),color,enabled))
       if inputs:
        s.connect_picker=((mat.name,source.node.name,source.identifier),inputs,x,y)
        s.connect_hover=None
        s.connect_scroll=0
   s.bottom.tag_redraw()
   return {'RUNNING_MODAL'}
  if getattr(s,'pending_shader_menu',False) and event.type=='LEFTMOUSE' and event.value=='RELEASE':
   s.pending_shader_menu=False
   if area==s.shelf and not s.menu:
    mat_dbl=active(s)
    if mat_dbl is not None:
     def _open_mat_dbl():
      try:
       import shader_node_ppg
       shader_node_ppg.open_node_ppg(bpy.context,mat_dbl)
      except Exception:pass
      return None
     bpy.app.timers.register(_open_mat_dbl,first_interval=.03)
   return {'RUNNING_MODAL'}
  if s.graph_drag:
   if event.type=='LEFTMOUSE' and event.value=='RELEASE':
    s.graph_drag=None
    return {'RUNNING_MODAL'}
   if event.type=='MOUSEMOVE':
    start_x,start_y,offsets=s.graph_drag
    scale=c.preferences.system.ui_scale or 1
    if max(abs(event.mouse_x-start_x),abs(event.mouse_y-start_y))<=4*scale and s.last_node_click:
     return {'RUNNING_MODAL'}
    s.last_node_click=None
    scale*=getattr(s,'graph_zoom',1)
    for role,(dx,dy) in offsets.items():
     s.graph_offsets[role]=(dx+(event.mouse_x-start_x)/scale,dy-(event.mouse_y-start_y)/scale)
    s.bottom.tag_redraw()
    return {'RUNNING_MODAL'}
  if s.scroll_drag:
   drag_area,start,thumb,grab=s.scroll_drag
   if event.type=='LEFTMOUSE' and event.value=='RELEASE':
    s.scroll_drag=None
    return {'RUNNING_MODAL'}
   if event.type=='MOUSEMOVE':
    region=next((r for r in drag_area.regions if r.type=='WINDOW'),None)
    if region:
     scale=c.preferences.system.ui_scale or 1
     pointer=(region.y+region.height-event.mouse_y)/scale
     field,limit=('left_offset',s.left_limit) if drag_area==s.left else ('offset',s.limit)
     setattr(s,field,scroll_offset(pointer,start,region.height/scale,thumb,grab,limit))
     drag_area.tag_redraw()
    return {'RUNNING_MODAL'}
  if s.graph_show and event.value=='PRESS' and event.type=='ESC':
   s.graph_show=False;s.bottom.tag_redraw()
   return {'RUNNING_MODAL'}
  if getattr(s,'scene_mode_menu',False) and event.value=='PRESS' and (event.type=='ESC' or (area!=s.left and event.type in {'LEFTMOUSE','RIGHTMOUSE'})):
   s.scene_mode_menu=False;s.left.tag_redraw()
   return {'RUNNING_MODAL'}
  if s.menu and event.value=='PRESS' and (event.type=='ESC' or area!=s.shelf and event.type in {'LEFTMOUSE','RIGHTMOUSE'}):
   s.menu=None;s.shelf.tag_redraw()
   return {'RUNNING_MODAL'}
  if s.searching and event.value=='PRESS':
   field=s.searching
   if event.type in {'RET','NUMPAD_ENTER','ESC','LEFTMOUSE','RIGHTMOUSE'}:
    s.searching=False
   elif event.type=='BACK_SPACE':
    setattr(s,field,getattr(s,field)[:-1])
   elif event.unicode and event.unicode.isprintable() and not (event.ctrl or event.alt):
    setattr(s,field,getattr(s,field)+event.unicode)
   if field=='browser_query':
    s.browser_offset=0;s.bottom.tag_redraw()
   elif field in {'clip_search','scene_search'}:
    s.left_offset=0;s.left.tag_redraw()
   else:
    s.offset=0;s.shelf.tag_redraw()
   if event.type not in {'LEFTMOUSE','RIGHTMOUSE'}:return {'RUNNING_MODAL'}
  if not area or area.type not in {'VIEW_3D','NODE_EDITOR'}:return {'PASS_THROUGH'}
  region=next((r for r in area.regions if r.type=='WINDOW'),None)
  if not region:return {'PASS_THROUGH'}
  scale=c.preferences.system.ui_scale or 1;x=(event.mouse_x-region.x)/scale;y=(region.y+region.height-event.mouse_y)/scale
  if not (0<=x<=region.width/scale and 0<=y<=region.height/scale):return {'PASS_THROUGH'}
  if area==s.bottom and s.tab=='Render Tree' and not s.native_graph and event.value=='PRESS' and event.type in {'LEFTMOUSE','MIDDLEMOUSE','RIGHTMOUSE'}:
   control=next((hit[4] for hit in reversed(s.hits.get(area.as_pointer(),[]))
                 if hit[0]<=x<=hit[2] and hit[1]<=y<=hit[3]),None)
   if isinstance(control,tuple) and control[0]=='graph_memo':
    from material_schematic import graph_view
    if not hasattr(s,'graph_memos'):s.graph_memos={}
    slot=control[1]
    if event.type=='RIGHTMOUSE':
     s.graph_memos.pop(slot,None)
    elif event.type=='MIDDLEMOUSE' and (slot not in s.graph_memos or event.ctrl):
     s.graph_memos[slot]=graph_view(s)
    elif event.type=='LEFTMOUSE' and slot in s.graph_memos:
     zoom,dx,dy=s.graph_memos[slot]
     s.graph_zoom,s.graph_pan=zoom,(dx,dy)
    area.tag_redraw()
    return {'RUNNING_MODAL'}
  if self.viewport and event.value=='PRESS' and event.type=='TAB' and not (event.ctrl or event.alt or event.shift):
   with c.temp_override(window=s.window,area=area,region=region):
    if bpy.ops.openxsi.render_tree_search_nodes.poll():
     bpy.ops.openxsi.render_tree_search_nodes('INVOKE_DEFAULT')
   return {'RUNNING_MODAL'}
  if self.viewport and event.value=='PRESS' and event.type=='F' and event.ctrl:
   s.browser_open=True
   s.searching='browser_query'
   area.tag_redraw()
   return {'RUNNING_MODAL'}
  if area==s.bottom and s.tab=='Render Tree' and (self.viewport or not s.native_graph) and event.type=='DEL' and event.value=='PRESS':
   material=active(s)
   if material:
    clip=getattr(s,'graph_clip',None)
    with c.temp_override(window=s.window,area=area,region=region):
     bpy.ops.openxsi.delete_graph_nodes(material=material.name,
                                      clip_role=clip[1] if clip and clip[0]==material.as_pointer() else '')
    s.graph_clip=None
    s.last_node_click=None
    s.hits.pop(area.as_pointer(),None)
    area.tag_redraw()
   return {'RUNNING_MODAL'}
  if self.viewport and event.type in {'WHEELUPMOUSE','WHEELDOWNMOUSE'} and any(
      key==('browser_body',) and left<=x<=right and top<=y<=bottom_edge
      for left,top,right,bottom_edge,key in s.hits.get(area.as_pointer(),[])):
   step=1 if event.type=='WHEELDOWNMOUSE' else -1
   s.browser_offset=max(0,min(s.browser_limit,s.browser_offset+step))
   area.tag_redraw()
   return {'RUNNING_MODAL'}
  if self.viewport:
   from material_schematic import graph_view
   viewport_width,viewport_height=region.width/scale,region.height/scale
   if event.value=='PRESS' and event.type=='A' and event.ctrl:
    from material_schematic import node_for_role
    mat=active(s)
    if mat and mat.node_tree:
     roles={hit[4][1] for hit in s.hits.get(area.as_pointer(),[])
            if hit[4][0]=='graph_node' and hit[4][1]!='clip' and not hit[4][1].startswith('clip:')}
     selected={node_for_role(mat,role) for role in roles}
     for node in mat.node_tree.nodes:node.select=node in selected
     s.graph_clip=None
     area.tag_redraw()
    return {'RUNNING_MODAL'}
   if event.value=='PRESS' and event.type in {'A','F'} and not (event.ctrl or event.shift or event.alt):
    frame_compact_graph(s,area,viewport_width,viewport_height,event.type=='F')
    area.tag_redraw()
    return {'RUNNING_MODAL'}
   if event.value=='PRESS' and event.type=='R' and event.ctrl:
    s.graph_offsets.clear()
    s.graph_zoom,s.graph_pan=1,(0,0)
    area.tag_redraw()
    return {'RUNNING_MODAL'}
  if area==s.bottom and s.tab=='Render Tree' and not s.native_graph and not s.menu and not s.graph_show:
   from material_schematic import graph_view
   dock=next((hit[2] for hit in s.hits.get(area.as_pointer(),[]) if hit[4]==('browser_body',)),0)
   if (28 if self.viewport else 34)<=y<region.height/scale-(0 if self.viewport else 25) and x>=dock:
    zoom,dx,dy=graph_view(s)
    if event.type=='MIDDLEMOUSE' and event.value=='PRESS':
     s.graph_pan_drag=(event.mouse_x,event.mouse_y,dx,dy,'MIDDLEMOUSE',1)
     return {'RUNNING_MODAL'}
    if event.type in {'WHEELUPMOUSE','WHEELDOWNMOUSE'}:
     step=1.28 if event.ctrl else 1.06 if event.shift else 1.14
     multiplier=step if event.type=='WHEELUPMOUSE' else 1/step
     s.graph_zoom=max(.2,min(3,zoom*multiplier))
     ratio=s.graph_zoom/zoom
     s.graph_pan=(x+(dx-x)*ratio,y+(dy-y)*ratio)
     area.tag_redraw()
     return {'RUNNING_MODAL'}
  if area==s.shelf and not s.menu and event.value=='PRESS' and event.type in SHELF_KEYS and not (event.ctrl or event.alt):
   target=shelf_target(s.material_order,s.shelf_neighbors,s.current,event.type)
   mat=next((item for item in bpy.data.materials if item.as_pointer()==target),None)
   if mat:
    if event.shift and s.selection_anchor is None:s.selection_anchor=s.current or target
    select(s,mat,range_order=s.material_order if event.shift else None)
    s.reveal_material=target
    s.shelf.tag_redraw()
   return {'RUNNING_MODAL'}
  if event.type in {'WHEELUPMOUSE','WHEELDOWNMOUSE'} and area==s.left:
   s.left_offset=max(0,min(s.left_limit,s.left_offset+((26 if s.lefttab=='Image Clips' else 44)*(1 if event.type=='WHEELDOWNMOUSE' else -1))))
   area.tag_redraw()
   return {'RUNNING_MODAL'}
  if event.type in {'WHEELUPMOUSE','WHEELDOWNMOUSE'} and area==s.shelf:
   if s.menu:
    limit=len(menu_choices(s))-menu_rows(s,region.height/scale-(26 if s.menu=='library_scope' else 0))
    s.menu_scroll=max(0,min(limit,s.menu_scroll+(1 if event.type=='WHEELDOWNMOUSE' else -1)))
    area.tag_redraw()
    return {'RUNNING_MODAL'}
   s.offset=max(0,min(s.limit,s.offset+(55 if event.type=='WHEELDOWNMOUSE' else -55)));c.area.tag_redraw();return {'RUNNING_MODAL'}
  if s.menu and event.type=='MOUSEMOVE':
   hovered=next((hit[4] for hit in s.hits.get(s.shelf.as_pointer(),[])
                 if area==s.shelf and hit[0]<=x<=hit[2] and hit[1]<=y<=hit[3]
                 and isinstance(hit[4],tuple) and hit[4][0]=='choice'),None)
   if hovered!=s.menu_hover:
    s.menu_hover=hovered;s.shelf.tag_redraw()
   return {'RUNNING_MODAL'}
  if event.type=='WINDOW_DEACTIVATE':
   if getattr(s,'btn_hover',None) is not None:
    s.btn_hover=None
    for a in (s.left,s.shelf,s.bottom):
     if a:a.tag_redraw()
   return {'PASS_THROUGH'}
  if not s.menu and event.type=='MOUSEMOVE':
   raw_hit=next((hit[4] for hit in reversed(s.hits.get(area.as_pointer(),[])) if hit[0]<=x<=hit[2] and hit[1]<=y<=hit[3]),None)
   is_btn_hit=(raw_hit is not None and not (isinstance(raw_hit,tuple) and raw_hit[0] in {'select','clip','scrollbar','browser_body','graph_node','graph_port','graph_map'}))
   new_bh=(area.as_pointer(),raw_hit) if is_btn_hit else None
   if new_bh!=getattr(s,'btn_hover',None):
    prev_bh=getattr(s,'btn_hover',None)
    s.btn_hover=new_bh
    area.tag_redraw()
    if prev_bh and prev_bh[0]!=area.as_pointer():
     for a in (s.left,s.shelf,s.bottom):
      if a and a.as_pointer()==prev_bh[0]:a.tag_redraw()
   return {'PASS_THROUGH'}
  double_click = event.type=='LEFTMOUSE' and event.value=='DOUBLE_CLICK'
  if event.type not in {'LEFTMOUSE','RIGHTMOUSE'} or (event.value!='PRESS' and not double_click):return {'PASS_THROUGH'}
  key=next((hit[4] for hit in reversed(s.hits.get(area.as_pointer(),[])) if hit[0]<=x<=hit[2] and hit[1]<=y<=hit[3]),None)
  if event.type=='RIGHTMOUSE' and isinstance(key,tuple) and key[0]=='graph_node':
   mat=active(s)
   role=key[1]
   if mat and mat.node_tree and role!='clip' and not role.startswith('clip:'):
    from material_schematic import node_for_role
    node=node_for_role(mat,role)
    if node:
     with c.temp_override(window=s.window,area=area,region=region):
      bpy.ops.openxsi.image_shader_menu('INVOKE_DEFAULT',material=mat.name,node_name=node.name)
     return {'RUNNING_MODAL'}
  if event.type=='LEFTMOUSE' and isinstance(key,tuple) and key[0]=='graph_wire_end':
   mat=active(s)
   if mat and mat.is_editable:
    s.pending_wire_end=(mat.name,key[1],key[2],event.mouse_x,event.mouse_y)
   return {'RUNNING_MODAL'}
  if isinstance(key,tuple) and key[0] in {'clip_input','clip_output'}:
   mat=active(s)
   if mat and mat.is_editable and mat.node_tree:
    node=mat.node_tree.nodes.get(key[1])
    if node and node.type=='TEX_IMAGE' and node.image:
     if key[0]=='clip_output' and event.type=='LEFTMOUSE':
      s.clip_wire_drag=(mat.name,node.name,node.image.name,(x,y))
     elif key[0]=='clip_input' and event.type=='RIGHTMOUSE':
      with c.temp_override(window=s.window,area=area,region=region):
       bpy.ops.openxsi.material_clip_wire(material=mat.name,target_node=node.name)
     area.tag_redraw()
   return {'RUNNING_MODAL'}
  if isinstance(key,tuple) and key[0]=='graph_port':
   socket=key[1]
   mat=active(s)
   if mat and mat.is_editable:
    if event.type=='LEFTMOUSE' and socket.is_output:
     s.graph_wire=(socket,(x,y))
    elif event.type=='RIGHTMOUSE' and not socket.is_output:
     with c.temp_override(window=s.window,area=area,region=region):
      bpy.ops.openxsi.material_wire(material=mat.name,target_node=socket.node.name,target_port=socket.identifier)
    area.tag_redraw()
   return {'RUNNING_MODAL'}
  if event.type=='LEFTMOUSE' and isinstance(key,tuple):
   kind=key[0]
   if kind=='graph_display':
    from material_schematic import cycle_node_display, node_for_role
    material=active(s)
    node=node_for_role(material,key[1])
    if node:
     default='EXPANDED' if key[1].startswith('node:') and (s.graph_ports or len(node.inputs)<=5) else 'LINKED'
     clip=key[1]=='clip' or key[1].startswith('clip:')
     if clip:
      default='EXPANDED' if s.graph_thumbnails else 'LINKED'
     cycle_node_display(node,default,clip=clip)
     area.tag_redraw()
    return {'RUNNING_MODAL'}
   if kind=='viewport_clips':
    s.pending_clips_menu=True
    return {'RUNNING_MODAL'}
   if kind=='viewport_nodes':
    s.graph_show=False
    area.tag_redraw()
    with c.temp_override(window=s.window,area=area,region=region):
     bpy.ops.wm.call_menu('INVOKE_DEFAULT',name='OPENXSI_MT_render_tree_nodes')
    return {'RUNNING_MODAL'}
   if kind=='graph_clear':
    s.graph_show=False
    with c.temp_override(window=s.window,area=area,region=region):
     bpy.ops.openxsi.render_tree_target(action='CLEAR')
    return {'RUNNING_MODAL'}
   if kind=='graph_wire_style':
    s.graph_orthogonal=not getattr(s,'graph_orthogonal',False)
    s.graph_show=False
    area.tag_redraw()
    return {'RUNNING_MODAL'}
   if kind=='graph_toggle_map':
    s.graph_show_map=not getattr(s,'graph_show_map',True)
    s.graph_show=False
    area.tag_redraw()
    return {'RUNNING_MODAL'}
   if kind=='graph_map':
    _,mx,my,left,top,ratio,cx,cy=key
    dx,dy=getattr(s,'graph_pan',(0,0))
    s.graph_pan=(dx+cx-left-(x-mx)/ratio,dy+cy-top-(y-my)/ratio)
    s.graph_pan_drag=(event.mouse_x,event.mouse_y,*s.graph_pan,'LEFTMOUSE',-1/ratio)
    area.tag_redraw()
    return {'RUNNING_MODAL'}
   if self.viewport and kind in {'browser_toggle','browser_search','browser_category','browser_add'}:
    if kind=='browser_toggle':
     s.browser_open=not s.browser_open
    elif kind=='browser_search':
     s.searching='browser_query'
    elif kind=='browser_category':
     s.browser_category=key[1]
     s.browser_offset=0
    else:
     s.browser_selected=key[1]
     s.browser_drag=key[1]
     s.browser_pointer=None
    area.tag_redraw()
    return {'RUNNING_MODAL'}
   if kind=='graph_help':
    __import__('openxsi_docs').open_help('render-tree',context=c)
    return {'RUNNING_MODAL'}
   if kind in {'graph_show','graph_tools','graph_compounds','graph_user_tools'}:
    title_map={'graph_show':'Show','graph_tools':'Tools','graph_compounds':'Compounds','graph_user_tools':'User Tools'}
    target_m=title_map[kind]
    s.graph_show=False if s.graph_show==target_m else target_m
    area.tag_redraw()
    return {'RUNNING_MODAL'}
   if kind=='compact_act':
    s.graph_show=False
    area.tag_redraw()
    with c.temp_override(window=s.window,area=area,region=region):
     bpy.ops.openxsi.compact_graph_action(action=key[1])
    return {'RUNNING_MODAL'}
   if kind=='graph_edit_active':
    with c.temp_override(window=s.window,area=area,region=region):
     bpy.ops.openxsi.compact_graph_action(action='EDIT_NODE')
    return {'RUNNING_MODAL'}
   if kind=='open_clip_ppg':
    im=bpy.data.images.get(key[1])
    if im is not None:
     def _open_clip():
      try:
       import image_clip_ppg
       image_clip_ppg.open_clip_ppg(bpy.context,im)
      except Exception:pass
      return None
     bpy.app.timers.register(_open_clip,first_interval=.03)
    return {'RUNNING_MODAL'}
   if kind=='graph_thumbnails':
    s.graph_thumbnails=not s.graph_thumbnails
    s.graph_show=False
    area.tag_redraw()
    return {'RUNNING_MODAL'}
   if kind=='graph_ports':
    s.graph_ports=not s.graph_ports
    s.graph_show=False
    area.tag_redraw()
    return {'RUNNING_MODAL'}
   if kind=='graph_reset':
    s.graph_offsets.clear()
    s.graph_zoom,s.graph_pan=1,(0,0)
    s.graph_show=False
    area.tag_redraw()
    return {'RUNNING_MODAL'}
   if kind=='graph_frame':
    frame_compact_graph(s,area,region.width/scale,region.height/scale,key[1])
    s.graph_show=False
    area.tag_redraw()
    return {'RUNNING_MODAL'}
   if kind=='graph_clips':
    s.lefttab='Image Clips'
    s.left_offset=0
    s.graph_show=False
    s.left.tag_redraw()
    area.tag_redraw()
    return {'RUNNING_MODAL'}
   if kind=='native_graph':
    s.graph_show=False
    s.native_graph=key[1]
    bottom(s,'Render Tree')
    return {'RUNNING_MODAL'}
   if kind=='graph_section':
    s.graph_sections.symmetric_difference_update({key[1]})
    area.tag_redraw()
    return {'RUNNING_MODAL'}
   if kind in {'graph_node','graph_property'}:
    role=key[1]
    material=active(s)
    movable=[role]
    if kind=='graph_node':
     if material and material.node_tree:
      from material_schematic import node_for_role
      node=node_for_role(material,role)
      clip=role=='clip' or role.startswith('clip:')
      s.graph_clip=(material.as_pointer(),role) if clip else None
      if clip or (node and not node.select and not (event.shift or event.ctrl)):
       for other in material.node_tree.nodes:other.select=False
      if node and not clip:
       if event.ctrl:node.select=False if event.shift else not node.select
       else:node.select=True
       if node.select:material.node_tree.nodes.active=node
       movable=[hit[4][1] for hit in s.hits.get(area.as_pointer(),[])
                if hit[4][0]=='graph_node' and hit[4][1]!='clip' and not hit[4][1].startswith('clip:')
                and (candidate:=node_for_role(material,hit[4][1])) and candidate.select] if node.select else []
      area.tag_redraw()
     now=time.monotonic()
     previous=getattr(s,'last_node_click',None)
     interval=max(getattr(c.preferences.inputs,'mouse_double_click_time',350)/1000,0.55)
     mark=(s.current,role)
     double_click=double_click or bool(previous and previous[0]==mark and now-previous[1]<=interval
                                      and max(abs(event.mouse_x-previous[2]),abs(event.mouse_y-previous[3]))<=8*scale)
     s.last_node_click=None if double_click else (mark,now,event.mouse_x,event.mouse_y)
    if material and (double_click or kind=='graph_property'):
     now_st=time.monotonic()
     if now_st-getattr(s,'_last_stage_open',0.0)>=0.18:
      s._last_stage_open=now_st
      win_ptr=s.window.as_pointer();mat_nm=material.name;st_role=role
      def _open_stage_deferred():
       try:
        w_cur=next((w for w in bpy.context.window_manager.windows if w.as_pointer()==win_ptr),None)
        if w_cur and w_cur.screen:
         a_cur=next((a for a in w_cur.screen.areas if a.type=='VIEW_3D'),w_cur.screen.areas[0])
         r_cur=next((r for r in a_cur.regions if r.type=='WINDOW'),None)
         if r_cur:
          with bpy.context.temp_override(window=w_cur,screen=w_cur.screen,area=a_cur,region=r_cur):
           bpy.ops.openxsi.material_stage('INVOKE_DEFAULT',material=mat_nm,stage=st_role)
       except Exception:pass
       return None
      bpy.app.timers.register(_open_stage_deferred,first_interval=.06)
    elif kind=='graph_node' and movable:
     offsets={name:s.graph_offsets.get(name,(0,0)) for name in movable}
     s.graph_drag=(event.mouse_x,event.mouse_y,offsets)
    return {'RUNNING_MODAL'}
  if double_click and (area!=s.shelf or not isinstance(key,tuple) or key[0]!='select'):
   return {'PASS_THROUGH'}
  if self.viewport:
   if key is None and event.type=='LEFTMOUSE':
    mat=active(s)
    if mat and mat.node_tree:
     for node in mat.node_tree.nodes:node.select=False
    s.graph_clip=None
    area.tag_redraw()
   return {'RUNNING_MODAL'}
  if area.type=='NODE_EDITOR' and (not isinstance(key,tuple) or key[0] not in {'view','native_graph'}):
   return {'PASS_THROUGH'}
  if isinstance(key,tuple) and key[0]=='choice':
   s.menu=None;area.tag_redraw()
   if event.type=='LEFTMOUSE':dispatch(s,key[1])
   return {'RUNNING_MODAL'}
  if key=='find' and event.type=='LEFTMOUSE':
   s.menu=None;s.searching='search';area.tag_redraw()
   return {'RUNNING_MODAL'}
  if isinstance(key,str) and (key in OPTIONS or key in {'library_scope','layers'}):
   s.menu=None if s.menu==key else key
   s.menu_scroll=0;s.menu_hover=None;area.tag_redraw()
   return {'RUNNING_MODAL'}
  if s.menu:
   s.menu=None;s.shelf.tag_redraw()
   return {'RUNNING_MODAL'}
  if getattr(s,'scene_mode_menu',False):
   if isinstance(key,tuple) and key[0]=='scene_mode_set' and event.type=='LEFTMOUSE':
    s.scene_mode=key[1]
    s.scene_mode_menu=False
    s.left_offset=0
    s.left.tag_redraw()
    return {'RUNNING_MODAL'}
   if key=='scene_mode_toggle' and event.type=='LEFTMOUSE':
    s.scene_mode_menu=False
    s.left.tag_redraw()
    return {'RUNNING_MODAL'}
   if event.type in {'LEFTMOUSE','RIGHTMOUSE'}:
    s.scene_mode_menu=False
    s.left.tag_redraw()
    return {'RUNNING_MODAL'}
  if isinstance(key,tuple):
   if key[0]=='scrollbar' and event.type=='LEFTMOUSE':
    _,start,top,thumb=key
    grab=y-top if top<=y<=top+thumb else thumb/2
    field,limit=('left_offset',s.left_limit) if area==s.left else ('offset',s.limit)
    setattr(s,field,scroll_offset(y,start,region.height/scale,thumb,grab,limit))
    s.scroll_drag=(area,start,thumb,grab)
   elif key[0]=='view' and event.type=='LEFTMOUSE':bottom(s,key[1])
   elif key[0]=='select':
    if area==s.shelf and event.type=='LEFTMOUSE':
     now=time.monotonic()
     previous=getattr(s,'last_shader_click',None)
     interval=getattr(c.preferences.inputs,'mouse_double_click_time',350)/1000
     double_click=double_click or bool(previous and previous[0]==key[1] and now-previous[1]<=interval)
     s.last_shader_click=None if double_click else (key[1],now)
    mat=next((m for m in bpy.data.materials if m.as_pointer()==key[1]),None)
    if mat:
     if event.type!='RIGHTMOUSE' or key[1] not in s.selected:
      order=s.material_order if event.shift and area==s.shelf and event.type=='LEFTMOUSE' else None
      select(s,mat,event.ctrl,order)
     if double_click:s.pending_shader_menu=True
     elif event.type=='RIGHTMOUSE':bpy.ops.wm.call_menu(name=Menu.bl_idname)
   elif key[0]=='clip' and event.type=='LEFTMOUSE':
    now_c=time.monotonic()
    prev_c=getattr(s,'last_clip_click',None)
    dbl_c=double_click or bool(prev_c and prev_c[0]==key[1] and now_c-prev_c[1]<=0.55)
    s.last_clip_click=None if dbl_c else (key[1],now_c)
    s.clip=key[1]
    if getattr(s,'clip_filter',None):s.clip_filter=s.clip;s.offset=0
    bottom(s,'Image Clips')
    if dbl_c:
     im=bpy.data.images.get(key[1])
     if im is not None:
      def _open_clip_dbl():
       try:
        import image_clip_ppg
        image_clip_ppg.open_clip_ppg(bpy.context,im)
       except Exception:pass
       return None
      bpy.app.timers.register(_open_clip_dbl,first_interval=.03)
   elif key[0]=='scene_toggle' and event.type=='LEFTMOUSE':
    overrides=getattr(s,'scene_expand_overrides',None)
    if overrides is None:s.scene_expand_overrides={};overrides=s.scene_expand_overrides
    overrides[key[1]]=not key[2]
   elif key[0]=='scene_obj_sel' and event.type=='LEFTMOUSE':
    obj=c.scene.objects.get(key[1])
    depth_clicked=key[2] if len(key)>2 else 0
    if obj:
     s.scene_focus_obj=obj.name if depth_clicked>0 else None
     mat=obj.active_material or next((sl.material for sl in getattr(obj,'material_slots',()) if sl.material),None)
     if mat and mat.node_tree:
      select(s,mat)
     if double_click and depth_clicked>0:
      overrides=getattr(s,'scene_expand_overrides',None)
      if overrides is None:s.scene_expand_overrides={};overrides=s.scene_expand_overrides
      overrides[obj.name]=not overrides.get(obj.name,False)
   elif key[0]=='usage':
    obj=c.scene.objects.get(key[1])
    if obj:
     select_usage(c,obj,bpy.data.materials.get(key[2]) if key[2] else None)
  elif key in {'clip_search','scene_search'}:s.searching=key
  elif key in {'clip_clear','left_clear'}:
   if s.lefttab=='Scene':s.scene_search=''
   else:s.clip_search=''
   s.left_offset=0
  elif key=='scene_mode_toggle' and event.type=='LEFTMOUSE':
   s.scene_mode_menu=not getattr(s,'scene_mode_menu',False)
  elif key in {'clip_mode_cycle','left_mode_cycle'}:
   if s.lefttab=='Scene':
    s.scene_mode_menu=not getattr(s,'scene_mode_menu',False)
   else:
    modes=('All','Used','Unused');cur=getattr(s,'clip_mode','All')
    s.clip_mode=modes[(modes.index(cur)+1)%len(modes)] if cur in modes else 'All'
    s.left_offset=0
  elif key in {'clip_sort_cycle','left_sort_cycle'}:
   if s.lefttab=='Scene':
    s.scene_sort='Reverse' if getattr(s,'scene_sort','Alphabetical')=='Alphabetical' else 'Alphabetical'
   else:
    s.clip_sort='Reverse' if getattr(s,'clip_sort','Alphabetical')=='Alphabetical' else 'Alphabetical'
   s.left_offset=0
  elif key=='clip_used_by':
   s.clip_filter=None if getattr(s,'clip_filter',None) else s.clip
   s.offset=0
  elif key in {'all','favorites'}:s.favorite=key=='favorites';s.offset=0
  elif key in {'scene','clips'}:
   s.lefttab='Scene' if key=='scene' else 'Image Clips';s.left_offset=0
   if key=='scene':s.clip_filter=None;s.offset=0
  for a in c.screen.areas:a.tag_redraw()
  return {'RUNNING_MODAL'}

class Libraries(bpy.types.Menu):
 bl_idname='OPENXSI_MT_material_libraries';bl_label='Libraries'
 def draw(self,c):
  self.layout.label(text='DefaultLib — local Blender materials')
  for lib in bpy.data.libraries:self.layout.label(text=lib.filepath)
  self.layout.operator('wm.append',text='Append Materials…')
  self.layout.operator('wm.link',text='Link Materials…')

class Open(bpy.types.Operator):
 initial_material:bpy.props.StringProperty(options={'SKIP_SAVE'})
 bl_idname='openxsi.material_manager';bl_label='Material Manager';bl_description='Material shelf, scene assignments and render tree'
 @classmethod
 def poll(cls,c):return not bpy.app.background and c.window is not None
 def execute(self,c):
  existing=next((s for s in STATES.values() if s.window in list(c.window_manager.windows)),None)
  if PENDING:return {'FINISHED'}
  if existing:
   hwnd_ex=existing.window.screen.get('openxsi_material_manager_handle',0)
   if hwnd_ex:
    try:
     _,types,user,_,_=__import__('window_chrome')._api()
     user.ShowWindow(hwnd_ex,9);user.SetForegroundWindow(hwnd_ex)
    except Exception:pass
   return {'FINISHED'}
  import sys
  native_before=__import__('sphere_window').native_windows() if sys.platform=='win32' else None
  main_hwnd=0
  if native_before:
   try:
    _,types_m,user_m,_,_=__import__('window_chrome')._api()
    user_m.GetForegroundWindow.restype=types_m.HWND
    fg=int(user_m.GetForegroundWindow() or 0)
    if fg in native_before:main_hwnd=fg
    elif len(native_before)==1:main_hwnd=int(next(iter(native_before)))
    else:
     # Pick largest window in native_before (main OpenXSI workspace)
     def _area_of(h):
      rc=types_m.RECT()
      return (rc.right-rc.left)*(rc.bottom-rc.top) if user_m.GetWindowRect(h,__import__('ctypes').byref(rc)) else 0
     main_hwnd=int(max(native_before,key=_area_of))
   except Exception:main_hwnd=0
  before={w.as_pointer() for w in c.window_manager.windows}
  source_area=max(c.screen.areas,key=lambda a:a.width*a.height)
  with c.temp_override(area=source_area,region=next(r for r in source_area.regions if r.type=='WINDOW')):bpy.ops.screen.area_dupli('INVOKE_DEFAULT')
  new=next((w for w in c.window_manager.windows if w.as_pointer() not in before),None)
  if not new:return {'CANCELLED'}
  new.screen['openxsi_material_manager']=True
  new.screen['openxsi_ppg_title']='Material Manager'
  PENDING.add(new.as_pointer())
  # Immediately strip 3D viewport overlays/chrome on the duplicated staging area
  try:
   a0=new.screen.areas[0]
   if a0.type=='VIEW_3D':
    sp0=a0.spaces.active
    sp0.show_region_toolbar=False;sp0.show_region_ui=False;sp0.show_region_header=False;sp0.show_region_tool_header=False;sp0.show_region_hud=False;sp0.show_gizmo=False;sp0.overlay.show_overlays=False
  except Exception:pass
  initial_material=self.initial_material
  native_handle=title_window(native_before) if native_before is not None else None
  if native_handle:
   try:
    import window_geometry as wg
    wg.restore('MaterialManager',native_handle,default_w=980,default_h=680)
   except Exception:pass
   try:__import__('quit_guard').watch_editor(native_handle)
   except Exception:pass

  def _finalize(hwnd_cur,panes=None):
   attach(new,initial_material,panes=panes)
   hwnd_fin=hwnd_cur or (title_window(native_before) if native_before is not None else 0)
   if hwnd_fin:
    api,types,user,_,_=__import__('window_chrome')._api()
    user.SetWindowTextW.argtypes=[types.HWND,types.LPCWSTR]
    user.SetWindowTextW(hwnd_fin,'Material Manager')
    # Keep Material Manager owned by the main OpenXSI window so it floats cleanly above the main UI
    if main_hwnd and int(main_hwnd)!=int(hwnd_fin):
     try:
      user.SetWindowLongPtrW.argtypes=[types.HWND,api.c_int,api.c_ssize_t]
      user.SetWindowLongPtrW.restype=api.c_ssize_t
      user.SetWindowLongPtrW(hwnd_fin,-8,int(main_hwnd))
     except Exception:pass
    try:
     import window_geometry as wg
     wg.apply_and_track('MaterialManager',hwnd_fin,default_w=980,default_h=680)
    except Exception:pass
    try:
     user.ShowWindow(hwnd_fin,9);user.BringWindowToTop(hwnd_fin);user.SetForegroundWindow(hwnd_fin)
    except Exception:pass
    try:__import__('quit_guard').watch_editor(hwnd_fin)
    except Exception:pass
    for a in new.screen.areas:a.tag_redraw()
    def _relock_mm_title():
     try:
      user.SetWindowTextW(hwnd_fin,'Material Manager')
      user.BringWindowToTop(hwnd_fin)
      __import__('window_chrome').invalidate()
     except Exception:pass
     return None
    bpy.app.timers.register(_relock_mm_title,first_interval=.25)
   if native_before is not None:
    new.screen['openxsi_material_manager_handle']=hwnd_fin or 0
    if hwnd_fin:
     new.screen['openxsi_settings_hwnd']=hwnd_fin

  # Split both panes SYNCHRONOUSLY before Blender draws a single frame so zero Camera viewport cycling occurs!
  # In Blender's area_split:
  #   1) VERTICAL(factor=0.19) on p_orig -> p_new1 is LEFT (Scene/Image Clips), p_orig is RIGHT
  #   2) HORIZONTAL(factor=0.67) on p_orig -> p_orig is BOTTOM-RIGHT (Render Tree), p_new2 is TOP-RIGHT (Shelf)
  sync_ok=False
  try:
   p_orig=new.screen.areas[0];p_orig.type='VIEW_3D'
   with bpy.context.temp_override(window=new,screen=new.screen,area=p_orig):
    bpy.ops.screen.area_split(direction='VERTICAL',factor=max(.12,min(.23,190/max(1,p_orig.width))))
   if len(new.screen.areas)==2:
    p_left=next(a for a in new.screen.areas if a!=p_orig)
    with bpy.context.temp_override(window=new,screen=new.screen,area=p_orig):
     bpy.ops.screen.area_split(direction='HORIZONTAL',factor=.67)
   if len(new.screen.areas)==3:
    p_shelf=next(a for a in new.screen.areas if a not in (p_orig,p_left))
    _finalize(native_handle,panes=(p_left,p_shelf,p_orig))
    sync_ok=True
  except Exception:
   sync_ok=False

  if not sync_ok:
   # Fallback only if synchronous split wasn't ready yet: hide window off-screen until ready
   hidden_hwnd=[0]
   if native_handle:
    try:
     _,types,user,_,_=__import__('window_chrome')._api()
     user.ShowWindow(native_handle,0)
     hidden_hwnd[0]=native_handle
    except Exception:pass
   def _reveal(hwnd):
    if not hwnd:return
    try:
     _,types,user,_,_=__import__('window_chrome')._api()
     user.ShowWindow(hwnd,5);user.SetForegroundWindow(hwnd)
    except Exception:pass
   def split_columns():
    if new not in list(bpy.context.window_manager.windows) or new.as_pointer() not in PENDING:return None
    if len(new.screen.areas)<2:
     area=new.screen.areas[0];area.type='VIEW_3D'
     with bpy.context.temp_override(window=new,screen=new.screen,area=area):
      bpy.ops.screen.area_split(direction='VERTICAL',factor=max(.12,min(.23,190/max(1,area.width))))
    bpy.app.timers.register(split_rows,first_interval=.01)
   def split_rows():
    if new not in list(bpy.context.window_manager.windows) or new.as_pointer() not in PENDING:return None
    if len(new.screen.areas)<3:
     right=max(new.screen.areas,key=lambda a:a.x)
     with bpy.context.temp_override(window=new,screen=new.screen,area=right):
      bpy.ops.screen.area_split(direction='HORIZONTAL',factor=.67)
    bpy.app.timers.register(finish,first_interval=.01)
   def finish():
    if new not in list(bpy.context.window_manager.windows) or new.as_pointer() not in PENDING:return None
    _finalize(native_handle)
    if hidden_hwnd[0]:
     _reveal(hidden_hwnd[0]);hidden_hwnd[0]=0
   bpy.app.timers.register(split_columns,first_interval=.01)
  return {'FINISHED'}

def attach(window,initial_material='',panes=None):
 if panes is not None:
  left,shelf,low=panes
 else:
  left=min(window.screen.areas,key=lambda a:a.x)
  rights=sorted([a for a in window.screen.areas if a!=left],key=lambda a:a.y);low=rights[0];shelf=rights[-1]
 s=SimpleNamespace(session=object(),native_graph=False,graph_show=False,graph_thumbnails=True,graph_offsets={},material_offsets={},graph_ports=False,graph_sections={'Transparency'},graph_drag=None,graph_wire=None,window=window,left=left,shelf=shelf,bottom=low,current=0,selected=set(),selection_anchor=None,material_order=[],shelf_neighbors={},reveal_material=None,clip_search='',clip_mode='All',clip_sort='Alphabetical',scene_search='',scene_mode='Applied Material',scene_mode_menu=False,scene_sort='Alphabetical',scene_expand_overrides={},scene_focus_obj=None,_last_scene_sel_sig=None,search='',searching=False,filter='All Materials',sort='Alphabetical',layer_filter='All Layers',keyword_filter='All Keywords',favorite=False,lefttab='Scene',tab='Render Tree',offset=0,limit=0,left_offset=0,left_limit=0,clip=None,library=None,scroll_drag=None,layout='Medium',menu=None,menu_hover=None,menu_scroll=0,hits={})
 STATES[window.as_pointer()]=s;PENDING.discard(window.as_pointer())
 for a in [left,shelf]:
  a.type='VIEW_3D';sp=a.spaces.active;sp.show_region_toolbar=False;sp.show_region_ui=False;sp.show_region_header=False;sp.show_region_tool_header=False;sp.show_region_hud=False;sp.show_gizmo=False;sp.overlay.show_overlays=False
 obj=window.view_layer.objects.active
 material=bpy.data.materials.get(initial_material) if initial_material else None
 if material is None and obj:material=obj.active_material
 if material and material.node_tree:
  s.current=material.as_pointer()
  s.selected={s.current}
  s.selection_anchor=s.current
 bottom(s,'Render Tree');sp=low.spaces.active;sp.show_region_toolbar=False;sp.show_region_ui=False
 with bpy.context.temp_override(window=window,area=shelf,region=next(r for r in shelf.regions if r.type=='WINDOW')):bpy.ops.openxsi.material_manager_input('INVOKE_DEFAULT')
 window.screen["openxsi_material_manager"]=True


def cleanup():
 live={w.as_pointer() for w in bpy.context.window_manager.windows}
 panes={(w.as_pointer(),a.as_pointer()) for w in bpy.context.window_manager.windows
        for a in w.screen.areas if a.ui_type=='ShaderNodeTree'}
 for key in VIEWPORT_GRAPHS.keys()-panes:
  VIEWPORT_GRAPHS.pop(key)
 PENDING.intersection_update(live)
 if not STATES:
  PREVIEWS.clear();PREVIEW_QUEUE.clear();REQUESTED.clear()
 else:
  batch_mats=[]
  for pointer in (() if bpy.app.is_job_running('RENDER') or __import__('render_preview').preview_queued() else list(PREVIEW_QUEUE)[:8]):
   mat=bpy.data.materials.get(PREVIEW_QUEUE.pop(pointer))
   if mat and mat.as_pointer()==pointer:
    REQUESTED.add(pointer);batch_mats.append(mat)
  if batch_mats:
   try:__import__('material_preview_apple').render_apple_previews(batch_mats,size=128)
   except RuntimeError:pass
  for key,s in STATES.items():
   if key in live:
    s.left.tag_redraw();s.shelf.tag_redraw()
 for key in list(STATES):
  if key not in live:STATES.pop(key)
 return 1.
@bpy.app.handlers.persistent
def loaded(_):
 global CLUSTER_SELECTION, CLUSTER_VIEW_LAYER, _LAST_SEL_SYNC, _SOURCE_HIER_CACHE
 CLUSTER_SELECTION=None
 _LAST_SEL_SYNC=None
 _SOURCE_HIER_CACHE=(0,0,None)
 VIEWPORT_GRAPHS.clear()
 STATES.clear();PENDING.clear();PREVIEWS.clear();PREVIEW_QUEUE.clear();REQUESTED.clear()
 def resume():
  for window in bpy.context.window_manager.windows:
   if window.screen.get('openxsi_material_manager') and len(window.screen.areas)==3:attach(window)
  return None
 if not bpy.app.background:bpy.app.timers.register(resume,first_interval=.5)

from material_schematic import OPENXSI_PG_material_properties, OPENXSI_PT_material_properties, OPENXSI_OT_enable_image_repeats, OPENXSI_OT_delete_graph_nodes, OPENXSI_OT_image_shader_menu, OPENXSI_OT_material_stage, OPENXSI_OT_material_wire, OPENXSI_OT_material_clip_wire
CLASSES=[Action,Name,Menu,Libraries,Tab,Input,Open,ViewportGraphMode,CompactGraphAction,OPENXSI_PG_material_properties,OPENXSI_PT_material_properties,OPENXSI_OT_enable_image_repeats,OPENXSI_OT_material_stage,OPENXSI_OT_material_wire,OPENXSI_OT_material_clip_wire,OPENXSI_OT_image_shader_menu,OPENXSI_OT_delete_graph_nodes]
def register():
 global HANDLE,NODE_HANDLE,CLUSTER_SELECTION
 for cls in CLASSES:bpy.utils.register_class(cls)
 bpy.types.Screen.openxsi_material_properties=bpy.props.PointerProperty(type=OPENXSI_PG_material_properties)
 HANDLE=bpy.types.SpaceView3D.draw_handler_add(draw,(),'WINDOW','POST_PIXEL')
 bpy.app.handlers.load_post.append(loaded)
 if sync_selection_change not in bpy.app.handlers.depsgraph_update_post:
  bpy.app.handlers.depsgraph_update_post.append(sync_selection_change)
 NODE_HANDLE=bpy.types.SpaceNodeEditor.draw_handler_add(draw,(),'WINDOW','POST_PIXEL')
 if not bpy.app.background:bpy.app.timers.register(cleanup,first_interval=1,persistent=True)
 km=bpy.context.window_manager.keyconfigs.addon
 if km:
  for name,space in [('Window','EMPTY'),('3D View','VIEW_3D')]:
   keymap=km.keymaps.new(name=name,space_type=space)
   key=keymap.keymap_items.new(Open.bl_idname,'SEVEN','PRESS',ctrl=True);KEYS.append((keymap,key))
   qkey=keymap.keymap_items.new('openxsi.exit','Q','PRESS',ctrl=True);KEYS.append((keymap,qkey))
def unregister():
 global HANDLE,NODE_HANDLE,CLUSTER_SELECTION
 if loaded in bpy.app.handlers.load_post:bpy.app.handlers.load_post.remove(loaded)
 if sync_selection_change in bpy.app.handlers.depsgraph_update_post:
  bpy.app.handlers.depsgraph_update_post.remove(sync_selection_change)
 if bpy.app.timers.is_registered(cleanup):bpy.app.timers.unregister(cleanup)
 if HANDLE:bpy.types.SpaceView3D.draw_handler_remove(HANDLE,'WINDOW');HANDLE=None
 CLUSTER_SELECTION=None
 VIEWPORT_GRAPHS.clear()
 if NODE_HANDLE:bpy.types.SpaceNodeEditor.draw_handler_remove(NODE_HANDLE,'WINDOW');NODE_HANDLE=None
 for km,k in KEYS:km.keymap_items.remove(k)
 KEYS.clear();STATES.clear();PENDING.clear();PREVIEWS.clear();PREVIEW_QUEUE.clear();REQUESTED.clear()
 del bpy.types.Screen.openxsi_material_properties
 for cls in reversed(CLASSES):bpy.utils.unregister_class(cls)
