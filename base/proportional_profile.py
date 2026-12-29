"""Persistent Bezier influence profile and animatable tool settings."""
import json,math
import bpy
from bpy.app.handlers import persistent

DEFAULT=[dict(x=0.,y=1.,left=[-1/3,1.],right=[1/3,1.]),dict(x=1.,y=0.,left=[2/3,0.],right=[4/3,0.])]

def points(scene):
    try:
        value=json.loads(scene.openxsi_prop_curve)
        if len(value)>=2:return value
    except (ValueError,TypeError):pass
    return json.loads(json.dumps(DEFAULT))

def store(scene,value):
    scene.openxsi_prop_curve=json.dumps(value,separators=(',',':'));scene.openxsi_prop_custom=True

def preset(scene,kind):
    from proportional_preview import falloff
    if kind=='SMOOTH':knots=json.loads(json.dumps(DEFAULT))
    else:
        count=1 if kind in {'LINEAR','CONSTANT'} else 16
        knots=[]
        for i in range(count+1):
            x=i/count;y=falloff(x,1,kind) if i<count else (1. if kind=='CONSTANT' else 0.)
            knots.append(dict(x=x,y=y,left=[x,y],right=[x,y]))
        for i in range(len(knots)):tangent(knots,i,False)
    scene.openxsi_prop_curve=json.dumps(knots);scene.openxsi_prop_custom=False
    scene.tool_settings.proportional_edit_falloff=kind

def cubic(a,b,c,d,t):return (1-t)**3*a+3*(1-t)**2*t*b+3*(1-t)*t*t*c+t**3*d

def evaluate(knots,x):
    if x<=knots[0]['x']:return knots[0]['y']
    if x>=knots[-1]['x']:return knots[-1]['y']
    for a,b in zip(knots,knots[1:]):
        if a['x']<=x<=b['x']:
            lo=0.;hi=1.
            for _ in range(32):
                t=(lo+hi)/2
                if cubic(a['x'],a['right'][0],b['left'][0],b['x'],t)<x:lo=t
                else:hi=t
            return max(0.,min(1.,cubic(a['y'],a['right'][1],b['left'][1],b['y'],(lo+hi)/2)))
    return 0.

def sampler(scene):
    from proportional_preview import falloff
    knots=points(scene);custom=scene.openxsi_prop_custom;kind=scene.tool_settings.proportional_edit_falloff;bias=scene.openxsi_prop_bias
    def sample(distance,radius,unused=None):
        if radius<=0 or distance>=radius:return 0.
        y=evaluate(knots,max(0.,distance/radius)) if custom else falloff(distance,radius,kind)
        # Schlick bias: neutral at .5, preserves endpoints and monotonicity.
        if bias<=0:return 1. if y>=1 else 0.
        if bias>=1:return 1. if y>0 else 0.
        return y/(((1/bias)-2)*(1-y)+1) if y else 0.
    return sample

def needed(c):
    s=c.scene;o=c.active_object
    return bool(o and o.type=='MESH' and o.mode=='EDIT' and s.tool_settings.use_proportional_edit and (s.openxsi_prop_custom or abs(s.openxsi_prop_bias-.5)>1e-6))

def move_point(knots,index,x,y,handle=None):
    p=knots[index];y=max(0.,min(1.,y))
    low=knots[index-1]['x'] if index else -.4;high=knots[index+1]['x'] if index+1<len(knots) else 1.4
    if handle:
        x=max(low,min(p['x'],x)) if handle=='left' else max(p['x'],min(high,x))
        p[handle]=[x,y];return
    x=p['x'] if index in {0,len(knots)-1} else max(low+.001,min(high-.001,x))
    dx=x-p['x'];dy=y-p['y'];p['x']=x;p['y']=y
    for key in ['left','right']:p[key]=[p[key][0]+dx,max(0.,min(1.,p[key][1]+dy))]
    p['left'][0]=max(low,min(x,p['left'][0]));p['right'][0]=max(x,min(high,p['right'][0]))
    if index:knots[index-1]['right'][0]=min(x,knots[index-1]['right'][0])
    if index+1<len(knots):knots[index+1]['left'][0]=max(x,knots[index+1]['left'][0])

def tangent(knots,index,smooth):
    p=knots[index]
    for key,j in [('left',index-1),('right',index+1)]:
        if 0<=j<len(knots):
            q=knots[j];dx=(q['x']-p['x'])/3
            slope=0. if smooth else (q['y']-p['y'])/(q['x']-p['x'])
            p[key]=[p['x']+dx,max(0.,min(1.,p['y']+dx*slope))]

def distance_update(s,c):s.tool_settings.proportional_size=s.openxsi_prop_distance

def ensure(s):
    if not s.is_property_set('openxsi_prop_distance'):s.openxsi_prop_distance=s.tool_settings.proportional_size

@persistent
def sync(s,depsgraph=None):
    if s.is_property_set('openxsi_prop_distance'):
        radius=s.openxsi_prop_distance
        for f in __import__('sphere_window').curves(s):
            if f.data_path=='openxsi_prop_distance' and not f.mute:radius=f.evaluate(s.frame_current+s.frame_subframe);break
        s.tool_settings.proportional_size=max(.0001,radius)

def key_state(s,path):
    for f in __import__('sphere_window').curves(s):
        if f.data_path==path:
            return 'KEY' if any(abs(k.co.x-s.frame_current)<.001 for k in f.keyframe_points) else 'ANIMATED'
    return 'NONE'

class Key(bpy.types.Operator):
    bl_idname='openxsi.prop_key';bl_label='Proportional Animation Key';bl_options={'UNDO'}
    path:bpy.props.StringProperty(default='openxsi_prop_distance')
    remove:bpy.props.BoolProperty(default=False)
    def execute(self,c):
        if self.path not in {'openxsi_prop_distance','openxsi_prop_bias'}:return {'CANCELLED'}
        ensure(c.scene)
        try:
            if self.remove:c.scene.keyframe_delete(data_path=self.path)
            else:c.scene.keyframe_insert(data_path=self.path,group='MoveProportional')
        except RuntimeError:return {'CANCELLED'}
        __import__('proportional_canvas').redraw();return {'FINISHED'}

def register():
    bpy.types.Scene.openxsi_prop_curve=bpy.props.StringProperty(default='')
    bpy.types.Scene.openxsi_prop_custom=bpy.props.BoolProperty(default=False)
    bpy.types.Scene.openxsi_prop_distance=bpy.props.FloatProperty(default=1.,min=.0001,soft_max=20.,update=distance_update)
    bpy.types.Scene.openxsi_prop_bias=bpy.props.FloatProperty(default=.5,min=0.,max=1.)
    bpy.utils.register_class(Key);bpy.app.handlers.frame_change_post.append(sync)
    __import__('proportional_transform').register()

def unregister():
    __import__('proportional_transform').unregister()
    if sync in bpy.app.handlers.frame_change_post:bpy.app.handlers.frame_change_post.remove(sync)
    bpy.utils.unregister_class(Key)
    for name in ['curve','custom','distance','bias']:delattr(bpy.types.Scene,'openxsi_prop_'+name)

