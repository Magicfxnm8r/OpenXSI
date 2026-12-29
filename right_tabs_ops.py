"""Operators for KP/L channel marking, Softimage Command History popup & execution."""
import bpy,right_tabs_ui as rui

STAGED_PY={};LAST_OP_PTR=None
TOOLTIPS={'panel_0':'Toolbar Panel','panel_1':'Weight Paint','panel_2':'Material Palette','panel_3':'Explorer','layout_left':'Toggle Left Toolbar','layout_shelf':'Toggle Shelf','layout_range':'Toggle Range','layout_right':'Toggle MCP','layout_4':'4-View Layout','layout_1up3down':'1UP3DOWN View Manager','layout_mixed':'3-View Mixed','layout_editor':'3-View Editor','command':'Command Line (Click to edit, wheel for history, arrow for History list)','script':'Script Editor','debug':'Scene Debugger','playback':'Playback Options','first':'Start Frame','prev_key':'Prev Key','prev':'Prev Frame','reverse':'Play Reverse','stop':'Stop','play':'Play Forward','next':'Next Frame','next_key':'Next Key','last':'End Frame','loop':'Loop','audio':'Audio','current':'Current Frame','all':'Frame All','animation':'Animation Prefs','auto':'Auto Key','key_prev':'Prev Key','key_next':'Next Key','key':'Set Key','marked':'Key Marked Parameters','tab_MCP':'MCP: Main Command Panel','tab_KP/L':'KP/L: Keying Panel','tab_PPG':'PPG: Property Page'}
XSI_EXEC={
    'createprim "sphere", "meshsurface"':'bpy.ops.openxsi.sphere_parameters()',
    'createprim "geosphere", "meshsurface"':'bpy.ops.openxsi.primitive_parameters(kind="Icosahedron")',
    'createprim "cube", "meshsurface"':'bpy.ops.openxsi.primitive_parameters(kind="Cube")',
    'createprim "cylinder", "meshsurface"':'bpy.ops.openxsi.primitive_parameters(kind="Cylinder")',
    'createprim "cone", "meshsurface"':'bpy.ops.openxsi.primitive_parameters(kind="Cone")',
    'createprim "torus", "meshsurface"':'bpy.ops.openxsi.primitive_parameters(kind="Torus")',
    'createprim "grid", "meshsurface"':'bpy.ops.openxsi.primitive_parameters(kind="Grid")',
    'createprim "disc", "meshsurface"':'bpy.ops.openxsi.primitive_parameters(kind="Disc")',
    'getprim "null"':'bpy.ops.openxsi.create_null()',
    'getprimcamera':'bpy.ops.object.camera_add()',
    'getprimlight':'bpy.ops.object.light_add()',
    'createskeleton':'bpy.ops.object.armature_add()',
    'translate':'bpy.ops.transform.translate("INVOKE_DEFAULT")',
    'rotate':'bpy.ops.transform.rotate("INVOKE_DEFAULT")',
    'scale':'bpy.ops.transform.resize("INVOKE_DEFAULT")',
    'deleteobj':'bpy.ops.object.delete()',
    'duplicate':'bpy.ops.object.duplicate_move()',
    'savekey':'bpy.ops.openxsi.key_marked()',
}

def run_xsi_cmd(c,txt):
    s=(txt or '').strip()
    if not s:return False
    py=STAGED_PY.get(s) or XSI_EXEC.get(s.lower()) or s
    varea=next((a for a in c.screen.areas if a.type=='VIEW_3D'),None)
    vreg=next((r for r in varea.regions if r.type=='WINDOW'),None) if varea else None
    if varea and vreg:
        with c.temp_override(area=varea,region=vreg):exec(py,{'bpy':bpy,'C':c,'D':bpy.data})
    else:exec(py,{'bpy':bpy,'C':c,'D':bpy.data})
    return True

def sync_operators():
    global LAST_OP_PTR
    for wm in bpy.data.window_managers:
        ops=getattr(wm,'operators',())
        if not ops:continue
        last=ops[-1];ptr=last.as_pointer()
        if ptr==LAST_OP_PTR:continue
        LAST_OP_PTR=ptr;bid=getattr(last,'bl_idname','') or getattr(last.bl_rna,'identifier','')
        if '_OT_' in bid:
            mod,_,fn=bid.partition('_OT_')
            try:
                args=last.as_keywords()
                parts=[f'{k}={repr(v)}' for k,v in args.items() if isinstance(v,(bool,int,float,str,tuple,list,set)) and len(repr(v))<400]
                py=f'bpy.ops.{mod.lower()}.{fn}({", ".join(parts)})'
            except Exception:py=f'bpy.ops.{mod.lower()}.{fn}()'
            if any(k in py for k in ('bottom_mouse','status_pointer','cmd_hist','ext_mouse','run_staged','command_')):continue
            lbl=py
            if ('primitive' in fn or 'add' in fn or 'parameters' in fn) and bpy.context.active_object:
                head,_,_=bpy.context.active_object.name.partition('.')
                base=head.rstrip('0123456789').title()
                if base in {'Sphere','Cube','Cylinder','Cone','Torus','Grid','Disc','Geosphere'}:lbl=f'CreatePrim "{base}", "MeshSurface"'
            STAGED_PY[lbl]=py;rui.log_cmd(lbl,py)
    return 0.6

class OPENXSI_OT_key_marked(bpy.types.Operator):
    bl_idname='openxsi.key_marked';bl_label='Key Marked Parameters';bl_options={'REGISTER','UNDO'}
    @classmethod
    def poll(cls,c):
        if not c or not rui.marked_channels(c.scene):return False
        if c.active_object and c.active_object.type=='ARMATURE' and c.mode=='POSE':
            return bool(c.selected_pose_bones or c.active_pose_bone)
        return bool(c.selected_objects)
    def execute(self,c):return {'FINISHED'} if rui.key_marked(c) else {'CANCELLED'}

class OPENXSI_OT_remove_key_marked(bpy.types.Operator):
    bl_idname='openxsi.remove_key_marked';bl_label='Remove Key on Marked Parameters';bl_options={'REGISTER','UNDO'}
    @classmethod
    def poll(cls,c):return OPENXSI_OT_key_marked.poll(c)
    def execute(self,c):return {'FINISHED'} if rui.remove_key_marked(c) else {'CANCELLED'}

class OPENXSI_OT_kpl_toggle(bpy.types.Operator):
    bl_idname='openxsi.kpl_toggle';bl_label='Toggle Marked Channel'
    channel:bpy.props.StringProperty()
    def execute(self,c):
        chs=rui.marked_channels(c.scene)
        if self.channel=='ALL':chs=set(rui.ALL_CH)
        elif self.channel=='NONE':chs=set()
        elif self.channel in {'S','R','T'}:
            g={self.channel+'X',self.channel+'Y',self.channel+'Z'};chs=(chs-g) if g.issubset(chs) else (chs|g)
        else:chs.remove(self.channel) if self.channel in chs else chs.add(self.channel)
        rui.set_marked(c.scene,chs)
        for a in c.screen.areas:a.tag_redraw()
        return {'FINISHED'}

class OPENXSI_OT_cmd_hist_modal(bpy.types.Operator):
    bl_idname='openxsi.cmd_hist_modal';bl_label='Softimage Command History'
    def invoke(self,c,event):
        rui.POPUP_OPEN=True;rui.POPUP_HOVER=len(rui.CMD_LOG[-16:])-1 if rui.CMD_LOG else -1
        for a in c.screen.areas:a.tag_redraw()
        c.window_manager.modal_handler_add(self);return {'RUNNING_MODAL'}
    def modal(self,c,event):
        import right_tabs_ext as rext
        rext.handle_strip_event(c,event)
        return {'RUNNING_MODAL'} if rui.POPUP_OPEN else {'FINISHED'}

def sync_keymaps():
    wm=bpy.context.window_manager
    kc=wm.keyconfigs.addon
    if kc:
        for name,sp in (('Window','EMPTY'),('Console','CONSOLE')):
            km=kc.keymaps.get(name) or kc.keymaps.new(name=name,space_type=sp,region_type='WINDOW')
            if not any(kmi.idname=='openxsi.ext_mouse' for kmi in km.keymap_items):
                for ev in ('RET','NUMPAD_ENTER'):km.keymap_items.new('openxsi.run_staged',ev,'PRESS',head=True)
                for ev,val in (('LEFTMOUSE','PRESS'),('MOUSEMOVE','ANY'),('WHEELUPMOUSE','PRESS'),('WHEELDOWNMOUSE','PRESS')):km.keymap_items.new('openxsi.ext_mouse',ev,val,head=True)
    return 3.0
