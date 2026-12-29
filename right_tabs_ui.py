"""UI drawing, Softimage Command History & icons for right_tabs_ext."""
import bpy,gpu,right_tabs_panels as rpan

TABS=('MCP','KP/L','PPG');ALL_CH=('SX','SY','SZ','RX','RY','RZ','TX','TY','TZ')
CMD_LOG=[];POPUP_OPEN=False;POPUP_HOVER=-1;POPUP_SCROLL=0
XSI_MAP={'mesh.primitive_uv_sphere_add':'CreatePrim "Sphere", "MeshSurface"','mesh.primitive_ico_sphere_add':'CreatePrim "GeoSphere", "MeshSurface"','mesh.primitive_cube_add':'CreatePrim "Cube", "MeshSurface"','mesh.primitive_cylinder_add':'CreatePrim "Cylinder", "MeshSurface"','mesh.primitive_cone_add':'CreatePrim "Cone", "MeshSurface"','mesh.primitive_torus_add':'CreatePrim "Torus", "MeshSurface"','mesh.primitive_plane_add':'CreatePrim "Grid", "MeshSurface"','mesh.primitive_grid_add':'CreatePrim "Grid", "MeshSurface"','mesh.primitive_circle_add':'CreatePrim "Disc", "MeshSurface"','openxsi.sphere_parameters':'CreatePrim "Sphere", "MeshSurface"','openxsi.cube_parameters':'CreatePrim "Cube", "MeshSurface"','openxsi.cylinder_parameters':'CreatePrim "Cylinder", "MeshSurface"','openxsi.cone_parameters':'CreatePrim "Cone", "MeshSurface"','openxsi.torus_parameters':'CreatePrim "Torus", "MeshSurface"','openxsi.grid_parameters':'CreatePrim "Grid", "MeshSurface"','openxsi.disc_parameters':'CreatePrim "Disc", "MeshSurface"','object.add':'GetPrim "Null"','object.empty_add':'GetPrim "Null"','object.camera_add':'GetPrimCamera','object.light_add':'GetPrimLight','object.armature_add':'CreateSkeleton','curve.primitive_bezier_curve_add':'CreateCurve "Bezier"','curve.primitive_nurbs_curve_add':'CreateCurve "Nurbs"','curve.primitive_bezier_circle_add':'CreateCurve "Circle"','transform.translate':'Translate','transform.rotate':'Rotate','transform.resize':'Scale','object.delete':'DeleteObj','object.duplicate_move':'Duplicate','object.parent_set':'ParentObj','object.parent_clear':'CutObj','openxsi.key_marked':'SaveKey','openxsi.transform_key':'SaveKey','sphere - polygon mesh geometry':'CreatePrim "Sphere", "MeshSurface"','cube - polygon mesh geometry':'CreatePrim "Cube", "MeshSurface"','cylinder - polygon mesh geometry':'CreatePrim "Cylinder", "MeshSurface"','cone - polygon mesh geometry':'CreatePrim "Cone", "MeshSurface"','torus - polygon mesh geometry':'CreatePrim "Torus", "MeshSurface"','grid - polygon mesh geometry':'CreatePrim "Grid", "MeshSurface"','disc - polygon mesh geometry':'CreatePrim "Disc", "MeshSurface"','sphereparameters':'CreatePrim "Sphere", "MeshSurface"','cubeparameters':'CreatePrim "Cube", "MeshSurface"','cylinderparameters':'CreatePrim "Cylinder", "MeshSurface"','coneparameters':'CreatePrim "Cone", "MeshSurface"','torusparameters':'CreatePrim "Torus", "MeshSurface"','gridparameters':'CreatePrim "Grid", "MeshSurface"','discparameters':'CreatePrim "Disc", "MeshSurface"','null - property':'GetPrim "Null"'}

def to_xsi_cmd(raw):
    s=(raw or '').strip()
    if not s or s.startswith(('Selected:','Executed:','Error:')):return ''
    low=s.lower()
    if low in XSI_MAP:return XSI_MAP[low]
    if not s.startswith('bpy.ops.'):return s
    head,_,_=s[8:].partition('(')
    if head.lower() in XSI_MAP:return XSI_MAP[head.lower()]
    parts=head.split('.')
    return ''.join(w.title() for w in parts[-1].split('_')) if parts else s

def log_cmd(label,py_code=None):
    lbl=to_xsi_cmd(label)
    if not lbl:return
    py=(py_code or label).strip()
    if CMD_LOG:
        if CMD_LOG[-1]==(lbl,py):return
    CMD_LOG.append((lbl,py))

def active_tab(c):return c.screen.get('openxsi_right_tab','MCP') if c and c.screen else 'MCP'
def marked_channels(sc):return {x for x in (sc.get('openxsi_marked_channels',','.join(ALL_CH)) if sc else ','.join(ALL_CH)).split(',') if x}
def set_marked(sc,chs):sc['openxsi_marked_channels']=','.join(ch for ch in ALL_CH if ch in chs)
def draw_kpl(layout,c):rpan.draw_kpl(layout,c,marked_channels(c.scene),ALL_CH)
def draw_ppg(layout,c):rpan.draw_ppg(layout,c)

def _iter_obj_fcurves(obj):
    adt = getattr(obj, 'animation_data', None)
    if not adt or not adt.action:
        return
    act = adt.action
    if hasattr(act, 'layers'):
        for layer in act.layers:
            for strip in getattr(layer, 'strips', []):
                for bag in getattr(strip, 'channelbags', []):
                    yield from getattr(bag, 'fcurves', ())
    elif hasattr(act, 'fcurves'):
        yield from act.fcurves

def key_state_at_frame(c):
    """Return 'KEYED' (red), 'ANIMATED' (green), or 'NONE' (gray) for active object/pose bone."""
    sc = c.scene
    obj = c.active_object
    if not obj or not sc:
        return 'NONE'
    f = float(sc.frame_current)
    is_pose = (obj.type == 'ARMATURE' and c.mode == 'POSE' and c.active_pose_bone is not None)
    prefix = f'pose.bones["{c.active_pose_bone.name}"].' if is_pose else None
    has_any = False
    for fc in _iter_obj_fcurves(obj):
        if prefix is not None and not fc.data_path.startswith(prefix):
            continue
        if not fc.keyframe_points:
            continue
        has_any = True
        for kp in fc.keyframe_points:
            if abs(kp.co.x - f) < 0.05:
                return 'KEYED'
    return 'ANIMATED' if has_any else 'NONE'

def key_marked(c):
    sc=c.scene;chs=marked_channels(sc)
    if not chs:return False
    f=sc.frame_current;pmap={'S':('scale','Scale'),'R':('rotation_euler','Rotation'),'T':('location','Location')};amap={'X':0,'Y':1,'Z':2}
    obj_act=c.active_object
    if obj_act and obj_act.type=='ARMATURE' and c.mode=='POSE':
        bones=list(c.selected_pose_bones or ([c.active_pose_bone] if c.active_pose_bone else []))
        if not bones:return False
        for pb in bones:
            for p,(prop,_) in pmap.items():
                for a,idx in amap.items():
                    if p+a not in chs:continue
                    if prop=='rotation_euler' and pb.rotation_mode=='QUATERNION':
                        pb.keyframe_insert('rotation_quaternion',index=0,frame=f,group=pb.name)
                        pb.keyframe_insert('rotation_quaternion',index=idx+1,frame=f,group=pb.name)
                    elif prop=='rotation_euler' and pb.rotation_mode=='AXIS_ANGLE':
                        pb.keyframe_insert('rotation_axis_angle',index=idx+1,frame=f,group=pb.name)
                    else:
                        pb.keyframe_insert(prop,index=idx,frame=f,group=pb.name)
        import footer_controls as footer
        log_cmd('SaveKey','bpy.ops.openxsi.key_marked()');footer.record('bpy.ops.openxsi.key_marked()');footer.notice(c,f'Keyed {len(bones)} bone(s) ({len(chs)} ch) at frame {f}')
        for a in c.screen.areas:a.tag_redraw()
        return True
    objs=list(c.selected_objects)
    if not objs:return False
    for obj in objs:
        for p,(prop,grp) in pmap.items():
            for a,idx in amap.items():
                if p+a not in chs:continue
                if prop=='rotation_euler' and obj.rotation_mode=='QUATERNION':
                    obj.keyframe_insert('rotation_quaternion',index=0,frame=f,group='Rotation')
                    obj.keyframe_insert('rotation_quaternion',index=idx+1,frame=f,group='Rotation')
                elif prop=='rotation_euler' and obj.rotation_mode=='AXIS_ANGLE':
                    obj.keyframe_insert('rotation_axis_angle',index=idx+1,frame=f,group='Rotation')
                else:obj.keyframe_insert(prop,index=idx,frame=f,group=grp)
    import footer_controls as footer
    log_cmd('SaveKey','bpy.ops.openxsi.key_marked()');footer.record('bpy.ops.openxsi.key_marked()');footer.notice(c,f'Keyed {len(chs)} marked channel(s) at frame {f}')
    for a in c.screen.areas:a.tag_redraw()
    return True

def remove_key_marked(c):
    sc=c.scene;chs=marked_channels(sc)
    if not chs:return False
    f=sc.frame_current;pmap={'S':'scale','R':'rotation_euler','T':'location'};amap={'X':0,'Y':1,'Z':2}
    obj_act=c.active_object;removed=0
    if obj_act and obj_act.type=='ARMATURE' and c.mode=='POSE':
        bones=list(c.selected_pose_bones or ([c.active_pose_bone] if c.active_pose_bone else []))
        for pb in bones:
            for p,prop in pmap.items():
                for a,idx in amap.items():
                    if p+a not in chs:continue
                    dp='rotation_quaternion' if (prop=='rotation_euler' and pb.rotation_mode=='QUATERNION') else ('rotation_axis_angle' if (prop=='rotation_euler' and pb.rotation_mode=='AXIS_ANGLE') else prop)
                    try:
                        if pb.keyframe_delete(dp,index=(idx+1 if dp!=prop else idx),frame=f):removed+=1
                    except Exception:pass
    else:
        for obj in list(c.selected_objects):
            for p,prop in pmap.items():
                for a,idx in amap.items():
                    if p+a not in chs:continue
                    dp='rotation_quaternion' if (prop=='rotation_euler' and obj.rotation_mode=='QUATERNION') else ('rotation_axis_angle' if (prop=='rotation_euler' and obj.rotation_mode=='AXIS_ANGLE') else prop)
                    try:
                        if obj.keyframe_delete(dp,index=(idx+1 if dp!=prop else idx),frame=f):removed+=1
                    except Exception:pass
    import footer_controls as footer
    footer.notice(c,f'Removed {removed} key(s) at frame {f}' if removed else f'No marked keys at frame {f}')
    for a in c.screen.areas:a.tag_redraw()
    return removed>0

def popup_metrics(width,height,scale):
    import bottom_strip as bs
    controls,_,_=bs.geometry(width,height,scale);crect=next((r for k,_,r,_ in controls if k=='command'),None)
    if not crect:return None
    cx1,cy1,cx2,cy2=crect;all_items=CMD_LOG if CMD_LOG else [('No commands recorded yet','')]
    max_vis=16;start=max(0,min(len(all_items)-max_vis,len(all_items)-max_vis-POPUP_SCROLL))
    items=all_items[start:start+max_vis];row_h=16*scale
    return (cx1,cy2+2*scale,cx2,cy2+2*scale+len(items)*row_h+6*scale,row_h,items)

def draw_popup_box(reg,scale,offset_y=0,offset_x=0):
    import xsi_layout as ui
    if not POPUP_OPEN:return
    m=popup_metrics(reg.width,reg.height,scale)
    if not m:return
    x1,y1,x2,y2,row_h,items=m;bx1=x1-offset_x;bx2=x2-offset_x;by1=y1-offset_y;by2=y2-offset_y;rect,_,_=ui.gpu_shapes()
    rect(bx1-scale,by1-scale,bx2+scale,by2+scale,(.15,.15,.15,1));rect(bx1,by1,bx2,by2,(.66,.66,.66,1));ui.blf.size(ui.FONT,11*scale)
    for i,(lbl,_) in enumerate(items):
        ry2=by2-3*scale-i*row_h;ry1=ry2-row_h
        if i==POPUP_HOVER:rect(bx1+2*scale,ry1,bx2-2*scale,ry2,(.06,.45,.78,1))
        ui.blf.color(ui.FONT,1,1,1,1);ui.blf.position(ui.FONT,bx1+6*scale,ry1+4*scale,0);ui.blf.draw(ui.FONT,str(lbl))

def draw_strip_overlay(c,hover_text):
    import bottom_strip as bs,xsi_layout as ui,footer_controls as footer
    reg=c.region;sc=c.scene;scale=c.preferences.system.ui_scale or 1;rect,rounded,polygon=ui.gpu_shapes()
    controls,ruler,preview=bs.geometry(reg.width,reg.height,scale);px1,px2,py1,py2=preview;left_w,right_w=bs.SIDE_WIDTHS;tab_w=right_w/3;cur=active_tab(c)
    for i,lbl in enumerate(TABS):
        tx=reg.width-right_w+i*tab_w;sel=(lbl==cur) and c.screen.get('openxsi_optional_mcp',True)
        rounded(tx+scale,py1,tx+tab_w-2*scale,py2,3*scale,(.46,.65,.76,1) if sel else (.64,.64,.64,1))
        ui.blf.size(ui.FONT,10*scale);ui.blf.color(ui.FONT,*((0,0,0,1) if sel else (.22,.22,.22,1)))
        tw,th=ui.blf.dimensions(ui.FONT,lbl);ui.blf.position(ui.FONT,tx+max(2*scale,(tab_w-2*scale-tw)/2),py1+4*scale,0);ui.blf.draw(ui.FONT,lbl)
    crect=next((r for k,lbl,r,act in controls if k=='command'),None)
    if crect:
        cx1,cy1,cx2,cy2=crect;bx=cx2-18*scale;last_lbl,_=CMD_LOG[-1] if CMD_LOG else ('','')
        shown=str(footer.DRAFT) if footer.DRAFT else str(last_lbl)
        if shown and not footer.EDITING:
            rect(cx1+3*scale,cy1+4*scale,bx-2*scale,cy2-4*scale,(.22,.22,.22,1));ui.blf.size(ui.FONT,11*scale);ui.blf.color(ui.FONT,.94,.94,.94,1);ui.blf.position(ui.FONT,cx1+5*scale,cy1+5*scale,0);ui.blf.draw(ui.FONT,shown)
        rounded(bx,cy1+3*scale,cx2-2*scale,cy2-3*scale,2*scale,(.74,.74,.74,1));polygon(((bx+4*scale,cy2-6*scale),(cx2-5*scale,cy2-6*scale),((bx+cx2-2*scale)/2,cy1+5*scale)),(.15,.15,.15,1))
    rpan.draw_strip_icons(reg,sc,scale,controls,hover_text,POPUP_OPEN,len(marked_channels(sc)))
    draw_popup_box(reg,scale,0,0)
