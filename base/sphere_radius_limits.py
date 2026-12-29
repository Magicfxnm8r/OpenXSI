"""Native-observed static radius input with last-successful mesh evaluation."""
import math,sys
FLOAT_MAX=3.4028234663852886e38
DOUBLE_MAX=sys.float_info.max

def field_value(context,key):
 st=context.screen.openxsi_sphere_editor
 obj=context.scene.objects.get(st.object_name)
 if key=='radius' and obj and obj.get('openxsi_sphere'):return float(obj['openxsi_sphere']['radius'])
 return getattr(st,key)

def set_radius(context,st,obj,value):
 import sphere_parameters as sp,sphere_window as sw
 if not math.isfinite(value) or value>DOUBLE_MAX:raise ValueError('Radius must be a finite double')
 if value>FLOAT_MAX and (context.scene.tool_settings.use_keyframe_insert_auto or sw.animated(obj,'radius')):raise ValueError('Extreme radius is supported for static parameters; float animation curves cannot retain this range')
 changed=obj['openxsi_sphere']['radius']!=value;values={key:getattr(st,key) for key in sp.PARAMETERS};values['radius']=value
 sp.replace_geometry(obj,values)
 obj['openxsi_sphere']['radius']=value
 sw.SYNCING+=1
 try:st.radius=min(value,FLOAT_MAX)
 finally:sw.SYNCING-=1
 if changed and context.scene.tool_settings.use_keyframe_insert_auto:sw.key_parameter(context,st,'radius')
 sw.refresh(context)
