"""Native folder names and order; actual Blender shader socket controls.
Source: Softimage 2015 SP2 material-phong.spdl Default layout and user capture.
This categorization does not implement native Phong shading.
"""
LAST_DRAW={}
PAGES=(('ILLUMINATION','Illumination','Surface illumination'),('TRANSPARENCY','Transparency / Reflection','Transmission and reflection'),('INDIRECT','Indirect Illumination','Subsurface and emission'))
SCHEMA={
'Diffuse':('ILLUMINATION',['Base Color','Metallic','Roughness','Diffuse Roughness']),
'Specular':('ILLUMINATION',['Specular IOR Level','Specular Tint','Anisotropic IOR Level','Anisotropic','Anisotropic Rotation','Tangent']),
'Sheen':('ILLUMINATION',['Sheen Weight','Sheen Roughness','Sheen Tint']),
'Transparency':('TRANSPARENCY',['Alpha','Transmission Weight','Transmission Roughness','Thin Wall','IOR']),
'Reflection':('TRANSPARENCY',['Coat Weight','Coat Roughness','Coat IOR','Coat Tint','Coat Normal']),
'Translucency':('INDIRECT',['Subsurface Weight','Subsurface Radius','Subsurface Scale','Subsurface IOR','Subsurface Anisotropy']),
'Incandescence':('INDIRECT',['Emission Color','Emission Strength']),
'Geometry':('ILLUMINATION',['Normal']),
'Additional':('ILLUMINATION',[]),
}

def targets(c,op):
 obj=c.scene.objects.get(op.object_name)
 if not obj:return None,None,None,'Object no longer exists'
 mp=getattr(op,'material_pointer','');np=getattr(op,'node_pointer','')
 mat=next((s.material for s in obj.material_slots if s.material and ((mp and str(s.material.as_pointer())==mp) or (not mp and s.material.name==op.material_name))),None)
 if not mat:return obj,None,None,'The clicked material is no longer assigned'
 nodes=mat.node_tree.nodes if mat.use_nodes and mat.node_tree else []
 node=next((n for n in nodes if ((np and str(n.as_pointer())==np) or (not np and n.name==op.node_name))),None)
 return obj,mat,node,'The clicked shader no longer exists' if op.section=='Shader' and node is None else ''

def initialize(c,op):
 obj,mat,node,error=targets(c,op)
 if error:return error
 if not node and mat.node_tree:
  outputs=[n for n in mat.node_tree.nodes if n.type=='OUTPUT_MATERIAL' and n.is_active_output]
  surface=outputs[0].inputs.get('Surface') if outputs else None
  if surface and surface.is_linked:node=surface.links[0].from_node
 __import__('viewport_behavior').manage(mat)
 op.material_pointer=str(mat.as_pointer());op.node_pointer=str(node.as_pointer()) if node else '';op.node_name=node.name if node else ''
 return ''

def groups(node,page):
 result={};seen=set()
 for socket in node.inputs:
  if socket.hide or not socket.enabled:continue
  if not socket.is_linked and (not hasattr(socket,'default_value') or socket.type not in {'VALUE','INT','BOOLEAN','RGBA','VECTOR','STRING','MENU'}):continue
  if socket.identifier in seen:continue
  seen.add(socket.identifier)
  if node.type=='BSDF_PRINCIPLED':group=next((k for k,(p,names) in SCHEMA.items() if socket.name in names),'Additional');category=SCHEMA[group][0]
  else:
   name=socket.name.casefold()
   if node.type=='EMISSION':group,category='Incandescence','INDIRECT'
   elif node.type in {'BSDF_TRANSPARENT','BSDF_REFRACTION','BSDF_GLASS'}:group,category='Transparency','TRANSPARENCY'
   elif node.type=='BSDF_TRANSLUCENT':group,category='Translucency','INDIRECT'
   elif any(k in name for k in ['emission','incand']):group,category='Incandescence','INDIRECT'
   elif any(k in name for k in ['subsurface','translucen','radiance']):group,category='Translucency','INDIRECT'
   elif any(k in name for k in ['reflect','coat']):group,category='Reflection','TRANSPARENCY'
   elif any(k in name for k in ['alpha','transparen','transmis','refrac','ior']):group,category='Transparency','TRANSPARENCY'
   elif any(k in name for k in ['specular','shin']):group,category='Specular','ILLUMINATION'
   else:group,category='Diffuse','ILLUMINATION'
  if category==page:result.setdefault(group,[]).append(socket)
 return [(name,result[name]) for name in SCHEMA if name in result]

def socket_control(layout,socket):
 if socket.is_linked:layout.label(text=socket.name+' (connected)',icon='LINKED');return
 if socket.type=='RGBA':
  split=layout.row(align=True).split(factor=.30);split.column().label(text=socket.name)
  rest=split.row(align=True).split(factor=.20);swatch=rest.column(align=True);swatch.scale_y=2.8;swatch.prop(socket,'default_value',text='')
  rgb=rest.column(align=True)
  for i,label in enumerate('RGB'):rgb.prop(socket,'default_value',index=i,text=label,slider=True)
 else:layout.prop(socket,'default_value',text=socket.name,slider=socket.type in {'VALUE','INT'})

def draw(c,op,layout):
 obj,mat,node,error=targets(c,op)
 LAST_DRAW.clear();LAST_DRAW.update(page=getattr(op,'material_page','ILLUMINATION'),material=mat.name if mat else '',node=node.name if node else '',error=error,region=dict(x=c.region.x,y=c.region.y,width=c.region.width,height=c.region.height,type=c.region.type) if c.region else None)
 if error:layout.label(text=error);return
 row=layout.row(align=True)
 for value,label,_ in PAGES[:2]:row.prop_enum(op,'material_page',value,text=label)
 row=layout.row(align=True);row.prop_enum(op,'material_page','INDIRECT',text='Indirect Illumination');layout.separator(factor=.35)
 layout.prop(mat,'name',text='Material')
 if node:layout.prop(node,'name',text='Name')
 if not node:
  layout.prop(mat,'diffuse_color',text='Viewport Color');layout.label(text='No connected surface shader');return
 items=groups(node,getattr(op,'material_page','ILLUMINATION'))
 if not items:layout.label(text='No controls in this folder for this shader')
 for title,sockets in items:
  box=layout.box()
  if title in {'Sheen','Geometry','Additional'}:
   key='show_'+title.lower();opened=getattr(op,key,False);box.prop(op,key,text=title,icon='TRIA_DOWN' if opened else 'TRIA_RIGHT',emboss=False)
   if not opened:continue
  else:box.label(text=title)
  for socket in sockets:socket_control(box,socket)
