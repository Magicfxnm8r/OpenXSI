"""Native catalog file-exchange entry points with explicit host format backends.
These open real import/export tools. They do not claim native dialog or shader parity.
"""
import bpy
MAPPINGS={
 'File/Import/Biovision File...':('import_anim.bvh',dict(axis_forward='-Z',axis_up='Y',global_scale=1.0,use_fps_scale=True,update_scene_fps=False,update_scene_duration=False)),
 'File/Import/Obj File...':('wm.obj_import',dict(forward_axis='NEGATIVE_Z',up_axis='Y')),
 'File/Export/Obj File...':('wm.obj_export',dict(export_selected_objects=True,forward_axis='NEGATIVE_Z',up_axis='Y',check_existing=True)),
 'File/Import/Import FBX...':('wm.fbx_import',dict(global_scale=100.0)),
 'File/Crosswalk/Import FBX...':('wm.fbx_import',dict(global_scale=100.0)),
 'File/Export/Export FBX...':('export_scene.fbx',dict(use_selection=True,global_scale=.01,axis_forward='-Z',axis_up='Y',check_existing=True)),
 'File/Crosswalk/Export FBX...':('export_scene.fbx',dict(use_selection=True,global_scale=.01,axis_forward='-Z',axis_up='Y',check_existing=True)),
 'File/Alembic/Import Alembic...':('wm.alembic_import',dict(set_frame_range=False,as_background_job=False)),
 'File/Alembic/Export Alembic...':('wm.alembic_export',dict(selected=True,as_background_job=False,check_existing=True))}

def available(path,c):
 if c.mode!='OBJECT':return False
 op,props=MAPPINGS[path];namespace,name=op.split('.')
 try:getattr(getattr(bpy.ops,namespace),name).get_rna_type()
 except (AttributeError,RuntimeError):return False
 return bool(c.selected_objects) if 'export' in op.lower() else True

def install(menus):
 for path,entry in MAPPINGS.items():
  menus.COMMANDS[path]=entry
  menus.NOTES[path]='Real '+('selected-object export' if 'export' in entry[0].lower() else 'file import')+' through Blender. OBJ uses Y-up coordinates; FBX honors format axes and normalizes centimeters to OpenXSI units. Native XSI property dialogs, shaders, ICE/hair and exact format round trips remain unverified.'

