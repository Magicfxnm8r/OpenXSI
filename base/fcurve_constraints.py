"""Persistent OpenXSI key-axis constraints on native Blender actions."""
import json
PROPERTY='openxsi_key_constraints'
TIME=1
VALUE=2

def token(curve):
    action=curve.id_data;slot=0
    for layer in getattr(action,'layers',[]):
        for strip in layer.strips:
            for bag in getattr(strip,'channelbags',[]):
                if any(fc==curve for fc in bag.fcurves):slot=bag.slot_handle;break
    return json.dumps([slot,curve.data_path,curve.array_index],separators=(',',':'))

def read(curve):
    try:return json.loads(curve.id_data.get(PROPERTY,'{}'))
    except (ValueError,TypeError):return {}

def flags(curve,key):
    rows=read(curve).get(token(curve),[])
    return next((int(mask) for frame,mask in rows if abs(frame-key.co.x)<1e-5),0)

def write(curve,rows):
    data=read(curve);name=token(curve)
    rows=[[float(frame),int(mask)&3] for frame,mask in rows if mask&3]
    if rows:data[name]=rows
    else:data.pop(name,None)
    if data:curve.id_data[PROPERTY]=json.dumps(data,separators=(',',':'))
    elif PROPERTY in curve.id_data:del curve.id_data[PROPERTY]

def toggle(curve,selected,axis):
    selected=set(selected);values=[flags(curve,key) for key in curve.keyframe_points]
    unlock=bool(selected) and all(values[j]&axis for j in selected)
    for j in selected:values[j]=(values[j]&~axis) if unlock else values[j]|axis
    write(curve,[(key.co.x,values[j]) for j,key in enumerate(curve.keyframe_points)])

def enforce(curves,before):
    """Preserve locked coordinates, remapping flags after ordered key movement."""
    for curve,saved in zip(curves,before):
        if len(curve.keyframe_points)!=len(saved):
            write(curve,[(key.co.x,flags(curve,key)) for key in curve.keyframe_points]);continue
        changed=False;rows=[]
        for key,old in zip(curve.keyframe_points,saved):
            mask=old.get('constraints',0);moved=any(abs(key.co[i]-old['co'][i])>1e-6 for i in (0,1))
            if mask and moved:
                for axis in (0,1):
                    if mask&(1<<axis):
                        delta=old['co'][axis]-key.co[axis]
                        key.co[axis]+=delta;key.handle_left[axis]+=delta;key.handle_right[axis]+=delta
                changed=True
            rows.append((key.co.x,mask if moved else flags(curve,key)))
        if changed:write(curve,rows)
