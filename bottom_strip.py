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
FOOTER_HOVER=None    # (area_ptr, key)
FOOTER_PRESSED=None  # (area_ptr, key)



PRESET_BUTTONS = {
    'left': ('Menu','Toggle Module Menu'),
    'shelf': ('Shelf','Toggle Main Shelf'),
    'range': ('Range','Toggle TimeRange'),
    'right': ('MCP','Toggle Main Control Panel'),
    '4': ('Reset','Reset View Manager'),
    '1up3down': ('Alternate','1UP3DOWN View Manager'),
    'mixed': ('Exp','Explorer, View B and User'),
    'editor': ('Tree','ICE Tree, Render Tree or Animation Editor'),
}
SHELF_TABS = {
    'Main': (('Cube','openxsi.primitive_parameters'),('Sphere','mesh.primitive_uv_sphere_add'),
             ('Frame Selection','view3d.view_selected'),('Select All','object.select_all')),
    'General': (('Frame All','view3d.view_all'),('Frame Selection','view3d.view_selected')),
    'Primitives': (('Cube','openxsi.primitive_parameters'),('Sphere','mesh.primitive_uv_sphere_add'),
                   ('Cylinder','mesh.primitive_cylinder_add'),('Grid','mesh.primitive_grid_add')),
    'Selection': (('Select All','object.select_all'),('Select None','object.select_all')),
    'Custom': (('Search Commands','wm.search_menu'),),
}


def shelf_active(c):
    return bool(c.area and c.screen and c.area==__import__('footer_controls').shelf_area(c.screen))


def shelf_items(c):
    scale=c.preferences.system.ui_scale or 1
    tab=c.screen.get('openxsi_shelf_tab','Main')
    h=c.region.height
    for index,name in enumerate(SHELF_TABS):
        x=(5+100*index)*scale
        yield name, '', (x,h-23*scale,x+98*scale,h-2*scale), name==tab
    x=5*scale
    for label,action in SHELF_TABS[tab]:
        width=max(80,len(label)*8+16)*scale
        yield label, action, (x,3*scale,x+width,min(27*scale,h-24*scale)),False
        x+=width+3*scale


def draw_shelf(c):
    import xsi_layout as ui
    rect,rounded,_=ui.gpu_shapes()
    scale=c.preferences.system.ui_scale or 1
    aptr=c.area.as_pointer()
    rect(0,0,c.region.width,c.region.height,ui.strip_background(c))
    for label,action,(x,y,right,top),selected in shelf_items(c):
        if y>=top:
            continue
        skey=('shelf',label,action)
        bstate='SELECTED' if (selected or FOOTER_PRESSED==(aptr,skey)) else ('HOVER' if FOOTER_HOVER==(aptr,skey) else 'NORMAL')
        ui.draw_xsi_button(rect,rounded,x,y,right,top,scale,state=bstate)
        ui.blf.size(ui.FONT,11*scale)
        ui.blf.color(ui.FONT,0,0,0,1)
        ui.blf.position(ui.FONT,x+7*scale,y+5*scale,0)
        ui.blf.draw(ui.FONT,label)


def click_shelf(c,event):
    for label,action,(left,bottom,right,top),_ in shelf_items(c):
        if not (left<=event.mouse_region_x<=right and bottom<=event.mouse_region_y<=top):
            continue
        if not action:
            c.screen['openxsi_shelf_tab']=label
            c.area.tag_redraw()
            return {'FINISHED'}
        import footer_controls
        view=footer_controls.target(c)
        if view and view.type=='VIEW_3D':
            namespace,operator=action.split('.')
            op=getattr(getattr(bpy.ops,namespace),operator)
            with footer_controls.override(c,view):
                if op.poll():
                    if action=='openxsi.primitive_parameters':
                        return op('INVOKE_DEFAULT',kind=label)
                    if action=='object.select_all':
                        return op(action='DESELECT' if label=='Select None' else 'SELECT')
                    return op('INVOKE_DEFAULT')
        break
    return {'FINISHED'}


def enabled(c):
    return bool(c.area and c.area.type=='CONSOLE' and c.screen.get('openxsi_left_toolbar',False) and (c.space_data.as_pointer() in STRIP_SPACES or (c.area.y==min(a.y for a in c.screen.areas) and c.area.height<260)))


def geometry(width,height,scale):
    # Reference: ruler follows the left toolbar; command/transport spans the whole window.
    left_width,right_width=SIDE_WIDTHS
    left=left_width+47*scale;right=width-right_width-47*scale
    top=61*scale;status_h=14*scale
    y=top-26*scale;h=26*scale;controls=[]
    upper_h=min(19*scale,(top-status_h-2*scale)/2)
    def item(key,label,x,w,active=True,yy=None,hh=None):
        bottom=y if yy is None else yy;high=h if hh is None else hh
        controls.append((key,label,(x,bottom,x+w,bottom+high),active));return x+w+2*scale
    x=4*scale
    screen=bpy.context.screen
    settings=screen.get('openxsi_footer_buttons',{}) if screen else {}
    for key in PRESET_BUTTONS:
        setting=settings.get(key,{})
        if not setting.get('removed',False):
            label=setting.get('label','')
            x=item('layout_'+key,label,x,max(27,len(label)*7+8)*scale)
    fixed=879*scale;command_width=max(100*scale,width-x-fixed)
    x=item('command','Command history',x+8*scale,command_width,yy=top-17*scale,hh=17*scale)
    for key,label in [('script','Script Editor'),('debug','Scene Debugger')]:x=item(key,label,x,25*scale,True,yy=top-24*scale,hh=24*scale)
    x=item('playback','Playback',x,60*scale,yy=top-20*scale,hh=20*scale)
    for key,label in [('first',''),('prev_key',''),('prev',''),('reverse',''),('stop',''),('play',''),('next',''),('next_key',''),('last',''),('loop','Loop')]:
        x=item(key,label,x,27*scale)
    x=item('audio','Audio',x,27*scale,True)
    x=item('current','1',x,42*scale,yy=top-22*scale,hh=18*scale)
    x=item('all','All',x,29*scale,yy=top-22*scale,hh=18*scale)
    animation_x=x
    x=item('animation','Animation',x,72*scale,yy=top-upper_h,hh=upper_h)
    item('auto','Auto',animation_x,36*scale,yy=status_h+scale,hh=upper_h)
    item('key_prev','<',animation_x+38*scale,15*scale,True,yy=status_h+scale,hh=upper_h)
    item('key_next','>',animation_x+55*scale,15*scale,True,yy=status_h+scale,hh=upper_h)
    x=item('key','Key',x,31*scale)
    item('marked','Key Marked Parameters *',x,max(100*scale,width-x-5*scale),False,yy=status_h+scale,hh=top-status_h-scale)
    screen=bpy.context.screen
    if screen:
        if not screen.get('openxsi_optional_switcher',True):controls=[item for item in controls if not item[0].startswith('layout_')]
        if not screen.get('openxsi_optional_playback',True):controls=[item for item in controls if item[0] not in {'playback','first','prev_key','prev','reverse','stop','play','next','next_key','last','loop'}]
    range_visible=screen is None or screen.get('openxsi_optional_range',True)
    auxiliary=(left,right,top+3*scale,top+21*scale)
    ruler=(left,right,top+(24 if range_visible else 3)*scale,
           top+(45 if range_visible else 26)*scale)
    return controls,ruler,auxiliary


def draw():
    c=bpy.context
    if shelf_active(c):
        draw_shelf(c)
        return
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
        for value,x,y in [(a,x1-47*scale,py1),(b,x2+4*scale,py1)]:
            rounded(x,y,x+43*scale,y+17*scale,3*scale,(.22,.22,.22,1));text(value,x+4*scale,y+4*scale,(.95,.95,.95,1),10)
    if c.screen.get('openxsi_optional_timeline',True):
        for value,x in ((start,x1-47*scale),(end,x2+4*scale)):
            rounded(x,y1,x+43*scale,y1+17*scale,3*scale,(.22,.22,.22,1))
            text(value,x+4*scale,y1+4*scale,(.95,.95,.95,1),10)
    aptr=c.area.as_pointer()
    for i in range(4):
        ux=(5+i*27)*scale;uy=py1;dark=(.2,.2,.2,1)
        import left_layouts
        chosen=left_layouts.MODES.index(left_layouts.mode(c))
        mkey=f'mode_{i}'
        mstate='SELECTED' if (i==chosen or FOOTER_PRESSED==(aptr,mkey)) else ('HOVER' if FOOTER_HOVER==(aptr,mkey) else 'NORMAL')
        ui.draw_xsi_button(rect,rounded,ux,uy,ux+24*scale,uy+22*scale,scale,state=mstate)
        face_inner=(.88,.87,.86,1) if mstate=='SELECTED' else ((.73,.72,.71,1) if mstate=='HOVER' else (.66,.65,.64,1))
        if i==0:
            for dx,dy in [(2,2),(6,6),(10,10)]:
                rect(ux+dx*scale,uy+dy*scale,ux+(dx+10)*scale,uy+(dy+9)*scale,dark)
                rect(ux+(dx+2)*scale,uy+(dy+2)*scale,ux+(dx+8)*scale,uy+(dy+7)*scale,face_inner)
        elif i==1:
            polygon([(ux+5*scale,uy+4*scale),(ux+8*scale,uy+3*scale),(ux+19*scale,uy+17*scale),(ux+16*scale,uy+20*scale)],dark)
        elif i==2:
            rounded(ux+4*scale,uy+3*scale,ux+20*scale,uy+19*scale,7*scale,dark)
            for dx,dy in [(8,7),(14,7),(8,13)]:rounded(ux+dx*scale,uy+dy*scale,ux+(dx+3)*scale,uy+(dy+3)*scale,scale,face_inner)
        else:
            for dx in [4,12]:
                rect(ux+dx*scale,uy+4*scale,ux+(dx+7)*scale,uy+19*scale,dark)
                rect(ux+(dx+1)*scale,uy+5*scale,ux+(dx+6)*scale,uy+18*scale,face_inner)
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
    kstate='NONE'
    try:kstate=__import__('right_tabs_ui').key_state_at_frame(c)
    except Exception:pass
    for key,label,(bx1,by1,bx2,by2),active in controls:
        if key=='key' and not (bpy.ops.openxsi.key_marked.poll() or bpy.ops.openxsi.transform_key.poll()):active=False
        if bx1>=region.width:continue
        bx2=min(bx2,region.width-2*scale)
        is_layout_sel=(key=='layout_'+c.screen.get('openxsi_footer_preset','4'))
        is_auto_on=(key=='auto' and sc.tool_settings.use_keyframe_insert_auto)
        is_loop_on=(key=='loop' and getattr(sc,'openxsi_playback_loop',True))
        is_audio_on=(key=='audio' and bool(sc.use_audio_scrub))
        playing=(key=='play' and c.screen.is_animation_playing)
        is_pressed=(FOOTER_PRESSED==(aptr,key))
        is_hovered=(active and FOOTER_HOVER==(aptr,key))
        if key in {'marked','command'}:
            color=(.67,.67,.67,1)
            rounded(bx1+scale,by1-scale,bx2+scale,by2-scale,5*scale,(.38,.38,.38,1))
            rounded(bx1,by1,bx2,by2,5*scale,(.86,.86,.86,1))
            rounded(bx1+scale,by1+scale,bx2-scale,by2-scale,4*scale,color)
        else:
            is_sel=bool(is_layout_sel or playing or is_loop_on or is_audio_on or is_pressed)
            bstate='SELECTED' if is_sel else ('HOVER' if is_hovered else 'NORMAL')
            base_col=(.76,.47,.43,1) if is_auto_on else (.66,.65,.64,1)
            color=(.88,.87,.86,1) if bstate=='SELECTED' else ((.73,.72,.71,1) if bstate=='HOVER' else base_col)
            if is_auto_on and bstate=='HOVER':
                base_col=(.84,.54,.50,1)
                color=base_col
            ui.draw_xsi_button(rect,rounded,bx1,by1,bx2,by2,scale,state=bstate,base_color=base_col)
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
        if key in {'script','debug','audio','loop'}:
            cx=(bx1+bx2)/2;cy=(by1+by2)/2;ink=(.20,.20,.20,1) if active else (.43,.43,.43,1)
            if key=='script':
                pass  # Crisp scroll icon drawn by right_tabs_panels.draw_strip_icons
            elif key=='debug':
                pass  # Crisp Scene Debugger icon drawn by right_tabs_panels.draw_strip_icons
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
            if label:
                text(label,bx1+4*scale,by1+7*scale,size=10)
                continue
            gx1=bx1+5*scale;gx2=bx2-5*scale;gy1=by1+4*scale;gy2=by2-4*scale
            rect(gx1,gy1,gx2,gy2,(.44,.44,.44,1))
            if key=='layout_4':
                rect((gx1+gx2)/2-scale,gy1,(gx1+gx2)/2+scale,gy2,(.78,.78,.78,1))
                rect(gx1,(gy1+gy2)/2-scale,gx2,(gy1+gy2)/2+scale,(.78,.78,.78,1))
            elif key=='layout_left':rect(gx1,gy1,gx1+4*scale,gy2,(.84,.84,.84,1))
            elif key=='layout_shelf':rect(gx1,gy2-4*scale,gx2,gy2,(.84,.84,.84,1))
            elif key=='layout_range':rect(gx1,gy1,gx2,gy1+4*scale,(.84,.84,.84,1))
            elif key=='layout_right':rect(gx2-4*scale,gy1,gx2,gy2,(.84,.84,.84,1))
            elif key=='layout_1up3down':
                mid=(gy1+gy2)/2
                rect(gx1,mid,gx2,mid+scale,(.84,.84,.84,1))
                for part in (1,2):
                    xx=gx1+(gx2-gx1)*part/3
                    rect(xx,gy1,xx+scale,mid,(.84,.84,.84,1))
            elif key=='layout_mixed':
                mid=(gx1+gx2)/2
                rect(mid,gy1,mid+scale,gy2,(.84,.84,.84,1))
                rect(mid,(gy1+gy2)/2,gx2,(gy1+gy2)/2+scale,(.84,.84,.84,1))
            elif key=='layout_editor':
                mid=(gy1+gy2)/2
                divider=(gx1+gx2)/2
                ink=(.87,.87,.87,1)
                rect(gx1,mid,gx2,mid+scale,ink)
                rect(divider,mid,divider+scale,gy2,ink)
                rect(gx1+3*scale,gy1+3*scale,gx2-3*scale,gy1+4*scale,ink)
            else:text(label,(gx1+gx2)/2-3*scale,gy1+3*scale,(.95,.95,.95,1))
            continue
        if key in {'first','prev_key','prev','reverse','stop','play','next','next_key','last'}:
            midx=(bx1+bx2)/2;midy=(by1+by2)/2;dark=(.19,.19,.19,1)
            if key=='stop':rect(midx-5*scale,midy-5*scale,midx+5*scale,midy+5*scale,dark)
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
            kcol=(.84,.14,.10,1) if kstate=='KEYED' else ((.16,.62,.20,1) if kstate=='ANIMATED' else (.34,.34,.34,1))
            rounded(cx-7*scale,cy,cx+scale,cy+8*scale,4*scale,kcol)
            polygon([(cx-scale,cy+scale),(cx+9*scale,cy-9*scale),(cx+11*scale,cy-6*scale),(cx+2*scale,cy+3*scale)],kcol)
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
    from footer_controls import HINTS
    for fraction,label in zip((.56,.70,.84),HINTS):
        text(label,region.width*fraction,5*scale,(.25,.25,.25,1),10)



class OPENXSI_OT_bottom_settings(bpy.types.Operator):
    bl_idname='openxsi.bottom_settings';bl_label='Timeline / Playback Settings'
    def invoke(self,c,event):return bpy.ops.openxsi.play_control()
    def execute(self,c):return bpy.ops.openxsi.play_control()


def button_context(c,event):
    scale=c.preferences.system.ui_scale or 1
    controls,_,_=geometry(c.region.width,c.region.height,scale)
    key=next((key[7:] for key,_,(left,bottom,right,top),_ in controls
              if key.startswith('layout_') and left<=event.mouse_region_x<=right
              and bottom<=event.mouse_region_y<=top), '')
    settings=c.screen.get('openxsi_footer_buttons',{})
    if not key and not settings:
        return {'FINISHED'}

    def menu(self,context):
        if key:
            self.layout.operator_context='INVOKE_DEFAULT'
            self.layout.operator('openxsi.footer_button',text='Customize Buttonâ€¦').key=key
            self.layout.operator_context='EXEC_DEFAULT'
            props=self.layout.operator('openxsi.footer_button',text='Remove Button')
            props.key=key
            props.remove=True
        if settings:
            self.layout.operator_context='EXEC_DEFAULT'
            self.layout.operator('openxsi.footer_button',text='Restore Default Buttons').reset=True

    title=settings.get(key,{}).get('tooltip',PRESET_BUTTONS.get(key,('','Viewport Presets'))[1])
    c.window_manager.popup_menu(menu,title=title)
    return {'FINISHED'}


class OPENXSI_OT_footer_button(bpy.types.Operator):
    bl_idname='openxsi.footer_button'
    bl_label='Customize Button'

    key:bpy.props.StringProperty()
    remove:bpy.props.BoolProperty()
    reset:bpy.props.BoolProperty()
    label:bpy.props.StringProperty(name='Button Label',maxlen=24)
    tooltip:bpy.props.StringProperty(name='Tooltip',maxlen=100)
    action:bpy.props.EnumProperty(
        name='Action',items=[(key,label,tip) for key,(label,tip) in PRESET_BUTTONS.items()])

    def invoke(self,c,event):
        setting=c.screen.get('openxsi_footer_buttons',{}).get(self.key,{})
        self.label=setting.get('label','')
        self.tooltip=setting.get('tooltip',PRESET_BUTTONS[self.key][1])
        self.action=setting.get('action',self.key)
        return __import__('generic_ppg').open_operator_ppg(c,self,width=380)

    def draw(self,c):
        for prop in ('label','tooltip','action'):
            self.layout.prop(self,prop)

    def execute(self,c):
        if self.reset:
            if 'openxsi_footer_buttons' in c.screen:
                del c.screen['openxsi_footer_buttons']
        elif self.key in PRESET_BUTTONS:
            settings=c.screen.get('openxsi_footer_buttons',{})
            values=settings.to_dict() if hasattr(settings,'to_dict') else {}
            values[self.key]=({'removed':True} if self.remove else
                              {'label':self.label,'tooltip':self.tooltip,'action':self.action})
            c.screen['openxsi_footer_buttons']=values
        for area in c.screen.areas:
            area.tag_redraw()
        return {'FINISHED'}


class OPENXSI_OT_bottom_mouse(bpy.types.Operator):
    bl_idname='openxsi.bottom_mouse';bl_label='OpenXSI Timeline'
    @classmethod
    def poll(cls,c):return (enabled(c) or shelf_active(c)) and c.region and c.region.type=='WINDOW'
    def scrub(self,c,x):
        scale=c.preferences.system.ui_scale or 1
        left,right,_,_=geometry(c.region.width,c.region.height,scale)[1]
        f=c.scene.frame_start+(x-left)/max(1,right-left)*(c.scene.frame_end-c.scene.frame_start)
        c.scene.frame_set(round(min(c.scene.frame_end,max(c.scene.frame_start,f))));c.area.tag_redraw()
    def invoke(self,c,event):
        if shelf_active(c):
            return click_shelf(c,event) if event.type=='LEFTMOUSE' else {'FINISHED'}
        if event.type=='RIGHTMOUSE':
            return button_context(c,event)
        if event.type!='LEFTMOUSE':return {'FINISHED'}
        c.window.cursor_set('DEFAULT')
        scale=c.preferences.system.ui_scale or 1;x=event.mouse_region_x;y=event.mouse_region_y
        controls,ruler,preview=geometry(c.region.width,c.region.height,scale)
        if preview[2]<=y<=preview[3]+4*scale and 5*scale<=x<=(5+3*27+24)*scale:
            index=int((x/scale-5)//27)
            if 0<=index<4:left_layouts.select(c,index)
            return {'FINISHED'}
        hit=next((key for key,_,(x1,y1,x2,y2),active in controls if active and x1<=x<=x2 and y1<=y<=y2),None)
        if not hit and y>=preview[2]:
            if c.screen.get('openxsi_optional_timeline',True) and ruler[0]<=x<=ruler[1] and ruler[2]<=y<=ruler[3]:
                self._drag_mode='SCRUB'
                self.scrub(c,x);c.window_manager.modal_handler_add(self);return {'RUNNING_MODAL'}
            if c.screen.get('openxsi_optional_range',True) and preview[2]<=y<=preview[3]:
                px1,px2,_,_=preview
                if px1<=x<=px2:
                    sc=c.scene;start=sc.frame_start;end=max(start+1,sc.frame_end);span=end-start
                    a=sc.frame_preview_start if sc.use_preview_range else start
                    b=sc.frame_preview_end if sc.use_preview_range else end
                    ax=px1+(a-start)/span*(px2-px1);bx=px1+(b-start)/span*(px2-px1)
                    sc.use_preview_range=True;sc.frame_preview_start=a;sc.frame_preview_end=b
                    tol=10*scale
                    if abs(x-ax)<=tol:self._drag_mode='SUB_L'
                    elif abs(x-bx)<=tol:self._drag_mode='SUB_R'
                    elif ax<x<bx:
                        self._drag_mode='SUB_PAN';self._pan_x0=x;self._pan_a0=a;self._pan_b0=b
                    else:
                        f=round(min(end,max(start,start+(x-px1)/max(1,px2-px1)*span)))
                        if abs(f-a)<abs(f-b):
                            sc.frame_preview_start=min(f,b-1);self._drag_mode='SUB_L'
                        else:
                            sc.frame_preview_end=max(f,a+1);self._drag_mode='SUB_R'
                    c.area.tag_redraw();c.window_manager.modal_handler_add(self);return {'RUNNING_MODAL'}
                return bpy.ops.openxsi.play_control()
            if c.screen.get('openxsi_optional_timeline',True) and ruler[2]<=y<=ruler[3]:
                return bpy.ops.openxsi.play_control()
            return {'FINISHED'}
        if not hit:return {'FINISHED'}
        if hit.startswith('layout_'):
            return bpy.ops.openxsi.footer_action(action=c.screen.get('openxsi_footer_buttons',{}).get(hit[7:],{}).get('action',hit[7:]))
        if hit=='playback':self._pending_menu='OPENXSI_MT_playback_menu';c.window_manager.modal_handler_add(self);return {'RUNNING_MODAL'}
        if hit=='script':
            try:__import__('footer_controls').script_editor(c)
            except Exception as exc:self.report({'WARNING'},str(exc))
            return {'FINISHED'}
        if hit=='debug':
            try:__import__('softimage_submenus').open_scene_debugger_ppg(c)
            except Exception as exc:self.report({'WARNING'},str(exc))
            return {'FINISHED'}
        if hit=='audio':
            c.scene.use_audio_scrub=not c.scene.use_audio_scrub
            __import__('footer_controls').notice(c,'Audio Scrubbing: '+('On' if c.scene.use_audio_scrub else 'Off'))
            c.area.tag_redraw();return {'FINISHED'}
        if hit in {'key_prev','key_next'}:
            try:bpy.ops.screen.keyframe_jump(next=(hit=='key_next'))
            except Exception:pass
            c.area.tag_redraw();return {'FINISHED'}
        if hit in {'current','animation'}:return bpy.ops.openxsi.play_control()
        if hit=='command':
            import xsi_layout
            target=xsi_layout.target_view(c)
            if target:
                with c.temp_override(area=target,region=next(r for r in target.regions if r.type=='WINDOW')):return bpy.ops.wm.search_menu('INVOKE_DEFAULT')
            return {'FINISHED'}
        if hit=='auto':c.scene.tool_settings.use_keyframe_insert_auto=not c.scene.tool_settings.use_keyframe_insert_auto
        if hit=='key':
            if event.shift and bpy.ops.openxsi.remove_key_marked.poll():return bpy.ops.openxsi.remove_key_marked()
            if bpy.ops.openxsi.key_marked.poll():return bpy.ops.openxsi.key_marked()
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
            cur=bool(getattr(c.scene,'openxsi_playback_loop',True))
            if hasattr(c.scene,'openxsi_playback_loop'):c.scene.openxsi_playback_loop=not cur
            __import__('footer_controls').notice(c,'Loop Playback: '+('On' if not cur else 'Off (Play Once)'))
        if hit=='all':c.scene.use_preview_range=False
        c.area.tag_redraw();return {'FINISHED'}
    def modal(self,c,event):
        menu=getattr(self,'_pending_menu',None)
        if menu:
            if event.type=='LEFTMOUSE' and event.value=='RELEASE':
                self._pending_menu=None
                bpy.ops.wm.call_menu(name=menu)
                return {'FINISHED'}
            if event.type in {'ESC','RIGHTMOUSE'}:
                self._pending_menu=None
                return {'CANCELLED'}
            return {'RUNNING_MODAL'}
        if event.type=='MOUSEMOVE':
            dm=getattr(self,'_drag_mode','SCRUB')
            if dm=='SCRUB':
                self.scrub(c,event.mouse_region_x)
            else:
                scale=c.preferences.system.ui_scale or 1
                px1,px2,_,_=geometry(c.region.width,c.region.height,scale)[2]
                sc=c.scene;start=sc.frame_start;end=max(start+1,sc.frame_end);span=end-start
                if dm=='SUB_L':
                    f=round(min(sc.frame_preview_end-1,max(start,start+(event.mouse_region_x-px1)/max(1,px2-px1)*span)))
                    sc.frame_preview_start=f
                elif dm=='SUB_R':
                    f=round(max(sc.frame_preview_start+1,min(end,start+(event.mouse_region_x-px1)/max(1,px2-px1)*span)))
                    sc.frame_preview_end=f
                elif dm=='SUB_PAN':
                    df=round((event.mouse_region_x-self._pan_x0)/max(1,px2-px1)*span)
                    w=self._pan_b0-self._pan_a0
                    na=max(start,min(end-w,self._pan_a0+df))
                    sc.frame_preview_start=na;sc.frame_preview_end=na+w
                c.area.tag_redraw()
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


def timeline_height(screen):
    scale=bpy.context.preferences.system.ui_scale or 1
    return (110 if screen.get('openxsi_optional_range',True) else 89)*scale


def resize_timeline_boundary(window,footer,target=None):
    """Move the shared edge from inside a viewport span, away from split junctions."""
    screen=window.screen
    if target is None:target=timeline_height(screen)
    delta=round(target-footer.height)
    if abs(delta)<=1:
        return False

    edge_y=footer.y+footer.height
    left,right=footer.x,footer.x+footer.width
    spans=[]
    for area in screen.areas:
        if area==footer or abs(area.y-edge_y)>4:
            continue
        start,end=max(left,area.x),min(right,area.x+area.width)
        if end-start>=12:
            spans.append((end-start,(start+end)//2))
    if not spans:
        return False

    with bpy.context.temp_override(window=window,area=footer,region=None):
        if not bpy.ops.screen.area_move.poll():
            return False
        # Prefer a long shared segment rather than the footer midpoint,
        # which can coincide with a viewport split.
        _,x=max(spans)
        return bpy.ops.screen.area_move(x=x,y=edge_y,delta=delta)=={'FINISHED'}


def expand_footer(window):
    global SIDE_WIDTHS
    if bpy.app.background:return False
    screen=window.screen
    if not screen.get('openxsi_left_toolbar',False) or screen.get('openxsi_layout_building',False):return False
    if screen.as_pointer() in __import__('footer_controls').LAYOUT_TRANSITIONS:
        return True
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
    import right_panel
    sidebar=next((a for a in screen.areas if a.type=='PROPERTIES'
                  and (a.as_pointer() in right_panel.AREAS or
                       (screen.get('openxsi_right_panel') and a.x==max(b.x for b in screen.areas)
                        and a.height>window.height*.6))),None)
    SIDE_WIDTHS=(toolbar.width if toolbar else 0,sidebar.width if sidebar else 0)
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
    from footer_controls import LAYOUT_TRANSITIONS
    if screen.as_pointer() not in LAYOUT_TRANSITIONS and resize_timeline_boundary(window,footer):
        return True

    if sidebar:
        delta=round(sidebar.width-166*(bpy.context.preferences.system.ui_scale or 1))
        if abs(delta)>1:
            with bpy.context.temp_override(window=window,area=None,region=None):
                if bpy.ops.screen.area_move.poll():
                    if bpy.ops.screen.area_move(x=sidebar.x,y=sidebar.y+sidebar.height//2,delta=delta)=={'FINISHED'}:
                        return True
    # Keep the workflow strip at its reference width when Blender scales the screen.
    if toolbar:
        delta=round(left_layouts.WIDTHS[left_layouts.MODES.index(screen.get('openxsi_left_layout','STANDARD'))]*(bpy.context.preferences.system.ui_scale or 1)-toolbar.width)
        if abs(delta)>1:
            with bpy.context.temp_override(window=window,area=None,region=None):
                if bpy.ops.screen.area_move.poll():
                    if bpy.ops.screen.area_move(x=toolbar.x+toolbar.width,y=toolbar.y+toolbar.height//2,delta=delta)=={'FINISHED'}:
                        return True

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
        if expand_footer(window):continue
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
    def poll(cls,c):return enabled(c) or shelf_active(c)
    def invoke(self,c,event):
        global FOOTER_HOVER
        c.window.cursor_set('DEFAULT')
        try:
            import xsi_layout, layout_state
            if xsi_layout.TOOLBAR_HOVER is not None or xsi_layout.TOOLBAR_PRESSED is not None:
                xsi_layout.TOOLBAR_HOVER=None
                xsi_layout.TOOLBAR_PRESSED=None
                for a in c.screen.areas:
                    if layout_state.is_toolbar(a):a.tag_redraw()
        except Exception:
            pass
        aptr=c.area.as_pointer()
        scale=c.preferences.system.ui_scale or 1
        x=event.mouse_region_x;y=event.mouse_region_y
        new_hov=None
        if shelf_active(c):
            for label,action,(left,bottom,right,top),_ in shelf_items(c):
                if left<=x<=right and bottom<=y<=top:
                    new_hov=(aptr,('shelf',label,action))
                    break
        else:
            controls,_,preview=geometry(c.region.width,c.region.height,scale)
            if preview[2]<=y<=preview[3]+4*scale and 5*scale<=x<=(5+3*27+24)*scale:
                idx=int((x/scale-5)//27)
                if 0<=idx<4:new_hov=(aptr,f'mode_{idx}')
            if new_hov is None:
                hit=next((key for key,_,(x1,y1,x2,y2),active in controls if active and key not in {'marked','command'} and x1<=x<=x2 and y1<=y<=y2),None)
                if hit:new_hov=(aptr,hit)
        if new_hov!=FOOTER_HOVER:
            FOOTER_HOVER=new_hov
            c.area.tag_redraw()
        return {'PASS_THROUGH'}


CLASSES=[OPENXSI_OT_footer_pointer,OPENXSI_OT_footer_button,OPENXSI_OT_bottom_settings,OPENXSI_OT_bottom_mouse,OPENXSI_OT_bottom_keyboard]
CONSOLE_CLICK_STATES = {}


def sync_console_clicks(enabled):
    console = bpy.context.window_manager.keyconfigs.user.keymaps.get('Console')
    if console is None:
        return
    for item in console.keymap_items:
        if item.type != 'LEFTMOUSE' or item.idname not in {'console.select_set', 'console.select_word'}:
            continue
        if enabled:
            CONSOLE_CLICK_STATES.setdefault(item.id, item.active)
            item.active = False
        elif item.id in CONSOLE_CLICK_STATES:
            item.active = CONSOLE_CLICK_STATES.pop(item.id)


def register():
    global HANDLE,CONSOLE_HANDLE
    for cls in CLASSES:bpy.utils.register_class(cls)
    if not bpy.app.background:CONSOLE_HANDLE=bpy.types.SpaceConsole.draw_handler_add(draw,(),'WINDOW','POST_PIXEL')
    kc=bpy.context.window_manager.keyconfigs.addon
    km=kc.keymaps.get('User Interface') or kc.keymaps.new(name='User Interface',space_type='EMPTY',region_type='WINDOW')
    # Saved Console keymaps can omit bindings added to the add-on keyconfig.
    user=bpy.context.window_manager.keyconfigs.user
    console=user.keymaps.get('Console') or user.keymaps.new(name='Console',space_type='CONSOLE',region_type='WINDOW')
    pointer=next((entry for entry in console.keymap_items if entry.idname=='openxsi.footer_pointer' and entry.type=='MOUSEMOVE'),None)
    if pointer is None:pointer=console.keymap_items.new('openxsi.footer_pointer','MOUSEMOVE','ANY',head=True);KEYMAPS.append((console,pointer))
    pointer.active=True
    for button in ['LEFTMOUSE','MIDDLEMOUSE','RIGHTMOUSE']:
        item=next((entry for entry in console.keymap_items if entry.idname=='openxsi.bottom_mouse' and entry.type==button and entry.value=='PRESS'),None)
        if item is None:item=console.keymap_items.new('openxsi.bottom_mouse',button,'PRESS',head=True);KEYMAPS.append((console,item))
        item.active=True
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








