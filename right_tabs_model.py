"""Modal Softimage floating Command History popup operator."""
import bpy,right_tabs_ui as rui

STAGED_PY={}

class OPENXSI_OT_cmd_hist_modal(bpy.types.Operator):
    bl_idname='openxsi.cmd_hist_modal';bl_label='Softimage Command History'
    def invoke(self,c,event):
        rui.POPUP_OPEN=True
        rui.POPUP_HOVER=len(rui.CMD_LOG[-18:])-1 if rui.CMD_LOG else -1
        for a in c.screen.areas:a.tag_redraw()
        c.window_manager.modal_handler_add(self)
        return {'RUNNING_MODAL'}
    def modal(self,c,event):
        import footer_controls as footer
        strip=next((a for a in c.screen.areas if a.type=='CONSOLE' and a.y==min(b.y for b in c.screen.areas)),None)
        if not strip:rui.POPUP_OPEN=False;return {'CANCELLED'}
        scale=c.preferences.system.ui_scale or 1
        m=rui.popup_metrics(strip.width,strip.height,scale)
        if not m:rui.POPUP_OPEN=False;return {'CANCELLED'}
        x1,y1,x2,y2,row_h,items=m;mx=event.mouse_x-strip.x;my=event.mouse_y-strip.y
        if event.type=='MOUSEMOVE':
            rui.POPUP_HOVER=int((y2-3*scale-my)//row_h) if (x1<=mx<=x2 and y1<=my<=y2) else -1
            if not (0<=rui.POPUP_HOVER<len(items)):rui.POPUP_HOVER=-1
            for a in c.screen.areas:a.tag_redraw()
            return {'RUNNING_MODAL'}
        if event.type=='LEFTMOUSE' and event.value=='PRESS':
            if x1<=mx<=x2 and y1<=my<=y2 and 0<=rui.POPUP_HOVER<len(items):
                lbl,py=items[rui.POPUP_HOVER]
                if py or lbl!='No commands recorded yet':
                    footer.DRAFT=lbl;footer.CURSOR=len(lbl);footer.SELECTED=False
                    STAGED_PY[lbl]=py or lbl
                    footer.notice(c,f'Selected: {lbl} (Click Command box and press Return to run)')
            rui.POPUP_OPEN=False
            for a in c.screen.areas:a.tag_redraw()
            return {'FINISHED'}
        if event.type in {'RIGHTMOUSE','ESC'} and event.value=='PRESS':
            rui.POPUP_OPEN=False
            for a in c.screen.areas:a.tag_redraw()
            return {'CANCELLED'}
        return {'RUNNING_MODAL'}
