"""Softimage-inspired bottom strip in the isolated OpenXSI timeline."""
import bpy,math,left_layouts
HANDLE=None
KEYMAPS=[]
ORIGINAL_HEADERS={}
STRIP_SPACES=set()
CONSOLE_HANDLE=None
SIDE_WIDTHS=(125,150)
STATUSBAR_BACKUP={}
BORDER_BACKUP={}



def enabled(c):
    return bool(c.area and c.area.type=='CONSOLE' and c.screen.get('openxsi_left_toolbar',False) and (c.space_data.as_pointer() in STRIP_SPACES or (c.area.y==min(a.y for a in c.screen.areas) and c.area.height<260)))


def geometry(width,height,scale):
    # Reference: ruler follows the left toolbar; command/transport spans the whole window.
    left_width,right_width=SIDE_WIDTHS
    left=left_width+47*scale;right=width-right_width-47*scale
    top=height-49*scale;status_h=14*scale
    y=top-26*scale;h=26*scale;controls=[]
    upper_h=min(19*scale,(top-status_h-2*scale)/2)
    def item(key,label,x,w,active=True,yy=None,hh=None):
        bottom=y if yy is None else yy;high=h if hh is None else hh
        controls.append((key,label,(x,bottom,x+w,bottom+high),active));return x+w+2*scale
    x=4*scale
    for key in ['A','B','C','D','4','splitV','splitH','switch']:
        x=item('layout_'+key,'',x,27*scale,key in ['A','B','C','D','4'])
    fixed=879*scale;command_width=max(100*scale,width-x-fixed)
    x=item('command','Command history',x+8*scale,command_width,yy=top-17*scale,hh=17*scale)
    for key,label in [('script','Script *'),('lock','Lock *')]:x=item(key,label,x,25*scale,False,yy=top-24*scale,hh=24*scale)
    x=item('playback','Playback',x,60*scale,yy=top-20*scale,hh=20*scale)
    for key,label in [('first',''),('prev_key',''),('prev',''),('reverse',''),('stop',''),('play',''),('next',''),('next_key',''),('last',''),('loop','Loop')]:
        x=item(key,label,x,27*scale)
    x=item('audio','Audio *',x,27*scale,False)
    x=item('current','1',x,42*scale,yy=top-22*scale,hh=18*scale)
    x=item('all','All',x,29*scale,yy=top-22*scale,hh=18*scale)
    animation_x=x
    x=item('animation','Animation',x,72*scale,yy=top-upper_h,hh=upper_h)
    item('auto','Auto',animation_x,36*scale,yy=status_h+scale,hh=upper_h)
    item('key_prev','<',animation_x+38*scale,15*scale,False,yy=status_h+scale,hh=upper_h)
    item('key_next','>',animation_x+55*scale,15*scale,False,yy=status_h+scale,hh=upper_h)
    x=item('key','Key',x,31*scale)
    item('marked','Key Marked Parameters *',x,max(100*scale,width-x-5*scale),False,yy=status_h+scale,hh=top-status_h-scale)
    screen=bpy.context.screen
    if screen:
        if not screen.get('openxsi_optional_switcher',True):controls=[item for item in controls if not item[0].startswith('layout_')]
        if not screen.get('openxsi_optional_playback',True):controls=[item for item in controls if item[0] not in {'playback','first','prev_key','prev','reverse','stop','play','next','next_key','last','loop'}]
    return controls,(left,right,height-25*scale,height-4*scale),(left,right,height-46*scale,height-28*scale)


def draw():
    c=bpy.context
    if not enabled(c):return
    import xsi_layout as ui
    region=c.region;sc=c.scene;scale=c.preferences.system.ui_scale or 1
    rect,rounded,polygon=ui.gpu_shapes();background=ui.strip_background(c)
    rect(0,0,region.width,region.height,background)
    controls,ruler,preview=geometry(region.width,region.height,scale)
    def text(value,x,y,color=(0,0,0,1),size=11):
        ui.blf.size(ui.FONT,size*scale);ui.blf.color(ui.FONT,*color);ui.blf.position(ui.FONT,x,y,0);ui.blf.draw(ui.FONT,str(value))
    start=sc.frame_start;end=max(start+1,sc.frame_end)
    x1,x2,y1,y2=ruler
    span=end-start
    if c.screen.get('openxsi_optional_timeline',True):
        rect(x1,y1,x2,y2,(.57,.57,.57,1))
        step=max(1,math.ceil(span/max(1,(x2-x1)/(48*scale))))
        magnitude=10**math.floor(math.log10(step))
        step=next(v*magnitude for v in [1,2,5,10] if v*magnitude>=step)
        for f in range(start,end+1):
            x=x1+(f-start)/(end-start)*(x2-x1)
            if (x2-x1)/span>3*scale or f%step==0:
                rect(x,y1,x+scale,y1+(9 if f%step==0 else 5)*scale,(.25,.25,.25,1))
            if f==start or f%step==0:text(f,x+2*scale,y2-10*scale,size=10)
        x=x1+(sc.frame_current-start)/(end-start)*(x2-x1)
        if x1<=x<=x2:
            rect(x,y1,x+2*scale,y2,(.95,.08,.06,1));text(sc.frame_current,x+3*scale,y1+3*scale,(.9,0,0,1),10)
    px1,px2,py1,py2=preview
    if c.screen.get('openxsi_optional_range',True):
        rect(px1,py1,px2,py2,(.66,.66,.66,1))
        a=sc.frame_preview_start if sc.use_preview_range else start;b=sc.frame_preview_end if sc.use_preview_range else end
        ax=px1+(a-start)/span*(px2-px1);bx=px1+(b-start)/span*(px2-px1)
        rect(max(px1,ax),py1,min(px2,bx),py2,(.58,.58,.58,1))
        rect(px1,py1,px2,py1+scale,(.88,.88,.88,1))
        for tx in [max(px1,ax),min(px2,bx)]:rect(tx,py1+2*scale,tx+scale,py2-2*scale,(.18,.18,.18,1))
        text(a,px1+3*scale,py1+4*scale,size=9);text(b,px2-20*scale,py1+4*scale,size=9)
        for value,x,y in [(start,x1-47*scale,y1),(end,x2+4*scale,y1),(a,x1-47*scale,py1),(b,x2+4*scale,py1)]:
            rounded(x,y,x+43*scale,y+17*scale,3*scale,(.22,.22,.22,1));text(value,x+4*scale,y+4*scale,(.95,.95,.95,1),10)
    for i in range(4):
        ux=(5+i*27)*scale;uy=py1;dark=(.2,.2,.2,1)
        import left_layouts
        chosen=left_layouts.MODES.index(left_layouts.mode(c))
        rounded(ux,uy,ux+24*scale,uy+22*scale,3*scale,(.46,.65,.76,1) if i==chosen else (.72,.72,.72,1))
        if i==0:
            for dx,dy in [(2,2),(6,6),(10,10)]:
                rect(ux+dx*scale,uy+dy*scale,ux+(dx+10)*scale,uy+(dy+9)*scale,dark)
                rect(ux+(dx+2)*scale,uy+(dy+2)*scale,ux+(dx+8)*scale,uy+(dy+7)*scale,(.72,.72,.72,1))
        elif i==1:
            polygon([(ux+5*scale,uy+4*scale),(ux+8*scale,uy+3*scale),(ux+19*scale,uy+17*scale),(ux+16*scale,uy+20*scale)],dark)
        elif i==2:
            rounded(ux+4*scale,uy+3*scale,ux+20*scale,uy+19*scale,7*scale,dark)
            for dx,dy in [(8,7),(14,7),(8,13)]:rounded(ux+dx*scale,uy+dy*scale,ux+(dx+3)*scale,uy+(dy+3)*scale,scale,(.72,.72,.72,1))
        else:
            for dx in [4,12]:
                rect(ux+dx*scale,uy+4*scale,ux+(dx+7)*scale,uy+19*scale,dark)
                rect(ux+(dx+1)*scale,uy+5*scale,ux+(dx+6)*scale,uy+18*scale,(.72,.72,.72,1))
    # Actual transform-key markers for selected objects, including modern layered Actions.
    frames=set()
    for obj in c.selected_objects:
        action=obj.animation_data.action if obj.animation_data else None
        if not action:continue
        curves=list(getattr(action,'fcurves',[]))
        for layer in getattr(action,'layers',[]):
            for strip in layer.strips:
                for bag in getattr(strip,'channelbags',[]):curves.extend(bag.fcurves)
        for curve in curves:
            for key in curve.keyframe_points:frames.add(round(key.co.x))
    for frame in frames:
        if c.screen.get('openxsi_optional_timeline',True) and start<=frame<=end:
            kx=x1+(frame-start)/span*(x2-x1)
            polygon([(kx,y1),(kx-3*scale,y1-4*scale),(kx,y1-8*scale),(kx+3*scale,y1-4*scale)],(.8,.48,.03,1))
    for key,label,(bx1,by1,bx2,by2),active in controls:
        if key=='key' and not bpy.ops.openxsi.transform_key.poll():active=False
        if bx1>=region.width:continue
        bx2=min(bx2,region.width-2*scale)
        color=(.67,.67,.67,1)
        if key=='layout_4' and len(__import__('layout_state').views(c.screen))==4:color=(.46,.65,.76,1)
        if key=='auto' and sc.tool_settings.use_keyframe_insert_auto:color=(.76,.47,.43,1)
        if key=='play' and c.screen.is_animation_playing:color=(.50,.64,.55,1)
        rounded(bx1+scale,by1-scale,bx2+scale,by2-scale,5*scale,(.38,.38,.38,1))
        rounded(bx1,by1,bx2,by2,5*scale,(.86,.86,.86,1))
        rounded(bx1+scale,by1+scale,bx2-scale,by2-scale,4*scale,color)
        if key=='marked':
            text('Key Marked Parameters *',bx1+4*scale,by2-11*scale,(.34,.34,.34,1),9)
            rect(bx1+4*scale,by1+3*scale,bx2-4*scale,by1+19*scale,(.24,.24,.24,1))
            continue
        if key=='command':
            rect(bx1+2*scale,by1+3*scale,bx2-2*scale,by2-3*scale,(.22,.22,.22,1))
            ops=c.window_manager.operators
            caption=ops[-1].bl_label if ops else 'Command history  >_'
            ui.blf.size(ui.FONT,11*scale)
            while len(caption)>1 and ui.blf.dimensions(ui.FONT,caption)[0]>bx2-bx1-12*scale:caption=caption[:-1]
            text(caption,bx1+5*scale,by1+7*scale,(.94,.94,.94,1));continue
        if key in {'script','lock','audio','loop'}:
            cx=(bx1+bx2)/2;cy=(by1+by2)/2;ink=(.27,.27,.27,1) if active else (.43,.43,.43,1)
            if key=='script':text('§',cx-5*scale,cy-7*scale,ink,19)
            elif key=='lock':
                rounded(cx-5*scale,cy,cx+5*scale,cy+9*scale,4*scale,ink)
                rounded(cx-3*scale,cy,cx+3*scale,cy+7*scale,2*scale,color)
                rounded(cx-8*scale,cy-7*scale,cx+8*scale,cy+3*scale,2*scale,ink)
                rect(cx-scale,cy-5*scale,cx+scale,cy,background)
            else:
                start,end=(20,330) if key=='loop' else (0,180)
                for angle in range(start,end,15):
                    a=math.radians(angle);b=math.radians(min(angle+15,end))
                    polygon([(cx+8*scale*math.cos(a),cy+8*scale*math.sin(a)),(cx+8*scale*math.cos(b),cy+8*scale*math.sin(b)),(cx+5*scale*math.cos(b),cy+5*scale*math.sin(b)),(cx+5*scale*math.cos(a),cy+5*scale*math.sin(a))],ink)
                if key=='loop':polygon([(cx+9*scale,cy+3*scale),(cx+2*scale,cy+4*scale),(cx+7*scale,cy+9*scale)],ink)
                else:
                    for dx in [-8,5]:rounded(cx+dx*scale,cy-7*scale,cx+(dx+4)*scale,cy+2*scale,scale,ink)
            if not active:text('*',bx2-5*scale,by1+2*scale,ink,8)
            continue
        if key.startswith('layout_'):

            gx1=bx1+5*scale;gx2=bx2-5*scale;gy1=by1+4*scale;gy2=by2-4*scale
            rect(gx1,gy1,gx2,gy2,(.44,.44,.44,1))
            if key=='layout_4':
                rect((gx1+gx2)/2-scale,gy1,(gx1+gx2)/2+scale,gy2,(.78,.78,.78,1))
                rect(gx1,(gy1+gy2)/2-scale,gx2,(gy1+gy2)/2+scale,(.78,.78,.78,1))
            elif key=='layout_A':rect(gx1,gy1,gx1+4*scale,gy2,(.84,.84,.84,1))
            elif key=='layout_B':rect(gx1,gy2-4*scale,gx2,gy2,(.84,.84,.84,1))
            elif key=='layout_C':rect(gx1,gy1,gx2,gy1+4*scale,(.84,.84,.84,1))
            elif key=='layout_D':rect(gx2-4*scale,gy1,gx2,gy2,(.84,.84,.84,1))
            else:text('*',bx1+8*scale,by1+7*scale,(.38,.38,.38,1),10)
            continue
        if key in {'first','prev_key','prev','reverse','stop','play','next','next_key','last'}:
            midx=(bx1+bx2)/2;midy=(by1+by2)/2;dark=(.19,.19,.19,1)
            if key=='stop':rect(midx-5*scale,midy-5*scale,midx+5*scale,midy+5*scale,dark)
            elif key=='play' and c.screen.is_animation_playing:
                for dx in [-4,2]:rect(midx+dx*scale,midy-5*scale,midx+(dx+2)*scale,midy+5*scale,dark)
            else:
                direction=-1 if key in {'first','prev_key','prev','reverse'} else 1
                offsets=[-3,3] if key in {'prev_key','next_key'} else [0]
                for offset in offsets:
                    mx=midx+offset*scale
                    polygon([(mx-3*scale*direction,midy-5*scale),(mx+4*scale*direction,midy),(mx-3*scale*direction,midy+5*scale)],dark)
                if key in {'first','last'}:
                    edge=midx+7*scale*direction
                    rect(edge-scale,midy-6*scale,edge+scale,midy+6*scale,dark)
                elif key in {'prev','next'}:
                    edge=midx-6*scale*direction
                    rect(edge-scale,midy-5*scale,edge+scale,midy+5*scale,dark)
            continue
        if key=='key':
            cx=(bx1+bx2)/2;cy=(by1+by2)/2
            rounded(cx-7*scale,cy,cx+scale,cy+8*scale,4*scale,(.4,.4,.4,1))
            polygon([(cx-scale,cy+scale),(cx+9*scale,cy-9*scale),(cx+11*scale,cy-6*scale),(cx+2*scale,cy+3*scale)],(.4,.4,.4,1))
            continue
        if key=='current':label=str(sc.frame_current)
        tw=ui.blf.dimensions(ui.FONT,label)[0]
        text(label,max(bx1+2*scale,(bx1+bx2-tw)/2),by1+7*scale,(0,0,0,1) if active else (.37,.37,.37,1),10)
    # Right-side tabs are at the end of the range row, as in Softimage.
    for i,label in enumerate(['MCP *','KP/L *','PPG *']):
        tx=region.width-SIDE_WIDTHS[1]+i*(SIDE_WIDTHS[1]/3)
        rect(tx,py1,tx+SIDE_WIDTHS[1]/3-2*scale,py2,(.64,.64,.64,1))
        text(label,tx+4*scale,py1+4*scale,(.35,.35,.35,1),10)
    rect(0,0,region.width,14*scale,(.68,.68,.68,1))
    rect(0,13*scale,region.width,14*scale,(.82,.82,.82,1))
    text('Select Objects',7*scale,5*scale,size=10)
    for x,label in [(region.width*.56,'L   Select / drag'),(region.width*.70,'M   Navigate'),(region.width*.84,'R   Context Menu')]:text(label,x,5*scale,(.25,.25,.25,1),10)



class OPENXSI_OT_bottom_settings(bpy.types.Operator):
    bl_idname='openxsi.bottom_settings';bl_label='Timeline / Playback Settings'
    def invoke(self,c,event):return c.window_manager.invoke_props_dialog(self,width=340)
    def draw(self,c):
        sc=c.scene;layout=self.layout
        layout.prop(sc,'frame_current',text='Current Frame')
        layout.prop(sc,'frame_start',text='Start');layout.prop(sc,'frame_end',text='End')
        layout.prop(sc,'use_preview_range',text='Playback Subrange')
        if sc.use_preview_range:
            layout.prop(sc,'frame_preview_start',text='Subrange Start');layout.prop(sc,'frame_preview_end',text='Subrange End')
        layout.prop(sc.render,'fps',text='FPS');layout.prop(sc,'sync_mode',text='Sync')
        layout.prop(sc.tool_settings,'use_keyframe_insert_auto',text='Auto Key')
        layout.label(text='Set Key inserts selected object transform keys')
        layout.label(text='Key Marked Parameters is not implemented')
    def execute(self,c):return {'FINISHED'}


class OPENXSI_OT_bottom_mouse(bpy.types.Operator):
    bl_idname='openxsi.bottom_mouse';bl_label='OpenXSI Timeline'
    @classmethod
    def poll(cls,c):return enabled(c) and c.region and c.region.type=='WINDOW'
    def scrub(self,c,x):
        scale=c.preferences.system.ui_scale or 1
        left,right,_,_=geometry(c.region.width,c.region.height,scale)[1]
        f=c.scene.frame_start+(x-left)/max(1,right-left)*(c.scene.frame_end-c.scene.frame_start)
        c.scene.frame_set(round(min(c.scene.frame_end,max(c.scene.frame_start,f))));c.area.tag_redraw()
    def invoke(self,c,event):
        if event.type!='LEFTMOUSE':return {'FINISHED'}
        c.window.cursor_set('DEFAULT')
        scale=c.preferences.system.ui_scale or 1;x=event.mouse_region_x;y=event.mouse_region_y
        if (c.region.height-46*scale)<=y<=(c.region.height-24*scale) and 5*scale<=x<=(5+3*27+24)*scale:
            import left_layouts
            index=int((x/scale-5)//27)
            if 0<=index<4:left_layouts.select(c,index)
            return {'FINISHED'}
        controls,ruler,preview=geometry(c.region.width,c.region.height,scale)
        if y>=preview[2]:
            if c.screen.get('openxsi_optional_timeline',True) and ruler[0]<=x<=ruler[1] and y>=ruler[2]:
                self.scrub(c,x);c.window_manager.modal_handler_add(self);return {'RUNNING_MODAL'}
            return bpy.ops.openxsi.bottom_settings('INVOKE_DEFAULT') if c.screen.get('openxsi_optional_range',True) else {'FINISHED'}
        hit=next((key for key,_,(x1,y1,x2,y2),active in controls if active and x1<=x<=x2 and y1<=y<=y2),None)
        if not hit:return {'FINISHED'}
        if hit.startswith('layout_'):
            import layout_state,openxsi_blender
            views=layout_state.views(c.screen);letter=hit[-1]
            if letter=='4':
                if c.screen.show_fullscreen:return bpy.ops.screen.screen_full_area()
                return {'FINISHED'}
            target=next((a for a in views if openxsi_blender.LABELS.get(a.as_pointer(),'').startswith(letter)),None)
            if target:
                with c.temp_override(area=target,region=next(r for r in target.regions if r.type=='WINDOW')):return bpy.ops.screen.screen_full_area()
        if hit in {'current','playback','animation'}:return bpy.ops.openxsi.bottom_settings('INVOKE_DEFAULT')
        if hit=='command':
            import xsi_layout
            target=xsi_layout.target_view(c)
            if target:
                with c.temp_override(area=target,region=next(r for r in target.regions if r.type=='WINDOW')):return bpy.ops.wm.search_menu('INVOKE_DEFAULT')
            return {'FINISHED'}
        if hit=='auto':c.scene.tool_settings.use_keyframe_insert_auto=not c.scene.tool_settings.use_keyframe_insert_auto
        if hit=='key':
            if bpy.ops.openxsi.transform_key.poll():return bpy.ops.openxsi.transform_key()
        if hit in {'prev','next'}:c.scene.frame_set(c.scene.frame_current+(-1 if hit=='prev' else 1))
        if hit in {'first','last'}:return bpy.ops.screen.frame_jump(end=hit=='last')
        if hit in {'prev_key','next_key'}:return bpy.ops.screen.keyframe_jump(next=hit=='next_key')
        if hit=='reverse':return bpy.ops.screen.animation_play(reverse=True)
        if hit=='play':
            if c.screen.is_animation_playing:return bpy.ops.screen.animation_cancel(restore_frame=False)
            return bpy.ops.screen.animation_play()
        if hit=='stop' and c.screen.is_animation_playing:return bpy.ops.screen.animation_cancel(restore_frame=False)
        if hit=='loop':
            self.report({'INFO'},'Blender playback loops over the active frame range')
        if hit=='all':c.scene.use_preview_range=False
        c.area.tag_redraw();return {'FINISHED'}
    def modal(self,c,event):
        if event.type=='MOUSEMOVE':self.scrub(c,event.mouse_region_x)
        if event.type in {'LEFTMOUSE','ESC','RIGHTMOUSE'} and event.value=='RELEASE':return {'FINISHED'}
        return {'RUNNING_MODAL'}


class OPENXSI_OT_bottom_keyboard(bpy.types.Operator):
    bl_idname='openxsi.bottom_keyboard';bl_label='Timeline Keyboard'
    @classmethod
    def poll(cls,c):return enabled(c) and c.region and c.region.type=='WINDOW'
    def invoke(self,c,event):
        if event.ctrl or event.alt or event.oskey:return {'PASS_THROUGH'}
        if event.type=='SPACE':
            if c.screen.is_animation_playing:return bpy.ops.screen.animation_cancel(restore_frame=False)
            return bpy.ops.screen.animation_play()
        if event.type in {'LEFT_ARROW','RIGHT_ARROW'}:
            c.scene.frame_set(c.scene.frame_current+(-1 if event.type=='LEFT_ARROW' else 1));c.area.tag_redraw()
        if event.type=='HOME':return bpy.ops.screen.frame_jump(end=False)
        if event.type=='END':return bpy.ops.screen.frame_jump(end=True)
        return {'FINISHED'}


def expand_footer(window):
    global SIDE_WIDTHS
    if bpy.app.background:return False
    screen=window.screen
    if not screen.get('openxsi_left_toolbar',False) or screen.get('openxsi_layout_building',False):return False
    STATUSBAR_BACKUP.setdefault(screen.as_pointer(),screen.show_statusbar)
    if screen.show_statusbar:
        screen.show_statusbar=False;return True
    import layout_state,xsi_layout
    theme=bpy.context.preferences.themes[0].user_interface
    color=xsi_layout.strip_background(bpy.context)
    for prop in ['editor_border','editor_outline','editor_outline_active']:
        old=getattr(theme,prop);BORDER_BACKUP.setdefault(prop,tuple(old))
        target=color[:len(old)]
        if any(abs(a-b)>1e-5 for a,b in zip(old,target)):setattr(theme,prop,target)
    toolbar=next((a for a in screen.areas if layout_state.is_toolbar(a)),None)
    sidebar=max((a for a in screen.areas if a.type=='PROPERTIES'),key=lambda a:a.height,default=None)
    if toolbar and sidebar:SIDE_WIDTHS=(toolbar.width,sidebar.width)
    if sidebar:
        delta=round(sidebar.width-166*(bpy.context.preferences.system.ui_scale or 1))
        if abs(delta)>1:
            with bpy.context.temp_override(window=window,area=None,region=None):
                if bpy.ops.screen.area_move.poll():
                    bpy.ops.screen.area_move(x=sidebar.x,y=sidebar.y+sidebar.height//2,delta=delta)
                    return True
    # Keep the workflow strip at its reference width when Blender scales the screen.
    if toolbar:
        delta=round(left_layouts.WIDTHS[left_layouts.MODES.index(screen.get('openxsi_left_layout','STANDARD'))]*(bpy.context.preferences.system.ui_scale or 1)-toolbar.width)
        if abs(delta)>1:
            with bpy.context.temp_override(window=window,area=None,region=None):
                if bpy.ops.screen.area_move.poll():
                    bpy.ops.screen.area_move(x=toolbar.x+toolbar.width,y=toolbar.y+toolbar.height//2,delta=delta)
                    return True
    footer=next((a for a in screen.areas if a.y==min(b.y for b in screen.areas) and (a.height<260 or (a.type=='CONSOLE' and a.spaces.active.as_pointer() in STRIP_SPACES)) and (a.type=='CONSOLE' or (a.type=='DOPESHEET_EDITOR' and a.spaces.active.mode=='TIMELINE'))),None)
    if not footer:return False
    right=next((a for a in screen.areas if a.x>=footer.x+footer.width-2 and abs(a.y-footer.y)<3 and a.type=='PROPERTIES'),None)
    if right and right.height>footer.height+8:
        with bpy.context.temp_override(window=window,area=right):
            bpy.ops.screen.area_split(direction='HORIZONTAL',factor=(footer.height+1)/right.height)
        return True
    if right and abs(right.height-footer.height)<6:
        bottom_y=footer.y
        with bpy.context.temp_override(window=window,area=footer):
            bpy.ops.screen.area_join(source_xy=(footer.x+footer.width//2,footer.y+footer.height//2),target_xy=(right.x+right.width//2,right.y+right.height//2))
        merged=max((a for a in screen.areas if abs(a.y-bottom_y)<3 and a.height<260),key=lambda a:a.width)
        merged.type='CONSOLE';STRIP_SPACES.add(merged.spaces.active.as_pointer());merged.spaces.active.show_region_header=False
        return True
    if not right:
        target=110*(bpy.context.preferences.system.ui_scale or 1)
        delta=round(target-footer.height)
        if abs(delta)>1:
            # Blender rescales editor heights with the OS window. Correct the
            # actual boundary while its screen-level operator is available.
            # Retry later when an editor/modal interaction temporarily owns it.
            with bpy.context.temp_override(window=window,area=None,region=None):
                if bpy.ops.screen.area_move.poll():
                    bpy.ops.screen.area_move(x=footer.x+footer.width//2,y=footer.y+footer.height,delta=delta)

    return False


def configure():
    import layout_state
    layout_state.disable_native_region_drags()
    for window in bpy.context.window_manager.windows:
        layout_state.hide_native_viewport_panels(window)
        __import__('right_panel').enforce_clean_host(window)
        __import__('right_panel').apply_pending_selection(window)
        __import__('right_panel').expand_group_selection(window)
        if not window.screen.get('openxsi_left_toolbar',False) or window.screen.get('openxsi_layout_building',False):continue
        if expand_footer(window):return .2
        for area in window.screen.areas:
            saved_strip=area.type=='CONSOLE' and area.y==min(a.y for a in window.screen.areas) and (area.height<260 or area.spaces.active.as_pointer() in STRIP_SPACES)
            if ((area.type=='DOPESHEET_EDITOR' and area.spaces.active.mode=='TIMELINE' and area.y==min(a.y for a in window.screen.areas)) or saved_strip) and window.screen.get('openxsi_left_toolbar',False):
                if area.type!='CONSOLE':area.type='CONSOLE'
                space=area.spaces.active;STRIP_SPACES.add(space.as_pointer())
                space.show_region_header=False
                area.tag_redraw()
    return None if bpy.app.background else .1


class OPENXSI_OT_footer_pointer(bpy.types.Operator):
    bl_idname='openxsi.footer_pointer';bl_label='OpenXSI Footer Pointer'
    @classmethod
    def poll(cls,c):return enabled(c)
    def invoke(self,c,event):
        c.window.cursor_set('DEFAULT')
        return {'PASS_THROUGH'}


CLASSES=[OPENXSI_OT_footer_pointer,OPENXSI_OT_bottom_settings,OPENXSI_OT_bottom_mouse,OPENXSI_OT_bottom_keyboard]
def register():
    global HANDLE,CONSOLE_HANDLE
    for cls in CLASSES:bpy.utils.register_class(cls)
    if not bpy.app.background:CONSOLE_HANDLE=bpy.types.SpaceConsole.draw_handler_add(draw,(),'WINDOW','POST_PIXEL')
    kc=bpy.context.window_manager.keyconfigs.user
    km=kc.keymaps.get('User Interface') or kc.keymaps.new(name='User Interface',space_type='EMPTY',region_type='WINDOW')
    pointer=km.keymap_items.new('openxsi.footer_pointer','MOUSEMOVE','ANY',head=True);KEYMAPS.append((km,pointer))
    for button in ['LEFTMOUSE','MIDDLEMOUSE','RIGHTMOUSE']:
        item=km.keymap_items.new('openxsi.bottom_mouse',button,'PRESS',head=True);KEYMAPS.append((km,item))
    for key in ['SPACE','LEFT_ARROW','RIGHT_ARROW','HOME','END','RET','NUMPAD_ENTER','TEXTINPUT']:
        item=km.keymap_items.new('openxsi.bottom_keyboard',key,'PRESS' if key!='TEXTINPUT' else 'ANY',head=True);KEYMAPS.append((km,item))
    bpy.app.timers.register(configure,first_interval=4,persistent=True)


def unregister():
    global HANDLE,CONSOLE_HANDLE
    if bpy.app.timers.is_registered(configure):bpy.app.timers.unregister(configure)
    if CONSOLE_HANDLE is not None:bpy.types.SpaceConsole.draw_handler_remove(CONSOLE_HANDLE,'WINDOW');CONSOLE_HANDLE=None
    for km,item in KEYMAPS:km.keymap_items.remove(item)
    KEYMAPS.clear()
    for window in bpy.context.window_manager.windows:
        for area in window.screen.areas:
            if area.type=='CONSOLE' and area.spaces.active.as_pointer() in STRIP_SPACES:
                area.type='DOPESHEET_EDITOR';area.spaces.active.mode='TIMELINE';area.spaces.active.show_region_header=True
    for screen in bpy.data.screens:
        if screen.as_pointer() in STATUSBAR_BACKUP:screen.show_statusbar=STATUSBAR_BACKUP[screen.as_pointer()]
    STATUSBAR_BACKUP.clear()
    for prop,color in BORDER_BACKUP.items():setattr(bpy.context.preferences.themes[0].user_interface,prop,color)
    BORDER_BACKUP.clear()
    ORIGINAL_HEADERS.clear();STRIP_SPACES.clear()
    for cls in reversed(CLASSES):bpy.utils.unregister_class(cls)
