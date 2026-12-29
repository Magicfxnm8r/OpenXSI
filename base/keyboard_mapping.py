"""Source-backed shortcut inventory, staged editor and bounded viewport bindings."""
import bpy,json,copy,html,xml.etree.ElementTree as ET
from pathlib import Path
from bpy.app.handlers import persistent
ROOT=Path(__file__).resolve().parent
REFERENCE=json.loads((ROOT/'reference/native-keymap-412.json').read_text(encoding='utf-8'))
ROWS=REFERENCE['rows'];BY_ID={r['id']:r for r in ROWS};FACTORY=REFERENCE['name']
STORE=ROOT/'profile/keymaps.json';PROFILES={};ACTIVE=FACTORY;KEYS=[];BLOCKS=[];LEGACY=[];WINDOWS={};HANDLE=None;PREVIOUS=None
SPECIAL={'VK_SPACE':'SPACE','VK_ESCAPE':'ESC','VK_RETURN':'RET','VK_TAB':'TAB','VK_DELETE':'DEL','VK_INSERT':'INSERT','VK_HOME':'HOME','VK_END':'END','VK_PRIOR':'PAGE_UP','VK_NEXT':'PAGE_DOWN','VK_LEFT':'LEFT_ARROW','VK_RIGHT':'RIGHT_ARROW','VK_UP':'UP_ARROW','VK_DOWN':'DOWN_ARROW','VK_BACK':'BACK_SPACE','VK_OEM_PLUS':'EQUAL','VK_OEM_MINUS':'MINUS','VK_OEM_PERIOD':'PERIOD','VK_OEM_COMMA':'COMMA','VK_OEM_1':'SEMI_COLON','VK_OEM_2':'SLASH','VK_OEM_3':'ACCENT_GRAVE','VK_OEM_4':'LEFT_BRACKET','VK_OEM_5':'BACK_SLASH','VK_OEM_6':'RIGHT_BRACKET','VK_OEM_7':'QUOTE','VK_ADD':'NUMPAD_PLUS','VK_SUBTRACT':'NUMPAD_MINUS','VK_MULTIPLY':'NUMPAD_ASTERIX','VK_DIVIDE':'NUMPAD_SLASH','VK_DECIMAL':'NUMPAD_PERIOD'}
DIGITS=['ZERO','ONE','TWO','THREE','FOUR','FIVE','SIX','SEVEN','EIGHT','NINE']
def binding(row):
 key=row.get('key','');kind=SPECIAL.get(key,key[3:] if key.startswith('VK_F') else key)
 if len(key)==1 and key.isalpha():kind=key.upper()
 if key in '0123456789' and len(key)==1:kind=DIGITS[int(key)]
 if key.startswith('VK_NUMPAD'):kind='NUMPAD_'+key[9:]
 mod=row.get('modifier','')
 return dict(type=kind,ctrl='CTRL' in mod,shift='SHIFT' in mod,alt='ALT' in mod) if kind else None
def label(b):return '+'.join([n for n,k in [('Ctrl','ctrl'),('Shift','shift'),('Alt','alt')] if b and b[k]]+([b['type'].replace('_ARROW','').replace('NUMPAD_','Num ')] if b else [])) or 'Unassigned'
def recipe(r):
 if r['group'] not in {'XSI','Global','View Shortcuts'}:return None
 n=r['name'];direct={
 'Orbit Tool':('openxsi.navigate',{'mode':'ORBIT'}),'Translate Tool':('transform.translate',{}),'Rotation Tool':('transform.rotate',{}),'Scaling Tool':('transform.resize',{}),
 'Object Select Tool':('openxsi.selection',{'mode':'OBJECT'}),'Point Select Tool':('openxsi.selection',{'mode':'VERT'}),'Edge Select Tool':('openxsi.selection',{'mode':'EDGE'}),'Raycast Edge Select Tool':('openxsi.selection',{'mode':'EDGE'}),'Polygon Select Tool':('openxsi.selection',{'mode':'FACE'}),'Raycast Polygon Select Tool':('openxsi.selection',{'mode':'FACE'}),
 'Frame Selection':('openxsi.frame',{}),'Frame All':('view3d.view_all',{'center':False}),'Hide/Unhide Selection':('openxsi.toggle_visibility',{}),
 'Unhide All Objects':('openxsi.keyboard_reveal',{'components':False}),'Unhide All Polygons':('openxsi.keyboard_reveal',{'components':True}),
 'Undo':('ed.undo',{}),'Redo':('ed.redo',{}),'New Scene':('wm.read_homefile',{'load_ui':False}),'Open Scene':('wm.open_mainfile',{'load_ui':False}),'Save Scene':('wm.save_mainfile',{}),'Save Scene As':('wm.save_as_mainfile',{}),
 'Delete':('openxsi.delete_selection',{}),'Select All Using Filter':('openxsi.select_all',{}),'Select All':('openxsi.select_all',{}),
 'First Frame':('screen.frame_jump',{'end':False}),'Last Frame':('screen.frame_jump',{'end':True}),'Next Frame':('screen.frame_offset',{'delta':1}),'Previous Frame':('screen.frame_offset',{'delta':-1}),'Play Forwards':('screen.animation_play',{'reverse':False}),'Stop':('openxsi.keyboard_stop',{}),
 'Create Group from Objects':('openxsi.object_group',{'action':'CREATE'}),'Create Cluster':('openxsi.component_cluster',{'action':'CREATE'}),
 'Remove Group':('openxsi.edit_group',{'action':'DELETE'}),'Remove Cluster':('openxsi.cluster_edit',{'action':'DELETE'}),
 'Scene Search':('openxsi.scene_search',{}),'Explorer':('openxsi.display',{'display':'XSI_EXPLORER'}),'XSI Explorer':('openxsi.display',{'display':'XSI_EXPLORER'}),
 'Frame Selection (All 3D Views)':('openxsi.frame_all_views',{'selection':True}),'Frame All (All 3D Views)':('openxsi.frame_all_views',{'selection':False}),
 'Grow Selection':('mesh.select_more',{}),'Shrink Selection':('mesh.select_less',{}),
 'Rectangle Select Tool':('view3d.select_box',{}),'Lasso Select Tool':('view3d.select_lasso',{}),
 'Maximize/Restore Current Viewport':('screen.screen_full_area',{'use_hide_panels':False}),
 'Next Key':('screen.keyframe_jump',{'next':True}),'Previous Key':('screen.keyframe_jump',{'next':False}),
 'Grid (All Cameras)':('openxsi.grid_all_views',{}),'Show/Hide Grid':('openxsi.keyboard_grid',{}),
 'Deselect All':('openxsi.keyboard_deselect',{}),'Deselect All Using Filter':('openxsi.keyboard_deselect',{}),
 'Set Filter to Object':('openxsi.selection',{'mode':'OBJECT'}),'Set Filter to Point':('openxsi.selection',{'mode':'VERT'}),'Set Filter to Edge':('openxsi.selection',{'mode':'EDGE'}),'Set Filter to Polygon':('openxsi.selection',{'mode':'FACE'})}
 if n in direct:return direct[n]
 workflows={'Model':'Model','Animate':'Animate','Render':'Render','ICE':'ICE','Simulate':'Simulate','Hair':'Hair'}
 for native,target in workflows.items():
  if n=='Switch to '+native+' Toolbar':return ('openxsi.workflow',{'name':target})
 paths={'Keyboard Mapping':'File/Keyboard Mapping...','Repeat':'Edit/Repeat','Material Manager':'Render/Modify/Materials','Duplicate Single':'Edit/Duplicate/Instantiate/Duplicate Single','Create Transform Group':'Edit/Create Transform Group','Remove Transform Group':'Edit/Remove Transform Group','Delete Selected Permanently':'Edit/Delete Selected Permanent','Info Scene':'Edit/Info Scene...','Info Selection':'Edit/Info Selection...'}
 import menu_system
 if n in paths:return menu_system.COMMANDS.get(paths[n])
 return None
def effective(name,row,profiles=None):
 profiles=PROFILES if profiles is None else profiles
 return profiles.get(name,{}).get('bindings',{}).get(row['id'],binding(row))
def collisions(name,row,b,profiles):
 if b is None:return []
 global_groups={'XSI','Global','View Shortcuts'}
 return [r for r in ROWS if r['id']!=row['id'] and (r['group']==row['group'] or r['group'] in global_groups and row['group'] in global_groups) and effective(name,r,profiles)==b and not (recipe(row) and recipe(r)==recipe(row)) and r.get('guid')!=row.get('guid')]
def assign(name,row,b,profiles):
 if name==FACTORY:raise ValueError('Create a custom map before editing the default')
 conflicts=collisions(name,row,b,profiles)
 if conflicts:raise ValueError('Already assigned to '+conflicts[0]['group']+' / '+conflicts[0]['name'])
 profiles[name]['bindings'][row['id']]=b
def save():
 STORE.parent.mkdir(parents=True,exist_ok=True);tmp=STORE.with_suffix('.tmp');tmp.write_text(json.dumps(dict(schema=1,active=ACTIVE,profiles=PROFILES),indent=2),encoding='utf-8');tmp.replace(STORE)
def clear_runtime():
 for km,k in KEYS+BLOCKS:
  try:km.keymap_items.remove(k)
  except (ReferenceError,RuntimeError):pass
 KEYS.clear()
 BLOCKS.clear()
 for k,active in LEGACY:
  try:k.active=active
  except ReferenceError:pass
 LEGACY.clear()
def rebuild():
 clear_runtime();kc=bpy.context.window_manager.keyconfigs.addon
 if not kc:return
 # Retire previous bindings for the commands now owned by this editor. Custom
 # rebinding must not leave a second active old shortcut for the same command.
 managed=[recipe(r) for r in ROWS if recipe(r)]
 for km in kc.keymaps:
  if km.name not in {'3D View','Object Mode','Mesh','Lattice'}:continue
  for k in km.keymap_items:
   owned=any(k.idname==op and all(getattr(k.properties,n,None)==v for n,v in props.items()) for op,props in managed)
   owned=owned or k.idname=='openxsi.polygon_mode' or k.idname=='openxsi.component_visibility' and k.type=='H' and not (k.alt or k.ctrl or k.shift)
   if owned:LEGACY.append((k,k.active));k.active=False
 maps=[kc.keymaps.new(name=n,space_type=s) for n,s in [('3D View','VIEW_3D'),('Object Mode','EMPTY'),('Mesh','EMPTY'),('Lattice','EMPTY')]]
 used=set()
 for r in ROWS:
  b=effective(ACTIVE,r)
  if not b or not recipe(r):continue
  sig=tuple(b.values())
  if sig in used:continue
  used.add(sig)
  for km in maps:
   try:k=km.keymap_items.new('openxsi.keyboard_dispatch',b['type'],'PRESS',ctrl=b['ctrl'],shift=b['shift'],alt=b['alt'],head=True)
   except TypeError:continue
   k.properties.command=r['id'];KEYS.append((km,k))
 for r in ROWS:
  b=binding(r)
  if not b or not recipe(r) or tuple(b.values()) in used:continue
  used.add(tuple(b.values()))
  for km in maps:
   try:k=km.keymap_items.new('openxsi.keyboard_unassigned',b['type'],'PRESS',ctrl=b['ctrl'],shift=b['shift'],alt=b['alt'],head=True);BLOCKS.append((km,k))
   except TypeError:pass
class Unassigned(bpy.types.Operator):
 bl_idname='openxsi.keyboard_unassigned';bl_label='Unassigned XSI Shortcut'
 @classmethod
 def poll(cls,c):return Dispatch.poll(c)
 def execute(self,c):return {'FINISHED'}
class Dispatch(bpy.types.Operator):
 bl_idname='openxsi.keyboard_dispatch';bl_label='XSI Keyboard Command'
 command:bpy.props.StringProperty()
 @classmethod
 def poll(cls,c):
  import layout_state,xsi_explorer
  return bool(c.area and c.area.type=='VIEW_3D' and not layout_state.is_toolbar(c.area) and not xsi_explorer.state(c.area) and not c.screen.get('openxsi_floating_menu') and not any(c.screen.get(k) for k in __import__('inspector_windows').FLAGS))
 def invoke(self,c,event):
  r=BY_ID.get(self.command);target=recipe(r) if r else None
  if not target:return {'CANCELLED'}
  if r['name'] in {'Create Group from Objects','Remove Group'} and c.mode!='OBJECT':return {'FINISHED'}
  if r['name'] in {'Create Cluster','Remove Cluster'} and c.mode!='EDIT_MESH':return {'FINISHED'}
  op,props=target;module,name=op.split('.');fn=getattr(getattr(bpy.ops,module),name)
  if op in {'view3d.select_box','view3d.select_lasso','view3d.select_circle'} and __import__('front_selection').active(c):
   return bpy.ops.openxsi.front_face_gesture('INVOKE_DEFAULT',True,wait=True,shape={'view3d.select_box':'BOX','view3d.select_lasso':'LASSO','view3d.select_circle':'CIRCLE'}[op])
  if not fn.poll():return {'CANCELLED'}
  if op in {'transform.translate','transform.rotate','transform.resize'}:
   tool={'transform.translate':'TRANSLATE','transform.rotate':'ROTATE','transform.resize':'SCALE'}[op]
   try:__import__('coordinates').invoke_transform(c,tool,__import__('transform_panel').axes(c.scene,tool))
   except RuntimeError as e:self.report({'WARNING'},str(e));return {'CANCELLED'}
   return {'FINISHED'}
  try:fn('INVOKE_DEFAULT',op=='openxsi.delete_selection' or (op in {'openxsi.object_group','openxsi.component_cluster'} and props.get('action')=='CREATE'),**props)
  except RuntimeError as e:self.report({'WARNING'},str(e));return {'CANCELLED'}
  return {'FINISHED'}
class Reveal(bpy.types.Operator):
 bl_idname='openxsi.keyboard_reveal';bl_label='Unhide';bl_options={'REGISTER','UNDO'}
 components:bpy.props.BoolProperty()
 def execute(self,c):
  import viewport_behavior as vb
  if self.components:
   if c.mode!='EDIT_MESH':return {'CANCELLED'}
   vb.component_toggle(c,True)
  else:
   for o in c.view_layer.objects:o.hide_set(False)
  vb.refresh(c);return {'FINISHED'}
class Stop(bpy.types.Operator):
 bl_idname='openxsi.keyboard_stop';bl_label='Stop Playback'
 def execute(self,c):
  if c.screen.is_animation_playing:bpy.ops.screen.animation_cancel(restore_frame=False)
  return {'FINISHED'}
class Grid(bpy.types.Operator):
 bl_idname='openxsi.keyboard_grid';bl_label='Show/Hide Grid'
 def execute(self,c):
  c.space_data.overlay.show_floor=not c.space_data.overlay.show_floor;c.space_data.overlay.show_ortho_grid=c.space_data.overlay.show_floor;return {'FINISHED'}
class Deselect(bpy.types.Operator):
 bl_idname='openxsi.keyboard_deselect';bl_label='Deselect All'
 def execute(self,c):
  if c.mode=='EDIT_MESH':bpy.ops.mesh.select_all(action='DESELECT')
  elif c.mode=='OBJECT':
   for o in c.view_layer.objects:o.select_set(False)
   __import__('viewport_behavior').remember(c,[])
  else:return {'CANCELLED'}
  return {'FINISHED'}
def model():
 selected=next(r['id'] for r in ROWS if r['name']=='Raycast Polygon Select Tool');rows=[r for r in ROWS if r['group']=='XSI'];groups=sorted({r['group'] for r in ROWS})
 return dict(profiles=copy.deepcopy(PROFILES),name=ACTIVE,group='XSI',offset=max(0,next(i for i,r in enumerate(rows) if r['id']==selected)-5),group_offset=max(0,groups.index('XSI')-10),selected=selected,search='',typing=False,ctrl=False,shift=False,alt=False,message='',hits=[],drag=False)
def filtered(s):return [r for r in ROWS if r['group']==s['group'] and (not s['search'] or s['search'].casefold() in r['name'].casefold())]
def commit(s):
 global PROFILES,ACTIVE
 PROFILES=copy.deepcopy(s['profiles']);ACTIVE=s['name'];save();rebuild()
def diagram():
 rows=[['ESC']+['F'+str(i) for i in range(1,13)],['ACCENT_GRAVE']+DIGITS[1:]+['ZERO','MINUS','EQUAL','BACK_SPACE'],['TAB']+list('QWERTYUIOP')+['LEFT_BRACKET','RIGHT_BRACKET','BACK_SLASH'],['CAPSLOCK']+list('ASDFGHJKL')+['SEMI_COLON','QUOTE','RET'],['LEFT_SHIFT']+list('ZXCVBNM')+['COMMA','PERIOD','SLASH','RIGHT_SHIFT'],['LEFT_CTRL','LEFT_ALT','SPACE','RIGHT_ALT','RIGHT_CTRL']]
 extra=[['INSERT','HOME','PAGE_UP'],['DEL','END','PAGE_DOWN'],['UP_ARROW'],['LEFT_ARROW','DOWN_ARROW','RIGHT_ARROW']]
 pad=[['NUMPAD_SLASH','NUMPAD_ASTERIX','NUMPAD_MINUS'],['NUMPAD_7','NUMPAD_8','NUMPAD_9','NUMPAD_PLUS'],['NUMPAD_4','NUMPAD_5','NUMPAD_6'],['NUMPAD_1','NUMPAD_2','NUMPAD_3','NUMPAD_ENTER'],['NUMPAD_0','NUMPAD_PERIOD']]
 return rows,extra,pad
def draw():
 c=bpy.context;s=WINDOWS.get(c.window.as_pointer())
 if not s or c.region.type!='WINDOW':return
 import blf,xsi_layout as ui
 rect,_,_=ui.gpu_shapes();scale=c.preferences.system.ui_scale or 1;h=c.region.height/scale;w=c.region.width/scale
 def box(x,y,ww,hh,col):rect(x*scale,(h-y-hh)*scale,(x+ww)*scale,(h-y)*scale,col)
 def text(x,y,t,col=(.07,.07,.07,1),size=11):
  blf.size(0,size*scale);blf.color(0,*col);blf.position(0,x*scale,(h-y-size)*scale,0);blf.draw(0,str(t))
 def hit(x,y,ww,hh,action,title,col=(.75,.75,.74,1)):
  box(x,y,ww,hh,(.4,.4,.4,1));box(x+1,y+1,ww-2,hh-2,col);text(x+5,y+4,title);s['hits'].append((x,y,x+ww,y+hh,action))
 s['hits']=[];box(0,0,w,h,(.66,.65,.64,1));text(12,8,'Keyboard Mapping',size=14)
 hit(12,34,255,24,'maps',s['name']+'  v');hit(275,34,60,24,'new','New');hit(342,34,67,24,'remove','Remove');hit(416,34,112,24,'browser','View in Browser');hit(535,34,110,24,'import','Import XSI Map');hit(652,34,80,24,'rename','Rename')
 hit(12,67,633,24,'search',('Map name: '+s.get('name_buffer','')+'|' if s.get('naming') else 'Find: '+s['search']+('|' if s['typing'] else '')))
 text(12,99,'Group');text(230,99,'Command');text(625,99,'Binding');text(818,99,'Description / OpenXSI status')
 box(12,119,205,254,(.91,.90,.89,1));box(228,119,575,254,(.91,.90,.89,1))
 groups=sorted({r['group'] for r in ROWS});s['groups']=groups
 for i,g in enumerate(groups[s['group_offset']:s['group_offset']+12]):
  yy=121+i*21
  if g==s['group']:box(13,yy,203,21,(.72,.69,.75,1))
  text(18,yy+4,g[:28]);s['hits'].append((12,yy,217,yy+21,'group:'+g))
 for i,r in enumerate(filtered(s)[s['offset']:s['offset']+12]):
  yy=121+i*21
  if r['id']==s['selected']:box(229,yy,573,21,(.72,.69,.75,1))
  text(235,yy+4,r['name'][:54]);text(625,yy+4,label(effective(s['name'],r,s['profiles']))[:25]);s['hits'].append((228,yy,803,yy+21,'row:'+r['id']))
 r=BY_ID.get(s['selected']);b=effective(s['name'],r,s['profiles']) if r else None
 if r:
  text(818,124,r['name'][:37]);text(818,148,'Binding: '+label(b));text(818,175,'Viewport counterpart' if recipe(r) else 'Not implemented / reference only',(.15,.28,.15,1) if recipe(r) else (.48,.16,.1,1));text(818,198,'Scope: '+r['group']);text(818,221,'Default: '+label(binding(r)));text(818,246,'Factory map is read-only' if s['name']==FACTORY else 'Custom map: changes are staged')
  hit(818,277,76,24,'clear','Clear');hit(901,277,130,24,'capture','Press shortcut...');hit(818,309,213,24,'default','Restore selected default')
 hit(w-100,35,87,25,'ok','OK');hit(w-100,66,87,25,'cancel','Cancel')
 for i,(name,caption) in enumerate([('ctrl','Ctrl'),('shift','Shift'),('alt','Alt')]):hit(660+i*95,386,90,24,'mod:'+name,('x ' if s[name] else '  ')+caption)
 text(12,389,'Drag a command to a key, or select it and click a key. Custom maps only.')
 layers=dict(type='',ctrl=s['ctrl'],shift=s['shift'],alt=s['alt'])
 bound={effective(s['name'],r,s['profiles'])['type'] for r in ROWS if r['group']==s['group'] and effective(s['name'],r,s['profiles']) and all(effective(s['name'],r,s['profiles'])[k]==layers[k] for k in ['ctrl','shift','alt'])}
 for layout,x0,y0 in [(diagram()[0],20,432),(diagram()[1],745,474),(diagram()[2],900,432)]:
  for j,row in enumerate(layout):
   x=x0
   for key in row:
    ww=43
    if key=='SPACE':ww=230
    elif key in {'LEFT_SHIFT','RIGHT_SHIFT','BACK_SPACE'}:ww=65
    elif key in {'TAB','CAPSLOCK','RET','LEFT_CTRL','RIGHT_CTRL','LEFT_ALT','RIGHT_ALT'}:ww=58
    col=(.91,.79,.58,1) if key in bound else (.89,.87,.82,1)
    if b and b['type']==key and all(b[k]==layers[k] for k in ['ctrl','shift','alt']):col=(.94,.40,.36,1)
    short={'LEFT_SHIFT':'Shift','RIGHT_SHIFT':'Shift','LEFT_CTRL':'Ctrl','RIGHT_CTRL':'Ctrl','LEFT_ALT':'Alt','RIGHT_ALT':'Alt','LEFT_BRACKET':'[','RIGHT_BRACKET':']','BACK_SLASH':'\\','SEMI_COLON':';','QUOTE':"'",'ACCENT_GRAVE':'`','EQUAL':'=','MINUS':'-','BACK_SPACE':'Back','PERIOD':'.','COMMA':',','SLASH':'/','SPACE':'Space','CAPSLOCK':'Caps','PAGE_UP':'PgUp','PAGE_DOWN':'PgDn','UP_ARROW':'Up','DOWN_ARROW':'Dn','LEFT_ARROW':'Left','RIGHT_ARROW':'Right'}
    padshort={'NUMPAD_SLASH':'/','NUMPAD_ASTERIX':'*','NUMPAD_MINUS':'-','NUMPAD_PLUS':'+','NUMPAD_PERIOD':'.','NUMPAD_ENTER':'Enter'}
    title=short.get(key,padshort.get(key,key.replace('NUMPAD_','')));title=str(DIGITS.index(key)) if key in DIGITS else title
    hit(x,y0+j*38,ww-3,34,'key:'+key,title,col);x+=ww
 text(14,h-48,s['message'][:150],(.45,.08,.06,1));text(14,h-26,'Amber: assigned in group   Red: selected command   Native inventory: '+str(len(ROWS))+' entries / '+str(REFERENCE['groups'])+' groups')
 if s.get('maps_open'):
  for i,name in enumerate([FACTORY]+list(s['profiles'])):hit(12,59+i*25,255,25,'map:'+name,name)
def new_map(s):
 base='Custom Key Map';i=1
 while base+' '+str(i) in s['profiles']:i+=1
 name=base+' '+str(i);s['profiles'][name]=copy.deepcopy(s['profiles'].get(s['name'],dict(bindings={})));s['name']=name;s['message']='Custom copy created. OK saves and activates; Cancel discards.'
def browser(s):
 p=ROOT/'profile/keymap-review.html';p.parent.mkdir(parents=True,exist_ok=True)
 body=''.join('<tr><td>'+html.escape(r['group'])+'</td><td>'+html.escape(r['name'])+'</td><td>'+html.escape(label(effective(s['name'],r,s['profiles'])))+'</td><td>'+('Viewport counterpart' if recipe(r) else 'Reference only')+'</td></tr>' for r in ROWS)
 p.write_text('<!doctype html><meta charset="utf-8"><title>OpenXSI Key Map</title><h1>'+html.escape(s['name'])+'</h1><table border="1"><tr><th>Group</th><th>Command</th><th>Binding</th><th>Status</th></tr>'+body+'</table>',encoding='utf-8');bpy.ops.wm.url_open(url=p.as_uri())
def read_native(path):
 tree=ET.parse(path);km=tree.getroot().find('keymap')
 if km is None:raise ValueError('Not an XSI key map')
 overrides={};unknown=0
 for group in km.findall('keylist'):
  seen={}
  for key in group.findall('key'):
   guid=key.get('guid','');idx=seen.get(guid,0);seen[guid]=idx+1;identity=group.get('guid','')+':'+guid+':'+str(idx)
   if identity in BY_ID:overrides[identity]=binding(key.attrib)
   else:unknown+=1
 return overrides,unknown
class ImportMap(bpy.types.Operator):
 bl_idname='openxsi.import_keymap';bl_label='Import XSI Key Map'
 filepath:bpy.props.StringProperty(subtype='FILE_PATH');filter_glob:bpy.props.StringProperty(default='*.xsikm',options={'HIDDEN'})
 owner:bpy.props.StringProperty(options={'HIDDEN'})
 def invoke(self,c,e):self.owner=str(c.window.as_pointer());c.window_manager.fileselect_add(self);return {'RUNNING_MODAL'}
 def execute(self,c):
  s=WINDOWS.get(int(self.owner) if self.owner else c.window.as_pointer())
  if not s:return {'CANCELLED'}
  try:
   overrides,unknown=read_native(self.filepath);new_map(s);s['profiles'][s['name']]['bindings'].update(overrides)
   s['message']=str(len(overrides))+' entries imported; '+str(unknown)+' unknown command entries skipped. OK saves.'
  except (OSError,ET.ParseError,ValueError) as e:self.report({'ERROR'},str(e));return {'CANCELLED'}
  return {'FINISHED'}
class Editor(bpy.types.Operator):
 bl_idname='openxsi.keyboard_mapping';bl_label='Keyboard Mapping'
 def execute(self,c):
  import main_menu_bar as bar
  w,a=bar.main_context(c)
  if not a:return {'CANCELLED'}
  before={w.as_pointer() for w in c.window_manager.windows};native=__import__('sphere_window').native_windows()
  with c.temp_override(window=w,area=a,region=next(r for r in a.regions if r.type=='WINDOW')):bpy.ops.screen.area_dupli('INVOKE_DEFAULT')
  new=next(w for w in c.window_manager.windows if w.as_pointer() not in before);screen=new.screen
  for k in list(screen.keys()):
   if k.startswith('openxsi_'):del screen[k]
  screen['openxsi_floating_menu']=True;screen['openxsi_keyboard_editor']=True;sp=screen.areas[0].spaces.active
  sp.show_region_header=False;sp.show_region_toolbar=False;sp.show_region_ui=False;sp.show_region_hud=False;sp.show_gizmo=False;sp.overlay.show_overlays=False
  WINDOWS[new.as_pointer()]=model()
  with c.temp_override(window=new,area=screen.areas[0],region=next(r for r in screen.areas[0].regions if r.type=='WINDOW')):bpy.ops.openxsi.keyboard_events('INVOKE_DEFAULT')
  bar.size_window(native,'Keyboard Mapping | OpenXSI',1160,790);return {'FINISHED'}
class Events(bpy.types.Operator):
 bl_idname='openxsi.keyboard_events';bl_label='Keyboard Mapping Events'
 def invoke(self,c,e):self.window=c.window;self.area=c.area;c.window_manager.modal_handler_add(self);return {'RUNNING_MODAL'}
 def modal(self,c,e):
  if c.window!=self.window or c.area!=self.area:return {'PASS_THROUGH'}
  s=WINDOWS.get(c.window.as_pointer())
  if not s:return {'CANCELLED'}
  self.area.tag_redraw();scale=c.preferences.system.ui_scale or 1;x=e.mouse_region_x/scale;y=(c.region.height-e.mouse_region_y)/scale
  if s.get('capture') and e.value=='PRESS' and e.type not in {'LEFT_CTRL','RIGHT_CTRL','LEFT_SHIFT','RIGHT_SHIFT','LEFT_ALT','RIGHT_ALT','MOUSEMOVE','LEFTMOUSE','RIGHTMOUSE','MIDDLEMOUSE','WHEELUPMOUSE','WHEELDOWNMOUSE'}:
   s['capture']=False
   if e.type!='ESC':self.bind(s,dict(type=e.type,ctrl=e.ctrl,shift=e.shift,alt=e.alt))
   return {'RUNNING_MODAL'}
  if s.get('naming') and e.value=='PRESS':
   if e.type=='ESC':s['naming']=False
   elif e.type=='RET':
    name=s['name_buffer'].strip()
    if name and name!=FACTORY and (name==s['name'] or name not in s['profiles']):
     profile=s['profiles'].pop(s['name']);s['profiles'][name]=profile;s['name']=name;s['naming']=False;s['message']='Map renamed. OK saves; Cancel discards.'
    else:s['message']='Choose a unique, nonempty custom-map name.'
   elif e.type=='BACK_SPACE':s['name_buffer']=s['name_buffer'][:-1]
   elif e.unicode and e.unicode.isprintable():s['name_buffer']+=e.unicode
   return {'RUNNING_MODAL'}
  if s['typing'] and e.value=='PRESS':
   if e.type in {'RET','ESC'}:s['typing']=False
   elif e.type=='BACK_SPACE':s['search']=s['search'][:-1];s['offset']=0
   elif e.unicode and e.unicode.isprintable():s['search']+=e.unicode;s['offset']=0
   return {'RUNNING_MODAL'}
  if e.type in {'WHEELUPMOUSE','WHEELDOWNMOUSE'}:
   name='group_offset' if x<218 else 'offset';limit=len(s.get('groups',[])) if x<218 else len(filtered(s));s[name]=max(0,min(max(0,limit-12),s[name]+(-3 if e.type=='WHEELUPMOUSE' else 3)))
  if e.type=='ESC' and e.value=='PRESS':return self.close(c)
  hit=next((v[4] for v in reversed(s['hits']) if v[0]<=x<v[2] and v[1]<=y<v[3]),'')
  if e.type=='LEFTMOUSE' and e.value=='PRESS':
   if hit.startswith('row:'):
    s['selected']=hit[4:];s['drag']=True;b=effective(s['name'],BY_ID[s['selected']],s['profiles'])
    if b:
     for mod in ['ctrl','shift','alt']:s[mod]=b[mod]
   elif hit.startswith('key:'):self.bind(s,dict(type=hit[4:],ctrl=s['ctrl'],shift=s['shift'],alt=s['alt']))
   elif hit.startswith('group:'):s['group']=hit[6:];s['offset']=0;s['search']='';s['selected']=next(r['id'] for r in ROWS if r['group']==s['group'])
   elif hit.startswith('mod:'):s[hit[4:]]=not s[hit[4:]]
   elif hit=='new':new_map(s)
   elif hit=='rename':
    if s['name']==FACTORY:s['message']='Create a custom map before renaming.'
    else:s['naming']=True;s['name_buffer']='';s['message']='Type a custom map name, then press Enter. Escape cancels.'
   elif hit=='remove':
    if s['name']!=FACTORY:s['profiles'].pop(s['name']);s['name']=FACTORY
   elif hit=='maps':s['maps_open']=not s.get('maps_open',False)
   elif hit.startswith('map:'):s['name']=hit[4:];s['maps_open']=False
   elif hit=='clear':self.bind(s,None)
   elif hit=='default':self.bind(s,binding(BY_ID[s['selected']]))
   elif hit=='search':s['typing']=True
   elif hit=='capture':s['capture']=True;s['message']='Press a shortcut; Escape cancels capture.'
   elif hit=='browser':browser(s)
   elif hit=='import':bpy.ops.openxsi.import_keymap('INVOKE_DEFAULT')
   elif hit=='ok':commit(s);return self.close(c)
   elif hit=='cancel':return self.close(c)
  elif e.type=='LEFTMOUSE' and e.value=='RELEASE' and s['drag']:
   s['drag']=False
   if hit.startswith('key:'):self.bind(s,dict(type=hit[4:],ctrl=e.ctrl or s['ctrl'],shift=e.shift or s['shift'],alt=e.alt or s['alt']))
  return {'RUNNING_MODAL'}
 def bind(self,s,b):
  try:assign(s['name'],BY_ID[s['selected']],b,s['profiles']);s['message']='Binding updated. OK saves; Cancel discards.'
  except ValueError as e:s['message']=str(e)
 def close(self,c):
  WINDOWS.pop(c.window.as_pointer(),None);bpy.ops.wm.window_close();return {'FINISHED'}
@persistent
def loaded(_):WINDOWS.clear()
def cleanup():
 live={w.as_pointer() for w in bpy.context.window_manager.windows}
 for ptr in list(WINDOWS):
  if ptr not in live:WINDOWS.pop(ptr,None)
 return .5
CLASSES=[Unassigned,Dispatch,Reveal,Stop,Grid,Deselect,ImportMap,Editor,Events]
def register():
 global ACTIVE,PROFILES,HANDLE,PREVIOUS
 for cls in CLASSES:bpy.utils.register_class(cls)
 try:
  saved=json.loads(STORE.read_text(encoding='utf-8'));PROFILES=saved['profiles'];ACTIVE=saved['active']
  if ACTIVE!=FACTORY and ACTIVE not in PROFILES:ACTIVE=FACTORY
 except (OSError,ValueError,KeyError):PROFILES={};ACTIVE=FACTORY
 import menu_system
 PREVIOUS=menu_system.COMMANDS.get('File/Keyboard Mapping...');menu_system.COMMANDS['File/Keyboard Mapping...']=('openxsi.keyboard_mapping',{})
 HANDLE=bpy.types.SpaceView3D.draw_handler_add(draw,(),'WINDOW','POST_PIXEL');bpy.app.handlers.load_pre.append(loaded);bpy.app.timers.register(cleanup,first_interval=.5,persistent=True);rebuild()
def unregister():
 global HANDLE
 clear_runtime();WINDOWS.clear()
 if bpy.app.timers.is_registered(cleanup):bpy.app.timers.unregister(cleanup)
 if loaded in bpy.app.handlers.load_pre:bpy.app.handlers.load_pre.remove(loaded)
 if HANDLE:bpy.types.SpaceView3D.draw_handler_remove(HANDLE,'WINDOW');HANDLE=None
 import menu_system
 if PREVIOUS is None:menu_system.COMMANDS.pop('File/Keyboard Mapping...',None)
 else:menu_system.COMMANDS['File/Keyboard Mapping...']=PREVIOUS
 for cls in reversed(CLASSES):bpy.utils.unregister_class(cls)
