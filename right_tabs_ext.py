"""Runtime extension: hooks, tooltips & event binding for Softimage Command History & tabs."""
import bpy,right_tabs_ui as rui,right_tabs_ops as rops

HOVER_TEXT='';HANDLES=[];HIST_IDX=-1;XE_HOOKED=False

def bottom_strip_area(c):
    scr=getattr(c,'screen',None) or getattr(getattr(bpy.context,'window',None),'screen',None)
    if not scr or not scr.areas or not scr.get('openxsi_left_toolbar',False):
        return None
    if scr.get('openxsi_material_manager') or scr.get('openxsi_layout_building'):
        return None
    bottom=min(a.y for a in scr.areas)
    return next((a for a in scr.areas if a.type=='CONSOLE' and a.y==bottom and a.height<260),None)

def handle_strip_event(c,event):
    global HOVER_TEXT,HIST_IDX
    strip=bottom_strip_area(c)
    if strip is None:return None
    import bottom_strip as bs,footer_controls as footer
    if not rui.POPUP_OPEN and event.type in {'RET','NUMPAD_ENTER'} and event.value=='PRESS' and not (event.ctrl or event.alt):
        txt=str(footer.DRAFT or '').strip()
        if txt and (footer.EDITING or txt in rops.STAGED_PY or txt.lower() in rops.XSI_EXEC):
            bpy.ops.openxsi.run_staged()
            return {'FINISHED'}
    if rui.POPUP_OPEN:
        scale=c.preferences.system.ui_scale or 1;m=rui.popup_metrics(strip.width,strip.height,scale) if strip else None
        if not m:rui.POPUP_OPEN=False;return {'RUNNING_MODAL'}
        x1,y1,x2,y2,row_h,items=m;mx=event.mouse_x-strip.x;my=event.mouse_y-strip.y
        if event.type=='MOUSEMOVE':
            prev_hov=rui.POPUP_HOVER;rui.POPUP_HOVER=int((y2-3*scale-my)//row_h) if (x1<=mx<=x2 and y1<=my<=y2) else -1
            if not (0<=rui.POPUP_HOVER<len(items)):rui.POPUP_HOVER=-1
            for a in c.screen.areas:a.tag_redraw()
            return {'RUNNING_MODAL'}
        if event.type=='LEFTMOUSE' and event.value=='PRESS':
            if x1<=mx<=x2 and y1<=my<=y2 and 0<=rui.POPUP_HOVER<len(items):
                lbl,py=items[rui.POPUP_HOVER]
                if lbl!='No commands recorded yet':
                    footer.EDITING=False;footer.DRAFT=lbl;footer.CURSOR=len(lbl);footer.SELECTED=False
                    if py:rops.STAGED_PY[lbl]=py
                    footer.notice(c,f'Selected: {lbl} (Press Return to run)')
            rui.POPUP_OPEN=False;rui.POPUP_HOVER=-1
            for a in c.screen.areas:a.tag_redraw()
            return {'RUNNING_MODAL'}
        if event.type in {'RIGHTMOUSE','ESC'} and event.value=='PRESS':
            rui.POPUP_OPEN=False;rui.POPUP_HOVER=-1
            for a in c.screen.areas:a.tag_redraw()
            return {'RUNNING_MODAL'}
        return {'RUNNING_MODAL'}
    if not strip or not (strip.x<=event.mouse_x<=strip.x+strip.width and strip.y<=event.mouse_y<=strip.y+strip.height):return None
    scale=c.preferences.system.ui_scale or 1;x=event.mouse_x-strip.x;y=event.mouse_y-strip.y
    controls,_,preview=bs.geometry(strip.width,strip.height,scale);crect=next((r for k,_,r,_ in controls if k=='command'),None)
    if event.type=='MOUSEMOVE':
        _,_,py1,py2=preview;_,right_w=bs.SIDE_WIDTHS
        k='tab_'+rui.TABS[min(2,max(0,int((x-(strip.width-right_w))//(right_w/3))))] if (py1<=y<=py2 and x>=(strip.width-right_w)) else next((k for k,_,(x1,y1,x2,y2),_ in controls if x1<=x<=x2 and y1<=y<=y2),'')
        hint=rops.TOOLTIPS.get(k,'')
        if k.startswith('layout_'):
            key=k[7:]
            settings=c.screen.get('openxsi_footer_buttons',{})
            hint=settings.get(key,{}).get('tooltip',bs.PRESET_BUTTONS[key][1])
        if hint!=HOVER_TEXT:HOVER_TEXT=hint;strip.tag_redraw()
        return None
    if crect and event.type in {'WHEELUPMOUSE','WHEELDOWNMOUSE'} and rui.CMD_LOG:
        cx1,cy1,cx2,cy2=crect
        if cx1<=x<=cx2 and cy1<=y<=cy2:
            HIST_IDX=min(len(rui.CMD_LOG)-1,max(0,(len(rui.CMD_LOG)-1 if HIST_IDX<0 else HIST_IDX+(-1 if event.type=='WHEELUPMOUSE' else 1))))
            lbl,py=rui.CMD_LOG[HIST_IDX];footer.DRAFT=str(lbl);footer.CURSOR=len(footer.DRAFT)
            if footer.DRAFT not in rops.STAGED_PY and py:rops.STAGED_PY[footer.DRAFT]=py
            strip.tag_redraw();return {'FINISHED'}
    if event.type=='LEFTMOUSE' and event.value=='PRESS':
        _,_,py1,py2=preview;_,right_w=bs.SIDE_WIDTHS
        if py1<=y<=py2 and x>=(strip.width-right_w):
            c.screen['openxsi_right_tab']=rui.TABS[min(2,max(0,int((x-(strip.width-right_w))//(right_w/3))))];c.screen['openxsi_optional_mcp']=True
            for a in c.screen.areas:a.tag_redraw()
            return {'FINISHED'}
        if crect:
            cx1,cy1,cx2,cy2=crect
            if cx1<=x<=cx2 and cy1<=y<=cy2:
                if x>=cx2-22*scale:
                    rui.POPUP_OPEN=True;rui.POPUP_HOVER=len(rui.CMD_LOG[-16:])-1 if rui.CMD_LOG else -1
                    for a in c.screen.areas:a.tag_redraw()
                    if getattr(__import__('xsi_explorer'),'STATE',None):return {'RUNNING_MODAL'}
                    reg=next((r for r in strip.regions if r.type=='WINDOW'),None)
                    with c.temp_override(area=strip,region=reg):return bpy.ops.openxsi.cmd_hist_modal('INVOKE_DEFAULT')
                if not footer.DRAFT and rui.CMD_LOG:
                    last_lbl,_=rui.CMD_LOG[-1];footer.DRAFT=str(last_lbl)
                footer.EDITING=True;footer.CURSOR=len(str(footer.DRAFT or ''));footer.SELECTED=False;strip.tag_redraw();return {'FINISHED'}
        mrect=next((r for k,_,r,_ in controls if k=='marked'),None)
        if mrect:
            mx1,my1,mx2,my2=mrect
            if mx1<=x<=mx2 and my1<=y<=my2:return bpy.ops.openxsi.key_marked()
    return None

class OPENXSI_OT_run_staged(bpy.types.Operator):
    bl_idname='openxsi.run_staged';bl_label='Run Staged Command'
    @classmethod
    def poll(cls,c):
        import footer_controls as footer
        txt=str(footer.DRAFT or '').strip()
        return bottom_strip_area(c) is not None and not rui.POPUP_OPEN and bool(txt and (footer.EDITING or txt in rops.STAGED_PY or txt.lower() in rops.XSI_EXEC))
    def execute(self,c):
        import footer_controls as footer
        txt=str(footer.DRAFT or '').strip()
        try:rops.run_xsi_cmd(c,txt);rui.log_cmd(txt,rops.STAGED_PY.get(txt,txt));footer.notice(c,f'Executed: {txt}')
        except Exception as err:footer.notice(c,f'Error: {err}')
        footer.EDITING=False;rui.POPUP_OPEN=False
        for w in bpy.data.window_managers:
            for win in w.windows:
                for a in win.screen.areas:a.tag_redraw()
        return {'FINISHED'}

class OPENXSI_OT_ext_mouse(bpy.types.Operator):
    bl_idname='openxsi.ext_mouse';bl_label='OpenXSI Strip Extension'
    @classmethod
    def poll(cls,c):return bottom_strip_area(c) is not None
    def invoke(self,c,event):res=handle_strip_event(c,event);return {'FINISHED'} if res is not None else {'PASS_THROUGH'}

def any_overlay_draw():
    c=bpy.context
    if not c.area or not c.region or (c.area.type!='CONSOLE' and not rui.POPUP_OPEN):return
    strip=bottom_strip_area(c)
    if not strip or not c.area or not c.region:return
    if c.area==strip:rui.draw_strip_overlay(c,HOVER_TEXT)
    elif rui.POPUP_OPEN:
        class FakeReg:width=strip.width;height=strip.height
        rui.draw_popup_box(FakeReg,c.preferences.system.ui_scale or 1,c.region.y-strip.y,c.region.x-strip.x)

def bind_keys():
    global XE_HOOKED
    if not XE_HOOKED:
        try:
            import xsi_explorer as xe
            if hasattr(bpy.types,'OPENXSI_OT_xsi_explorer'):
                orig_xe=xe.OPENXSI_OT_xsi_explorer.modal
                xe.OPENXSI_OT_xsi_explorer.modal=lambda self,c,ev:({'RUNNING_MODAL'} if handle_strip_event(c,ev) is not None else orig_xe(self,c,ev))
                bpy.utils.unregister_class(xe.OPENXSI_OT_xsi_explorer);bpy.utils.register_class(xe.OPENXSI_OT_xsi_explorer);XE_HOOKED=True
        except Exception:pass
    return rops.sync_keymaps()

def install():
    import right_panel as rp,footer_controls as footer,bottom_strip as bs
    for cls in (rops.OPENXSI_OT_key_marked,rops.OPENXSI_OT_remove_key_marked,rops.OPENXSI_OT_kpl_toggle,rops.OPENXSI_OT_cmd_hist_modal,OPENXSI_OT_run_staged,OPENXSI_OT_ext_mouse):
        if not hasattr(bpy.types,cls.__name__):bpy.utils.register_class(cls)
    try:
        orig_exec=footer.execute;footer.execute=lambda c,cmd:rops.run_xsi_cmd(c,cmd) if (cmd.strip().lower() in rops.XSI_EXEC or cmd.strip() in rops.STAGED_PY) else orig_exec(c,cmd)
        if hasattr(bpy.types,'OPENXSI_OT_bottom_mouse'):
            orig_bm=bs.OPENXSI_OT_bottom_mouse.invoke;bs.OPENXSI_OT_bottom_mouse.invoke=lambda self,c,ev:({'FINISHED'} if handle_strip_event(c,ev) is not None else orig_bm(self,c,ev))
            bpy.utils.unregister_class(bs.OPENXSI_OT_bottom_mouse);bpy.utils.register_class(bs.OPENXSI_OT_bottom_mouse)
    except Exception:pass
    orig_rec=footer.record;footer.record=lambda cmd,*a,**kw:(rui.log_cmd(cmd,cmd),orig_rec(cmd,*a,**kw))
    orig_not=footer.notice;footer.notice=lambda c,msg,*a,**kw:(rui.log_cmd(str(msg),'') if msg and not str(msg).startswith(('Selected:','Executed:','Error:')) else None,orig_not(c,msg,*a,**kw))
    if not bpy.app.background and not HANDLES:
        for sp in (bpy.types.SpaceConsole,bpy.types.SpaceView3D,bpy.types.SpaceOutliner,bpy.types.SpaceProperties,bpy.types.SpaceTextEditor):HANDLES.append(sp.draw_handler_add(any_overlay_draw,(),'WINDOW','POST_PIXEL'))
    if not bpy.app.timers.is_registered(rops.sync_operators):bpy.app.timers.register(rops.sync_operators,first_interval=0.5,persistent=True)
    if not bpy.app.timers.is_registered(bind_keys):bpy.app.timers.register(bind_keys,first_interval=0.2,persistent=True)
    orig_panel=rp.OPENXSI_PT_right_select.draw;rp.OPENXSI_PT_right_select.draw=lambda self,c:(rui.draw_kpl(self.layout,c) if rui.active_tab(c)=='KP/L' else (rui.draw_ppg(self.layout,c) if rui.active_tab(c)=='PPG' else orig_panel(self,c)))
    orig_icon=rp.draw_select_icon;rp.draw_select_icon=lambda:orig_icon() if (rui.active_tab(bpy.context)=='MCP' and not rp.is_section_collapsed(bpy.context,'Select')) else None
    print('OpenXSI: right_tabs_ext installed',flush=True)
