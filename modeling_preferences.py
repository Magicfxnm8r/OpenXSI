"""OpenXSI-owned Modeling preferences, independent of scene and project lists."""
import json,bpy
from bpy.app.handlers import persistent
def path():return __import__('project_manager').registry_path().with_name('modeling-preferences.json')
def read():
 if not path().exists():return True
 data=json.loads(path().read_text(encoding='utf-8'))
 if not isinstance(data,dict) or type(data.get('construction_auto_update')) is not bool:raise ValueError('Invalid Modeling preferences')
 return data['construction_auto_update']
def write(value):
 if type(value) is not bool:raise ValueError('Auto Update must be enabled or disabled')
 __import__('project_store').atomic(path(),json.dumps({'version':1,'construction_auto_update':bool(value)},indent=2));apply()
@persistent
def apply(*_):
 try:value=read()
 except (OSError,ValueError) as error:print('OpenXSI Modeling preferences: '+str(error));return
 for scene in bpy.data.scenes:scene.openxsi_construction_auto_update=value
def register():
 apply();bpy.app.handlers.load_post.append(apply)
def unregister():
 if apply in bpy.app.handlers.load_post:bpy.app.handlers.load_post.remove(apply)

