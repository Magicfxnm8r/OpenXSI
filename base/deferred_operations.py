"""The 22 deferred original catalog routes, now backed by evaluated counterparts."""
import control_objects,projection_links,hierarchy_overrides,surface_extract,implicit_bone,brush_editor
MODULES=[control_objects,projection_links,hierarchy_overrides,surface_extract,implicit_bone,brush_editor]
MAPPINGS={path:entry for module in MODULES for path,entry in module.MAPPINGS.items()}
assert len(MAPPINGS)==22
NOTE='Evaluated OpenXSI counterpart; see DEFERRED-OPERATIONS-0.401.md for supported cases, native evidence and remaining differences.'
def available(path,c):
 op,props=MAPPINGS[path]
 if op=='openxsi.brush_properties':return c.active_object is not None and c.active_object.type=='MESH' and c.mode in {'OBJECT','PAINT_WEIGHT','PAINT_VERTEX','SCULPT'} and not c.active_object.library and not c.active_object.data.library
 if op=='openxsi.contour_stretch':
  o=c.active_object;return c.mode in {'OBJECT','EDIT_MESH'} and o is not None and o.type=='MESH' and not o.library and not o.data.library and o.data.users==1
 if c.mode!='OBJECT':return False
 if op=='openxsi.extract_surface_curve':return c.active_object is not None and c.active_object.type=='SURFACE'
 if op=='openxsi.store_override':return c.active_object is not None and not c.active_object.library and not c.active_object.data.library
 if op=='openxsi.contour_stretch':return projection_links.editable(c.active_object)
 if op=='openxsi.projection_link':return c.active_object is not None and any(projection_links.editable(o) for o in c.selected_objects)
 return True
def install(menus):
 for path,entry in MAPPINGS.items():menus.COMMANDS[path]=entry;menus.NOTES[path]=NOTE
def register():
 for module in MODULES:module.register()
def unregister():
 for module in reversed(MODULES):module.unregister()
