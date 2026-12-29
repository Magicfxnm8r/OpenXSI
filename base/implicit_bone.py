"""Parametric, non-rendering implicit Bone control with primary/shadow wire icons."""
import bpy,math,json
from pathlib import Path
from mathutils import Vector,Euler
MAPPINGS={'Model/Get/Primitive/Implicit/Bone':('openxsi.implicit_bone',{})}
REF=json.loads(Path(__file__).with_name('reference').joinpath('native-readiness-394.json').read_text())['presets']['Bone']['parameters']
ICONS=['None','Standard','SI|3D Style','Pyramid','Wedge','Wedge II','Box','Line','Cylinder','Cone','Rings','Circle','Square']
CACHE={};BUSY=False

def paths(icon,length,radius):
 if icon==0:return []
 a=radius*.12;L=length
 if icon==7:return [[(0,0,0),(L,0,0)]]
 if icon in {8,9,10,11}:
  result=[]
  positions=[0,L] if icon in {8,9} else [L*.2,L*.5,L*.8] if icon==10 else [L*.5]
  for x in positions:result.append([(x,math.cos(i*math.pi/16)*a,math.sin(i*math.pi/16)*a) for i in range(33)])
  if icon in {8,9}:
   for i in range(8):
    y=math.cos(i*math.pi/4)*a;z=math.sin(i*math.pi/4)*a;result.append([(0,y,z),(L,y if icon==8 else 0,z if icon==8 else 0)])
  return result
 if icon in {6,12}:
  corners=[(0,-a,-a),(0,a,-a),(0,a,a),(0,-a,a)]
  if icon==12:return [corners+[corners[0]]]
  end=[(L,y,z) for x,y,z in corners];return [corners+[corners[0]],end+[end[0]]]+[[x,y] for x,y in zip(corners,end)]
 ring=[(L*.2,a,0),(L*.2,0,a),(L*.2,-a,0),(L*.2,0,-a)]
 if icon==2:ring=[(L*.1,a,a),(L*.1,-a,a),(L*.1,-a,-a),(L*.1,a,-a)]
 if icon in {3,4,5}:ring=[(0,a,a),(0,-a,a),(0,-a,-a),(0,a,-a)]
 if icon==4:ring=[(0,a,0),(0,-a,0),(0,0,a)]
 if icon==5:ring=[(0,a,a),(0,-a,a),(0,0,-a)]
 return [ring+[ring[0]]]+[[(0,0,0),p,(L,0,0)] for p in ring]

def geometry(curve,lines,transform):
 curve.splines.clear()
 for line in lines:
  s=curve.splines.new('POLY');s.points.add(len(line)-1)
  for p,co in zip(s.points,line):p.co=(*tuple(transform@Vector(co)),1)

def rebuild(obj):
 values={p['name']:obj.get(p['name'],p['value']) for p in REF};signature=(tuple(values.items()),tuple(obj.scale))
 if CACHE.get(obj.as_pointer())==signature:return
 radius=max(0,float(values['radius']));length=max(0,float(values['length']));size=float(values['size'])
 if values['lock_scl_display_radius']:radius/=max(1e-8,max(abs(v) for v in obj.scale))
 rot=Euler((math.radians(values['axisx']),-math.radians(values['axisz']),math.radians(values['axisy']))).to_matrix();rot*=size
 geometry(obj.data,paths(max(0,min(12,int(values['primary_icon']))),length,radius),rot)
 obj.show_in_front=bool(values['usedisplaymode'])
 shadow=next((o for o in obj.children if o.get('openxsi_bone_shadow')),None)
 if not shadow:
  data=bpy.data.curves.new('BoneShadow','CURVE');data.dimensions='3D';shadow=bpy.data.objects.new('BoneShadow',data);obj.users_collection[0].objects.link(shadow);shadow.parent=obj;shadow['openxsi_bone_shadow']=True;shadow.hide_render=True;shadow.hide_select=True
 geometry(shadow.data,paths(max(0,min(12,int(values['shadow_icon']))),length,radius),rot)
 shadow.location=(values['shadow_offsetX'],-values['shadow_offsetZ'],values['shadow_offsetY']);shadow.scale=(values['shadow_scaleX'],values['shadow_scaleZ'],1);shadow.show_in_front=bool(values['shadow_usedisplaymode']);shadow.color=(values['R'],values['G'],values['B'],1) if values['shadow_colour_custom'] else obj.color
 CACHE[obj.as_pointer()]=signature

class Bone(bpy.types.Operator):
 bl_idname='openxsi.implicit_bone';bl_label='Bone';bl_options={'REGISTER','UNDO'}
 def execute(self,c):
  data=bpy.data.curves.new('Bone','CURVE');data.dimensions='3D';obj=bpy.data.objects.new('bone',data);c.collection.objects.link(obj);obj['openxsi_implicit_bone']=True;obj.hide_render=True;obj.location=c.scene.cursor.location
  for p in REF:obj[p['name']]=p['value']
  CACHE.pop(obj.as_pointer(),None);rebuild(obj)
  for old in c.selected_objects:old.select_set(False)
  obj.select_set(True);c.view_layer.objects.active=obj;return {'FINISHED'}
def draw_bone(l,obj):
 for p in REF:
  name=p['name']
  if name=='primary_icon':l.prop(obj,'openxsi_bone_main_icon',text='Main Bone Icon')
  elif name=='shadow_icon':l.prop(obj,'openxsi_bone_shadow_icon',text='Shadow Bone Icon')
  else:l.prop(obj,'["'+name+'"]',text=name.replace('_',' ').title())
class Properties(bpy.types.Operator):
 bl_idname='openxsi.bone_properties';bl_label='Bone Properties'
 object_name:bpy.props.StringProperty()
 def invoke(self,c,event):return c.window_manager.invoke_popup(self,width=350)
 def execute(self,c):return {'FINISHED'}
 def draw(self,c):
  obj=c.scene.objects.get(self.object_name)
  if obj and obj.get('openxsi_implicit_bone'):draw_bone(self.layout,obj)
  else:self.layout.label(text='Bone no longer exists')
def main_get(self):return int(self.get('primary_icon',1))
def main_set(self,value):self['primary_icon']=value;self.update_tag()
def shadow_get(self):return int(self.get('shadow_icon',0))
def shadow_set(self,value):self['shadow_icon']=value;self.update_tag()
class Panel(bpy.types.Panel):
 bl_label='Bone Display';bl_idname='OPENXSI_PT_bone_display';bl_space_type='VIEW_3D';bl_region_type='UI';bl_category='OpenXSI'
 @classmethod
 def poll(cls,c):return c.active_object and c.active_object.get('openxsi_implicit_bone')
 def draw(self,c):
  draw_bone(self.layout,c.active_object)
@bpy.app.handlers.persistent
def sync(*_):
 global BUSY
 if BUSY:return
 BUSY=True
 try:
  for obj in list(bpy.data.objects):
   if obj.get('openxsi_bone_shadow') and (not obj.parent or not obj.parent.get('openxsi_implicit_bone')):
    data=obj.data;bpy.data.objects.remove(obj,do_unlink=True)
    if data and data.users==0:bpy.data.curves.remove(data)
    continue
   if obj.get('openxsi_implicit_bone') and obj.type=='CURVE' and not obj.library:rebuild(obj)
 finally:BUSY=False

def register():
 bpy.types.Object.openxsi_bone_main_icon=bpy.props.EnumProperty(items=[(str(i),n,'') for i,n in enumerate(ICONS)],get=main_get,set=main_set)
 bpy.types.Object.openxsi_bone_shadow_icon=bpy.props.EnumProperty(items=[(str(i),n,'') for i,n in enumerate(ICONS)],get=shadow_get,set=shadow_set)
 for cls in [Bone,Properties,Panel]:bpy.utils.register_class(cls)
 for h in [bpy.app.handlers.depsgraph_update_post,bpy.app.handlers.frame_change_post,bpy.app.handlers.load_post]:h.append(sync)
def unregister():
 del bpy.types.Object.openxsi_bone_main_icon;del bpy.types.Object.openxsi_bone_shadow_icon
 for h in [bpy.app.handlers.depsgraph_update_post,bpy.app.handlers.frame_change_post,bpy.app.handlers.load_post]:
  if sync in h:h.remove(sync)
 for cls in [Panel,Properties,Bone]:bpy.utils.unregister_class(cls)
 CACHE.clear()
