"""XSI-style workflow strip and reduced Blender headers, isolated to this process."""
import bpy, blf
from pathlib import Path
import menu_system, layout_state, viewport_menu, left_layouts
WORKFLOWS=['Model','Animate','Render','ICE','Simulate','Hair']
WORKFLOW_KEYS={'Model':'1','Animate':'2','Render':'3','ICE':'4','Simulate':'Ctrl+4','Hair':'Ctrl+2'}
WORKFLOW_BINDINGS=(('Model','ONE',False),('Animate','TWO',False),('Render','THREE',False),('ICE','FOUR',False),('Simulate','FOUR',True),('Hair','TWO',True))
DRAW_HANDLE=None
HEADER_HANDLE=None
ORIGINALS={}
KEYMAPS=[]
LAST_VIEW=None
SCROLL={}
WORKFLOW_POPUP=None
def rgba(rgb):return tuple(v/255 for v in rgb)+(1,)
# Dominant interior pixels in Steve's six Softimage 2015 SP2 captures.
# Native selector, section and view-header shades are slightly different.
SELECTOR_COLORS={name:rgba(rgb) for name,rgb in {
    'Model':(160,140,168),'Animate':(133,167,145),'Render':(139,153,166),
    'ICE':(178,191,194),'Simulate':(184,137,137),'Hair':(184,141,112)}.items()}
SECTION_COLORS={name:rgba(rgb) for name,rgb in {
    'Model':(160,139,163),'Animate':(128,168,147),'Render':(139,153,163),
    'ICE':(178,191,194),'Simulate':(184,137,137),'Hair':(184,141,112)}.items()}
VIEW_HEADER_COLORS={name:rgba(rgb) for name,rgb in {
    'Model':(160,139,163),'Animate':(128,168,147),'Render':(139,153,163),
    'ICE':(178,191,194),'Simulate':(171,136,135),'Hair':(185,139,110)}.items()}
FONT=0
FONT_BOLD=0
FONT_PATH=None
FONT_BOLD_PATH=None
THEME_BACKUP={}
WORKFLOW_COLORS={'Model':(.52,.45,.55,1),'Animate':(.43,.57,.49,1),'Render':(.47,.55,.61,1),'ICE':(.43,.58,.69,1),'Simulate':(.64,.46,.48,1),'Hair':(.64,.54,.43,1)}

def refresh(context):
    for window in context.window_manager.windows:
        for area in window.screen.areas:area.tag_redraw()

def workflow(context):return context.scene.openxsi_workflow

def shortcut_workflow(event):
    if any(getattr(event,modifier,False) for modifier in ('shift','alt','oskey')):return None
    return next((name for name,key,ctrl in WORKFLOW_BINDINGS if event.type==key and bool(event.ctrl)==ctrl),None)

def set_workflow(context,name):
    """One transition for both selector and keyboard; never changes the scene contents or views."""
    global WORKFLOW_POPUP
    if name not in WORKFLOWS:return {'CANCELLED'}
    import left_menu
    if left_menu.ACTIVE is not None:left_menu.ACTIVE.finish(context)
    WORKFLOW_POPUP=None
    context.screen['openxsi_left_layout']='STANDARD'
    context.scene.openxsi_workflow=name
    SCROLL.clear();refresh(context)
    return {'FINISHED'}

def toolbar_enabled(context,kind,path):
    """Native empty-selection greying, independent of missing implementation notes."""
    if kind in {'section','pass'}:return True
    if path in {'Render/Get/Shader','Render/Get/Texture','Render/Modify/Shader','Render/Modify/Texture'}:
        obj=context.view_layer.objects.active
        return bool(obj and obj.active_material)
    if path in {'Hair/Modify/Transfer Map','Hair/Modify/Copy Style','Hair/Display/Style','Hair/Display/Stretchy','Hair/Display/Fix'}:
        return path in menu_system.COMMANDS and menu_system.allowed(path,context)
    return True

def pass_label(context):return context.view_layer.name

def toolbar_text(label,width,measure):
    """Fit pass names without spilling beyond the narrow native toolbar."""
    if measure(label)<=width:return label
    while label and measure(label+'…')>width:label=label[:-1]
    return label+'…' if label else ''

def toolbar_rows(context,width,height):
    scale=context.preferences.system.ui_scale
    rowh=29*scale
    header=next((r for r in context.area.regions if r.type=='HEADER'),None)
    overlap=header.height if header and header.y>=context.region.y and header.y<context.region.y+height else 0
    y=height-2*scale-overlap+SCROLL.get(context.area.spaces.active.as_pointer(),0)
    rows=[]
    def add(kind,label,path=''):
        nonlocal y
        pitch=(18 if kind=='section' else 29)*scale
        y-=pitch;rows.append((kind,label,path,(3*scale,y,width-3*scale,y+pitch-(1 if kind=='section' else 3)*scale)))
    for kind,label,path in menu_system.entries(workflow(context)):
        # Supplemental Blender actions stay reachable from the top ICE menu;
        # they are not part of the six native toolbar silhouettes.
        if kind=='section' and label=='Blender':break
        if kind=='section':
            add('section',label)
            if workflow(context)=='Render' and label=='Pass':add('pass',pass_label(context),'$pass')
        elif kind=='branch':add('menu',label,path)
        elif kind=='command':add('command',label,path)
    return rows

def strip_background(context):
    color=context.preferences.themes[0].dopesheet_editor.space.header
    return tuple(color[:3])+(1,)

def gpu_shapes():
    import gpu,math
    from gpu_extras.batch import batch_for_shader
    shader=gpu.shader.from_builtin('UNIFORM_COLOR')
    def polygon(points,color):
        batch=batch_for_shader(shader,'TRI_FAN',{'pos':points});shader.bind();shader.uniform_float('color',color);batch.draw(shader)
    def rect(x1,y1,x2,y2,color):polygon([(x1,y1),(x2,y1),(x2,y2),(x1,y2)],color)
    def rounded(x1,y1,x2,y2,radius,color):
        r=min(radius,(x2-x1)/2,(y2-y1)/2);points=[]
        for cx,cy,start in [(x2-r,y2-r,0),(x1+r,y2-r,90),(x1+r,y1+r,180),(x2-r,y1+r,270)]:
            for step in range(5):
                a=math.radians(start+step*22.5);points.append((cx+r*math.cos(a),cy+r*math.sin(a)))
        polygon(points,color)
    return rect,rounded,polygon

def draw_viewport_outline(c):
    """One area-sized frame, clipped into the header and window draw regions."""
    if c.area.type!='VIEW_3D' or not (c.screen.get('openxsi_left_toolbar',False) or c.workspace.name.startswith('OpenXSI')):return
    r=c.region;s=c.preferences.system.ui_scale or 1
    rect,_,_=gpu_shapes()
    # Use the combined visible regions rather than drawing a closed box around
    # each region. Both callbacks share coordinates, including flipped headers.
    regions=[v for v in c.area.regions if v.type in {'WINDOW','HEADER'} and v.width>1 and v.height>1]
    left=min(v.x for v in regions)-r.x;right=max(v.x+v.width for v in regions)-r.x
    bottom=min(v.y for v in regions)-r.y;top=max(v.y+v.height for v in regions)-r.y
    for inset,color in [(2,(.31,.31,.31,1)),(3,(.82,.82,.82,1)),(4,(.59,.59,.59,1))]:
        x1=left+inset*s;x2=right-inset*s;y1=bottom+inset*s;y2=top-inset*s
        rect(x1,y1,x2,y1+s,color);rect(x1,y2-s,x2,y2,color)
        rect(x1,y1,x1+s,y2,color);rect(x2-s,y1,x2,y2,color)


def draw_view_frame(c,origin=None):
    if c.area.type!='VIEW_3D' or not (c.screen.get('openxsi_left_toolbar',False) or c.workspace.name.startswith('OpenXSI')):return
    draw_viewport_outline(c)
    r=c.region;s=c.preferences.system.ui_scale or 1;rect,rounded,polygon=gpu_shapes()
    # Softimage-style orientation triad, separate from the hover navigation cube.
    from mathutils import Vector
    import math
    cx,cy=origin if origin is not None else (23*s,25*s)
    rotation=c.space_data.region_3d.view_rotation.inverted()
    for label,vector,color in [('X',(1,0,0),(.85,.12,.10,1)),('Y',(0,0,1),(.12,.72,.12,1)),('Z',(0,-1,0),(.10,.23,.9,1))]:
        v=rotation @ Vector(vector);dx=v.x*18*s;dy=v.y*18*s
        length=math.hypot(dx,dy)
        if length<2*s:continue
        nx=-dy/length*s;ny=dx/length*s
        polygon([(cx+nx,cy+ny),(cx+dx+nx,cy+dy+ny),(cx+dx-nx,cy+dy-ny),(cx-nx,cy-ny)],color)
        polygon([(cx+dx,cy+dy),(cx+dx-dx/length*5*s+nx*2,cy+dy-dy/length*5*s+ny*2),(cx+dx-dx/length*5*s-nx*2,cy+dy-dy/length*5*s-ny*2)],color)
        blf.size(FONT,9*s);blf.color(FONT,*color);blf.position(FONT,cx+dx+2*s,cy+dy+2*s,0);blf.draw(FONT,label)
    if origin is None:
        cm=__import__('construction_modes');obj=c.active_object
        label=cm.LABELS[obj['ox_region_kind']]+' (editing)' if cm.draft(obj) else 'Result'
        blf.size(FONT,11*s);blf.color(FONT,.94,.94,.94,1);blf.position(FONT,6*s,6*s,0);blf.draw(FONT,label)


def draw_strip():
    context=bpy.context
    if (context.screen.get('openxsi_floating_menu') or context.screen.get('openxsi_sphere_window') or context.screen.get('openxsi_text_window') or context.screen.get('openxsi_primitive_window') or context.screen.get('openxsi_lattice_window') or context.screen.get('openxsi_material_window') or (context.screen.get('openxsi_userdata_window') or context.screen.get('openxsi_texture_window'))):return
    if not layout_state.is_toolbar(context.area):
        draw_view_frame(context);return
    region=context.region;rect,rounded,polygon=gpu_shapes();scale=context.preferences.system.ui_scale
    background=strip_background(context);rect(0,0,region.width,region.height,background)
    if left_layouts.mode(context)!='STANDARD':
        left_layouts.draw(context,rect,rounded,polygon);return
    for kind,label,path,(x1,y1,x2,y2) in toolbar_rows(context,region.width,region.height):
        if y2<0 or y1>region.height:continue
        section=kind=='section'
        color=SECTION_COLORS[workflow(context)] if section else background
        if kind=='pass':
            rounded(x1,y1+5*scale,x2,y2-3*scale,5*scale,(.20,.20,.20,1))
            blf.size(FONT,11*scale);blf.color(FONT,.93,.93,.93,1)
            text=toolbar_text(label,max(0,x2-x1-19*scale),lambda text:blf.dimensions(FONT,text)[0])
            blf.position(FONT,x1+5*scale,y1+9*scale,0);blf.draw(FONT,text)
            cx=x2-8*scale;cy=(y1+y2)/2+scale
            polygon([(cx-4*scale,cy+2*scale),(cx+4*scale,cy+2*scale),(cx,cy-3*scale)],(.85,.85,.85,1))
            continue
        if section:
            rect(x1,y1,x2,y2,color);rect(x1,y2-1,x2,y2,(.86,.86,.86,1));rect(x1,y1,x2,y1+1,(.40,.40,.40,1))
        else:
            # Softimage uses a shallow raised surface, rather than a white pill outline.
            rounded(x1,y1-scale,x2,y2,6*scale,(.48,.48,.48,1))
            rounded(x1,y1+scale,x2-scale,y2,6*scale,(.69,.69,.69,1))
            rounded(x1+scale,y1+2*scale,x2-2*scale,y2-scale,5*scale,color)
            # A restrained top highlight and lower/right shadow give the original bevel.
            rect(x1+7*scale,y2-2*scale,x2-7*scale,y2-scale,(.71,.71,.71,1))
            rect(x1+7*scale,y1+scale,x2-6*scale,y1+2*scale,(.54,.54,.54,1))
        font=FONT_BOLD
        blf.size(font,12*scale)
        enabled=toolbar_enabled(context,kind,path)
        blf.color(font,*((.08,.08,.08,1) if enabled else (.48,.48,.48,1)))
        text=label;text_width=blf.dimensions(font,text)[0]
        blf.position(font,x1+5*scale if section else (x1+x2-text_width)/2,y1+((y2-y1)-blf.dimensions(font,text)[1])/2,0);blf.draw(font,text)
        if kind=='menu':polygon([(x2-8*scale,y1+4*scale),(x2-3*scale,y1+4*scale),(x2-3*scale,y1+9*scale)],(.08,.08,.08,1) if enabled else (.48,.48,.48,1))
    draw_workflow_popup(context,rect)

def draw_workflow_header():
    context=bpy.context
    if (context.screen.get('openxsi_floating_menu') or context.screen.get('openxsi_sphere_window') or context.screen.get('openxsi_text_window') or context.screen.get('openxsi_primitive_window') or context.screen.get('openxsi_lattice_window') or context.screen.get('openxsi_material_window') or (context.screen.get('openxsi_userdata_window') or context.screen.get('openxsi_texture_window'))):return
    if not layout_state.is_toolbar(context.area):
        draw_viewport_header_details(context);return
    region=context.region;scale=context.preferences.system.ui_scale;rect,rounded,polygon=gpu_shapes()
    rect(0,0,region.width,region.height,strip_background(context))
    if left_layouts.mode(context)!='STANDARD':
        blf.size(FONT_BOLD,12*scale);blf.color(FONT_BOLD,0,0,0,1)
        blf.position(FONT_BOLD,5*scale,7*scale,0);blf.draw(FONT_BOLD,left_layouts.TITLES[left_layouts.MODES.index(left_layouts.mode(context))]);return
    x1=3*scale;x2=region.width-3*scale;y1=2*scale;y2=region.height-2*scale
    rect(x1,y1,x2,y2,(.30,.30,.30,1));rect(x1+1,y1+1,x2-1,y2-1,SELECTOR_COLORS[workflow(context)])
    rect(x1+1,y2-2,x2-1,y2-1,(.86,.86,.86,1))
    blf.size(FONT_BOLD,13*scale);blf.color(FONT_BOLD,.015,.015,.015,1)
    blf.position(FONT_BOLD,x1+4*scale,(region.height-13*scale)/2+2*scale,0);blf.draw(FONT_BOLD,workflow(context))
    cx=x2-9*scale;cy=region.height/2
    polygon([(cx-4*scale,cy+3*scale),(cx+4*scale,cy+3*scale),(cx,cy-3*scale)],(.06,.06,.06,1))


def ellipsize(title,width,measure):
    if measure(title)<=width:return title
    for count in range(len(title)-1,0,-1):
        candidate=title[:count]+'\u2026'
        if measure(candidate)<=width:return candidate
    return '\u2026'

def draw_viewport_header_details(c):
    # Match the fixed-width native header targets; the native buttons still handle input/tooltips.
    if c.area.type!='VIEW_3D':return
    scale=c.preferences.system.ui_scale;region=c.region
    draw_viewport_outline(c)
    rect,rounded,polygon=gpu_shapes();cy=region.height/2
    import math
    cx=18*scale;radius=8*scale
    polygon([(cx+radius*math.cos(i*math.tau/32),cy+radius*math.sin(i*math.tau/32)) for i in range(32)],(.16,.16,.16,1))
    polygon([(cx+(radius-scale)*math.cos(i*math.tau/32),cy+(radius-scale)*math.sin(i*math.tau/32)) for i in range(32)],(.70,.70,.70,1))
    letter=viewport_letter(c);blf.size(FONT_BOLD,11*scale);tw,th=blf.dimensions(FONT_BOLD,letter)
    blf.color(FONT_BOLD,.04,.04,.04,1);blf.position(FONT_BOLD,cx-tw/2,cy-th/2,0);blf.draw(FONT_BOLD,letter)
    x1=30*scale;x2=150*scale;y1=cy-9*scale;y2=cy+9*scale
    rounded(x1,y1,x2,y2,2*scale,(.38,.35,.39,1))
    rounded(x1+scale,y1+scale,x2-scale,y2-scale,scale,VIEW_HEADER_COLORS[workflow(c)])
    rect(x1+2*scale,y2-2*scale,x2-2*scale,y2-scale,(.82,.78,.84,1))
    title=orientation(c);blf.size(FONT_BOLD,12*scale)
    title=ellipsize(title,x2-x1-23*scale,lambda value:blf.dimensions(FONT_BOLD,value)[0])
    tw,th=blf.dimensions(FONT_BOLD,title);blf.color(FONT_BOLD,0,0,0,1)
    blf.position(FONT_BOLD,(x1+x2-tw)/2-4*scale,cy-th/2,0);blf.draw(FONT_BOLD,title)
    polygon([(x2-11*scale,cy+3*scale),(x2-3*scale,cy+3*scale),(x2-7*scale,cy-3*scale)],(.08,.08,.08,1))
    # Four shallow, slanted recesses, with a small inset mark when a view is stored.
    rect(150*scale,cy-10*scale,215*scale,cy+10*scale,strip_background(c))
    for i in range(4):
        left=(151+i*16.2)*scale;right=left+14*scale;bottom=cy-5*scale;top=cy+5*scale
        polygon([(left,bottom),(right-2*scale,bottom),(right,top),(left+2*scale,top)],(.83,.83,.83,1))
        polygon([(left,bottom+scale),(right-3*scale,bottom+scale),(right-scale,top),(left+scale,top)],(.39,.39,.39,1))
        polygon([(left+2*scale,bottom+2*scale),(right-3*scale,bottom+2*scale),(right-2*scale,top-scale),(left+3*scale,top-scale)],(.95,.43,.08,1) if (c.space_data.as_pointer(),i) in VIEW_BOOKMARKS else (.62,.62,.62,1))


class OPENXSI_OT_workflow(bpy.types.Operator):
    bl_idname='openxsi.workflow';bl_label='Change workflow'
    name:bpy.props.EnumProperty(items=[(s,s,'') for s in WORKFLOWS])
    @classmethod
    def poll(cls,c):
        # Blender text fields consume typing before these keymaps. Text-oriented
        # editors additionally retain their numeric input and editor shortcuts.
        return bool(c.scene and c.screen and hasattr(c.scene,'openxsi_workflow') and
                    (not c.area or c.area.type not in {'CONSOLE','TEXT_EDITOR','FILE_BROWSER'}))
    def execute(self,context):
        return set_workflow(context,self.name)

class OPENXSI_OT_choose_render_pass(bpy.types.Operator):
    bl_idname='openxsi.choose_render_pass';bl_label='Choose Render Pass'
    bl_description='Choose the current render pass'
    name:bpy.props.StringProperty()
    def execute(self,c):
        layer=c.scene.view_layers.get(self.name)
        if layer is None or not c.window:return {'CANCELLED'}
        try:__import__('pass_manager').activate(c,layer.name)
        except ValueError as e:self.report({'ERROR'},str(e));return {'CANCELLED'}
        refresh(c);return {'FINISHED'}

class OPENXSI_MT_render_pass(bpy.types.Menu):
    bl_label='Render Pass'
    def draw(self,c):
        for layer in c.scene.view_layers:
            self.layout.operator('openxsi.choose_render_pass',text=layer.name,
                icon='RADIOBUT_ON' if layer==c.view_layer else 'RADIOBUT_OFF').name=layer.name
        self.layout.separator();self.layout.operator('openxsi.pass_settings',text='Edit Current Pass...');self.layout.operator('openxsi.pass_new',text='Duplicate Current Pass...')


def selector_rows(width,height,scale):
    rowh=22*scale;top=height-2*scale
    return [(name,(4*scale,top-(i+1)*rowh,width-4*scale,top-i*rowh)) for i,name in enumerate(WORKFLOWS)]

def draw_workflow_popup(context,rect):
    state=WORKFLOW_POPUP
    if not state or state['area']!=context.area.as_pointer():return
    scale=context.preferences.system.ui_scale
    for name,(x1,y1,x2,y2) in selector_rows(context.region.width,context.region.height,scale):
        color=SELECTOR_COLORS[name]
        rect(x1-1,y1-1,x2+1,y2+1,(.12,.12,.12,1))
        rect(x1,y1,x2,y2,color)
        if state['hover']==name or workflow(context)==name:
            rect(x1+1,y1+1,x2-1,y2-1,(.12,.12,.12,1));rect(x1+2,y1+2,x2-2,y2-2,color)
        blf.size(FONT,12*scale);blf.color(FONT,.04,.04,.04,1)
        blf.position(FONT,x1+5*scale,y1+5*scale,0);blf.draw(FONT,name)
        shortcut=WORKFLOW_KEYS[name];tw=blf.dimensions(FONT,shortcut)[0]
        blf.position(FONT,x2-tw-5*scale,y1+5*scale,0);blf.draw(FONT,shortcut)

class OPENXSI_OT_workflow_popup(bpy.types.Operator):
    bl_idname='openxsi.workflow_popup';bl_label='Choose Workflow'
    bl_description='Choose Model, Animate, Render, ICE, Simulate or Hair'
    @classmethod
    def poll(cls,c):return bool(c.area and layout_state.is_toolbar(c.area))
    def invoke(self,c,event):
        global WORKFLOW_POPUP
        self.area=c.area;self.region=next(r for r in c.area.regions if r.type=='WINDOW');self.pressed=False
        WORKFLOW_POPUP={'area':c.area.as_pointer(),'hover':workflow(c)}
        c.window_manager.modal_handler_add(self);c.area.tag_redraw();return {'RUNNING_MODAL'}
    def close(self,c,name=None):
        global WORKFLOW_POPUP
        WORKFLOW_POPUP=None
        if name:return set_workflow(c,name)
        refresh(c);return {'FINISHED'} if name else {'CANCELLED'}
    def cancel(self,c):self.close(c)
    def modal(self,c,event):
        global WORKFLOW_POPUP
        if not WORKFLOW_POPUP:return {'CANCELLED'}
        if event.type=='WINDOW_DEACTIVATE':return self.close(c)
        x=event.mouse_x-self.region.x;y=event.mouse_y-self.region.y
        hit=next((name for name,(x1,y1,x2,y2) in selector_rows(self.region.width,self.region.height,c.preferences.system.ui_scale) if x1<=x<=x2 and y1<=y<=y2),None)
        if event.type=='MOUSEMOVE' and hit:WORKFLOW_POPUP['hover']=hit;self.area.tag_redraw()
        if event.type in {'WHEELUPMOUSE','WHEELDOWNMOUSE'}:
            i=WORKFLOWS.index(WORKFLOW_POPUP['hover']);WORKFLOW_POPUP['hover']=WORKFLOWS[(i+(1 if event.type=='WHEELDOWNMOUSE' else -1))%len(WORKFLOWS)];self.area.tag_redraw();return {'RUNNING_MODAL'}
        if event.type in {'ESC','RIGHTMOUSE'} and event.value=='PRESS':return self.close(c)
        if event.type=='LEFTMOUSE':
            if event.value=='PRESS':
                if hit is None:return self.close(c)
                self.pressed=True
            elif event.value=='RELEASE' and self.pressed:return self.close(c,hit)
        if event.value=='PRESS':
            if event.type in {'HOME','END'}:
                WORKFLOW_POPUP['hover']=WORKFLOWS[0 if event.type=='HOME' else -1];self.area.tag_redraw();return {'RUNNING_MODAL'}
            letter=getattr(event,'unicode','').casefold()
            if letter and not (event.ctrl or event.alt or event.oskey):
                match=next((name for name in WORKFLOWS if name.casefold().startswith(letter)),None)
                if match:WORKFLOW_POPUP['hover']=match;self.area.tag_redraw();return {'RUNNING_MODAL'}
            chosen=shortcut_workflow(event)
            if chosen:return self.close(c,chosen)
            if event.type in {'RET','NUMPAD_ENTER'}:return self.close(c,WORKFLOW_POPUP['hover'])
            if event.type in {'UP_ARROW','DOWN_ARROW'}:
                names=WORKFLOWS;i=names.index(WORKFLOW_POPUP['hover']) if WORKFLOW_POPUP['hover'] in names else 0
                WORKFLOW_POPUP['hover']=names[(i+(1 if event.type=='DOWN_ARROW' else -1))%len(names)];self.area.tag_redraw()
        return {'RUNNING_MODAL'}

class OPENXSI_MT_workflow(bpy.types.Menu):
    bl_label='Workflow'
    def draw(self,context):
        for name in WORKFLOWS:
            self.layout.operator('openxsi.workflow',text=name,icon='RADIOBUT_ON' if workflow(context)==name else 'RADIOBUT_OFF').name=name

class OPENXSI_OT_strip(bpy.types.Operator):
    bl_idname='openxsi.workflow_strip';bl_label='OpenXSI workflow toolbar'
    @classmethod
    def poll(cls,context):return layout_state.is_toolbar(context.area)
    def invoke(self,context,event):
        global LAST_VIEW
        hovered=context.area
        if left_layouts.mode(context)!='STANDARD':return left_layouts.click(context,event)
        if event.type in {'WHEELUPMOUSE','WHEELDOWNMOUSE'}:
            ptr=hovered.spaces.active.as_pointer()
            with context.temp_override(area=hovered):
                rows=toolbar_rows(context,hovered.width,hovered.height)
            content=sum(18 if r[0]=='section' else 29 for r in rows)*context.preferences.system.ui_scale+5
            limit=max(0,content-hovered.height)
            SCROLL[ptr]=min(limit,max(0,SCROLL.get(ptr,0)+(45 if event.type=='WHEELDOWNMOUSE' else -45)))
            hovered.tag_redraw();return {'FINISHED'}
        if event.type=='LEFTMOUSE' and event.value=='RELEASE':
            region=next(r for r in hovered.regions if r.type=='WINDOW')
            with context.temp_override(area=hovered,region=region):
                rows=toolbar_rows(context,region.width,region.height)
            hit=next((r for r in rows if r[3][0]<=event.mouse_x-region.x<=r[3][2] and r[3][1]<=event.mouse_y-region.y<=r[3][3]),None)
            if hit and hit[0]!='section':
                if not toolbar_enabled(context,hit[0],hit[2]):return {'CANCELLED'}
                if hit[0]=='pass':return bpy.ops.wm.call_menu(name='OPENXSI_MT_render_pass')
                views=layout_state.views(context.screen)
                target=next((a for a in views if a.spaces.active.as_pointer()==LAST_VIEW),None)
                if not target and views:target=max(views,key=lambda a:(a.y,a.x))
                if target:
                    if hit[0]=='command':
                        if hit[2] in menu_system.COMMANDS:return bpy.ops.openxsi.toolbar_command('INVOKE_DEFAULT',path=hit[2])
                        self.report({'INFO'},'This Softimage command is not yet available');return {'FINISHED'}
                    key='Model/Get/Primitive' if hit[2]=='$primitive' else ('Model' if hit[2]=='$root' else hit[2])
                    bpy.ops.openxsi.left_menu('INVOKE_DEFAULT',key=key,
                        anchor_x=hovered.x+hovered.width,anchor_y=region.y+hit[3][3]+3*context.preferences.system.ui_scale)
            return {'FINISHED'}
        if event.type in {'MIDDLEMOUSE','RIGHTMOUSE','LEFTMOUSE','O','Z','V','C','X','F','T'}:return {'FINISHED'}
        return {'FINISHED'}

class OPENXSI_OT_track_view(bpy.types.Operator):
    bl_idname='openxsi.track_view';bl_label='Remember modeling viewport'
    @classmethod
    def poll(cls,context):return context.area and context.area.type=='VIEW_3D' and not layout_state.is_toolbar(context.area)
    def invoke(self,context,event):
        global LAST_VIEW
        LAST_VIEW=context.space_data.as_pointer()
        if __import__('support_pick').click(context,event):return {'FINISHED'}
        return {'PASS_THROUGH'}

def target_view(context):
    candidates=layout_state.views(context.screen)
    return next((a for a in candidates if a.spaces.active.as_pointer()==LAST_VIEW),None) or (max(candidates,key=lambda a:(a.y,a.x)) if candidates else None)

class OPENXSI_OT_toolbar_command(bpy.types.Operator):
    bl_idname='openxsi.toolbar_command';bl_label='OpenXSI command'
    path:bpy.props.StringProperty()
    @classmethod
    def description(cls,context,properties):return menu_system.NOTES.get(properties.path,'Run this command in the active OpenXSI viewport' if properties.path in menu_system.COMMANDS else 'This Softimage command is not yet available in OpenXSI')
    def invoke(self,context,event):
        if self.path not in menu_system.COMMANDS:
            self.report({'WARNING'},'This command is not available');return {'CANCELLED'}
        target=target_view(context)
        if not target:return {'CANCELLED'}
        op,properties=menu_system.COMMANDS[self.path]
        namespace,name=op.split('.')
        api=getattr(getattr(bpy.ops,namespace),name)
        # Run the original operator after this dispatch has left Blender's operator stack.
        # This preserves its own Undo step, modal lifetime and file-dialog behavior.
        window=context.window;space_pointer=target.spaces.active.as_pointer();command_path=str(self.path)
        def run():
            target=next((a for a in layout_state.views(window.screen) if a.spaces.active.as_pointer()==space_pointer),None)
            if target:
                with bpy.context.temp_override(window=window,area=target,region=next(r for r in target.regions if r.type=='WINDOW')):
                    if menu_system.allowed(command_path,bpy.context) and api.poll():
                        if op in {'transform.translate','transform.rotate','transform.resize'}:
                            tool={'transform.translate':'TRANSLATE','transform.rotate':'ROTATE','transform.resize':'SCALE'}[op]
                            __import__('coordinates').invoke_transform(bpy.context,tool,__import__('transform_panel').axes(bpy.context.scene,tool))
                        elif op in {'view3d.select_box','view3d.select_lasso','view3d.select_circle'} and __import__('front_selection').active(bpy.context):
                            bpy.ops.openxsi.front_face_gesture('INVOKE_REGION_WIN',True,wait=True,shape={'view3d.select_box':'BOX','view3d.select_lasso':'LASSO','view3d.select_circle':'CIRCLE'}[op])
                        else:api('INVOKE_REGION_WIN',True,**properties)
            return None
        bpy.app.timers.register(run,first_interval=.01)
        return {'FINISHED'}

class OPENXSI_OT_view(bpy.types.Operator):
    bl_idname='openxsi.view';bl_label='Viewport orientation'
    axis:bpy.props.EnumProperty(items=[(s,s.title(),'') for s in ['TOP','BOTTOM','FRONT','BACK','LEFT','RIGHT','CAMERA','PERSP']])
    def execute(self,context):
        if context.area.type!='VIEW_3D':
            bpy.ops.openxsi.display(display='VIEW_3D')
            with context.temp_override(area=context.area,region=next(r for r in context.area.regions if r.type=='WINDOW')):
                return bpy.ops.openxsi.view(axis=self.axis)
        import xsi_explorer
        explorer=xsi_explorer.state(context.area)
        if explorer:xsi_explorer.restore(context,explorer)
        if self.axis=='CAMERA':
            if not layout_state.camera_view(context):
                self.report({'WARNING'},'Choose a scene camera in Camera Settings first')
                return {'CANCELLED'}
        elif self.axis=='PERSP':context.space_data.region_3d.view_perspective='PERSP'
        else:bpy.ops.view3d.view_axis(type=self.axis,align_active=False)
        return {'FINISHED'}

class OPENXSI_OT_choose_camera(bpy.types.Operator):
    bl_idname='openxsi.choose_camera';bl_label='Look Through Camera'
    camera_name:bpy.props.StringProperty()
    def execute(self,context):
        if context.area.type!='VIEW_3D':
            bpy.ops.openxsi.display(display='VIEW_3D')
            with context.temp_override(area=context.area,region=next(r for r in context.area.regions if r.type=='WINDOW')):
                return bpy.ops.openxsi.choose_camera(camera_name=self.camera_name)
        import xsi_explorer
        explorer=xsi_explorer.state(context.area)
        if explorer:xsi_explorer.restore(context,explorer)
        camera=context.scene.objects.get(self.camera_name)
        if camera is None or camera.type!='CAMERA':return {'CANCELLED'}
        layout_state.camera_view(context,camera)
        import navigation_widget
        navigation_widget.remember_home(context.area)
        return {'FINISHED'}

class OPENXSI_MT_cameras(bpy.types.Menu):
    bl_label='Cameras'
    def draw(self,context):
        for camera in sorted((o for o in context.scene.objects if o.type=='CAMERA'),key=lambda o:o.name):
            self.layout.operator('openxsi.choose_camera',text=camera.name,icon='CAMERA_DATA').camera_name=camera.name

def pending(layout,label):
    row=layout.row();row.enabled=False;row.label(text=label+' [pending]')

class OPENXSI_MT_stereo_cameras(bpy.types.Menu):
    bl_label='Stereo Cameras'
    def draw(self,context):
        pending(self.layout,'Stereo viewport camera selection')

class OPENXSI_MT_spot_lights(bpy.types.Menu):
    bl_label='Spot Lights'
    def draw(self,context):
        lights=[o for o in context.scene.objects if o.type=='LIGHT' and o.data.type=='SPOT']
        for light in lights:pending(self.layout,light.name+' (look through light)')
        if not lights:self.layout.label(text='No spot lights in scene')

class OPENXSI_MT_custom_displays(bpy.types.Menu):
    bl_label='Custom Displays'
    def draw(self,context):
        self.layout.menu_contents('OPENXSI_MT_displays')
        self.layout.separator();pending(self.layout,'XSI custom display host')

class OPENXSI_MT_view(bpy.types.Menu):
    bl_label='Viewport Contents'
    def draw(self,context):
        layout=self.layout
        layout.menu('OPENXSI_MT_cameras',text='Cameras')
        layout.menu('OPENXSI_MT_stereo_cameras',text='Stereo Cameras')
        layout.menu('OPENXSI_MT_spot_lights',text='Spot Lights')
        layout.separator();layout.menu('OPENXSI_MT_custom_displays',text='Custom Displays')
        layout.separator()
        for axis,label in [('CAMERA','Camera'),('PERSP','User'),('TOP','Top'),('FRONT','Front'),('RIGHT','Right'),('LEFT','Left'),('BACK','Back'),('BOTTOM','Bottom')]:
            layout.operator('openxsi.view',text=label).axis=axis
        layout.separator()
        import right_panel
        for key,label in right_panel.DISPLAY_TYPES:
            if key!='VIEW_3D':layout.operator('openxsi.display',text=label).display=key
        layout.separator()
        self.layout.operator('openxsi.xsi_explorer',text='XSI Explorer')
        for label in ['Sequencer Camera','Schematic','Object View','Lip Sync','Shape Manager','Texture Layer Editor','Weight Editor','Netview','Fx Viewer','Fx Operator Selector']:
            pending(layout,label)
        if context.area.type=='VIEW_3D':
            layout.separator();layout.popover(panel='OPENXSI_PT_camera_popup',text='Camera Settings...')
            layout.operator('openxsi.frame',text='Frame Selection    F')

class OPENXSI_PT_camera_popup(bpy.types.Panel):
    bl_label='Camera Settings'
    bl_space_type='VIEW_3D';bl_region_type='HEADER'
    def draw(self,context):
        layout=self.layout
        layout.prop(context.scene,'camera',text='Render Camera')
        camera=layout_state.view_camera(context)
        if camera:
            layout.label(text='Viewport Camera: '+camera.name)
            data=camera.data
            layout.prop(data,'type',text='Projection')
            if data.type=='PERSP':
                layout.prop(data,'lens',text='Focal Length (mm)')
                layout.prop(data,'sensor_fit',text='Sensor Fit')
                layout.prop(data,'sensor_width',text='Sensor Width (mm)')
                layout.prop(data,'sensor_height',text='Sensor Height (mm)')
                layout.label(text='Field of view follows lens, sensor and output aspect')
            elif data.type=='ORTHO':layout.prop(data,'ortho_scale',text='Orthographic Scale')
            else:layout.label(text='Panoramic projection is available in rendered output')
            layout.prop(data,'shift_x',text='Shift X');layout.prop(data,'shift_y',text='Shift Y')
            layout.prop(data,'clip_start',text='Clip Start');layout.prop(data,'clip_end',text='Clip End')
            layout.prop(context.scene.render,'resolution_x',text='Output Width')
            layout.prop(context.scene.render,'resolution_y',text='Output Height')
            layout.operator('openxsi.view',text='Look Through Viewport Camera').axis='CAMERA'

class OPENXSI_PT_transform_popup(bpy.types.Panel):
    bl_label='Selection and Transform'
    bl_space_type='VIEW_3D';bl_region_type='HEADER'
    def draw(self,context):
        from openxsi_blender import OPENXSI_PT_controls
        OPENXSI_PT_controls.draw(self,context)

class OPENXSI_PT_modeling_popup(bpy.types.Panel):
    bl_label='Modeling Operators'
    bl_space_type='VIEW_3D';bl_region_type='HEADER'
    @classmethod
    def poll(cls,context):
        import modeling_tools
        return modeling_tools.active_mesh(context)
    def draw(self,context):
        from modeling_tools import OPENXSI_PT_modeling_operators
        OPENXSI_PT_modeling_operators.draw(self,context)

class OPENXSI_MT_navigation_help(bpy.types.Menu):
    bl_label='Navigation Help'
    def draw(self,context):
        for text in ['Upper-right corner: navigation cube','Hold O + left-drag: orbit','Hold Z + left-drag: pan','Mouse wheel: zoom','F: frame selection','V: translate  |  C: rotate  |  X: scale','T: point selection','Hold Space + click: select objects','Ctrl+Z: undo  |  Ctrl+Shift+Z: redo','Ctrl+Space: maximize / restore']:
            self.layout.label(text=text)
        self.layout.separator();self.layout.label(text='Blender tools behind XSI-inspired controls')

class OPENXSI_PT_display_options(bpy.types.Panel):
    bl_label='Display Options';bl_space_type='VIEW_3D';bl_region_type='HEADER'
    def draw(self,context):
        layout=self.layout;space=context.space_data
        for prop,label in [('show_floor','Floor Grid'),('show_ortho_grid','Orthographic Grid'),('show_axis_x','X Axis'),('show_axis_z','Y Axis'),('show_axis_y','Z Axis'),('show_extras','Cameras / Lights / Extras'),('show_relationship_lines','Relationships'),('show_stats','Statistics')]:
            layout.prop(space.overlay,prop,text=label)
        layout.prop(space.shading,'show_backface_culling',text='Backface Culling')

class OPENXSI_MT_lighting(bpy.types.Menu):
    bl_label='Viewport Lighting'
    def draw(self,context):
        for value,label in [('STUDIO','Studio / Headlight Equivalent'),('MATCAP','MatCap'),('FLAT','Constant / Flat')]:
            op=self.layout.operator('wm.context_set_enum',text=label)
            op.data_path='space_data.shading.light';op.value=value

class OPENXSI_MT_view_display(bpy.types.Menu):
    bl_label='Viewport Display'
    def draw(self,context):
        for label in ['Override Object Properties','Fast Manipulation','Fast Playback','Mixer Ghosting','Animation Ghosting','Skeleton / IK / FK Ghosting','Construction Mode Display']:
            pending(self.layout,label)
        self.layout.separator()
        self.layout.menu('OPENXSI_MT_lighting',text='Headlight / Lighting')
        self.layout.prop(context.space_data.overlay,'show_wireframes',text='Wireframe on Shaded')
        prop='show_xray_wireframe' if context.space_data.shading.type=='WIREFRAME' else 'show_xray'
        self.layout.prop(context.space_data.shading,prop,text='XRay')
        self.layout.separator()
        for shade,label in [('WIREFRAME','Wireframe'),('SOLID','Shaded'),('TEXTURED','Textured'),('MATERIAL','Material Preview'),('RENDERED','High Quality')]:
            op=self.layout.operator('openxsi.viewport_shading',text=label,icon='RADIOBUT_ON' if context.space_data.shading.type==shade else 'RADIOBUT_OFF')
            op.shade=shade
        for label in ['Bounding Box (per viewport)','Depth Cue','Hidden Line Removal','Textured Decal','Realtime Shaders (XSI)']:pending(self.layout,label)
        self.layout.popover(panel='OPENXSI_PT_display_options',text='Display Options...')
        self.layout.separator();self.layout.popover(panel='OPENXSI_PT_camera_popup',text='Camera Settings...')
        self.layout.prop(context.space_data.overlay,'show_floor',text='Grid')
        self.layout.popover(panel='OPENXSI_PT_rotoscope_popup',text='Rotoscope Optionsâ€¦')
        self.layout.separator()
        self.layout.popover(panel='OPENXSI_PT_transform_popup',text='Selection and Transformâ€¦')
        row=self.layout.row()
        import modeling_tools
        row.enabled=bool(modeling_tools.active_mesh(context))
        row.popover(panel='OPENXSI_PT_modeling_popup',text='Modeling Operatorsâ€¦')
        self.layout.separator()
        self.layout.operator('openxsi.frame',text='Frame Selection    F')
        self.layout.operator('screen.screen_full_area',text='Maximize / Restore')
        self.layout.menu('OPENXSI_MT_navigation_help',text='Navigation Help')

class OPENXSI_MT_native(bpy.types.Menu):
    bl_label='Blender Tools'
    def draw(self,context):
        self.layout.menu('TOPBAR_MT_file',text='Blender File')
        self.layout.menu('TOPBAR_MT_edit',text='Blender Edit')
        self.layout.menu('TOPBAR_MT_render',text='Blender Render')
        self.layout.operator('screen.userpref_show',text='Blender Preferences')
        self.layout.operator('wm.search_menu',text='Search Blender Commands')

class OPENXSI_MT_window(bpy.types.Menu):
    bl_label='Window'
    def draw(self,context):
        menu_system.draw_reference(self.layout,context,'Window')
        self.layout.separator()
        self.layout.menu('OPENXSI_MT_native',text='Blender Tools')

def orientation(context):
    import xsi_explorer
    if xsi_explorer.state(context.area):return 'XSI Explorer'
    rv=context.space_data.region_3d
    if rv.view_perspective=='CAMERA':
        camera=layout_state.view_camera(context)
        return camera.name if camera else 'Camera'
    if rv.view_perspective=='PERSP':return 'User Perspective'
    from mathutils import Vector
    direction=rv.view_rotation @ Vector((0,0,1))
    axes=[('Right',(1,0,0)),('Left',(-1,0,0)),('Front',(0,-1,0)),('Back',(0,1,0)),('Top',(0,0,1)),('Bottom',(0,0,-1))]
    name,vec=max(axes,key=lambda p:direction.dot(Vector(p[1])))
    return name if direction.dot(Vector(vec))>.999 else 'User Ortho'


VIEW_BOOKMARKS={}
class OPENXSI_OT_view_bookmark(bpy.types.Operator):
    bl_idname='openxsi.view_bookmark';bl_label='Viewport Memory'
    bl_description='Left-click: recall. Middle-click: save (orange). Right-click: clear. Session only'
    slot:bpy.props.IntProperty(default=0,min=0,max=3)
    store:bpy.props.BoolProperty(default=False,options={'HIDDEN'})
    def invoke(self,c,event):return self.apply(c,False)
    def execute(self,c):return self.apply(c,self.store)
    def apply(self,c,store):
        rv=c.space_data.region_3d;key=(c.space_data.as_pointer(),self.slot)
        if not store and key not in VIEW_BOOKMARKS:return {'FINISHED'}
        if store:
            VIEW_BOOKMARKS[key]=(rv.view_location.copy(),rv.view_rotation.copy(),rv.view_distance,rv.view_perspective,c.space_data.camera,rv.view_camera_zoom,rv.view_camera_offset[:])
            self.report({'INFO'},'View memory '+str(self.slot+1)+' stored (this session)')
        else:
            loc,rot,dist,persp,cam,zoom,offset=VIEW_BOOKMARKS[key]
            try:
                if cam:cam.name
            except ReferenceError:
                self.report({'WARNING'},'Stored camera no longer exists');return {'CANCELLED'}
            rv.view_location=loc;rv.view_rotation=rot;rv.view_distance=dist
            c.space_data.camera=cam;rv.view_perspective=persp;rv.view_camera_zoom=zoom;rv.view_camera_offset=offset
        c.area.tag_redraw();return {'FINISHED'}


class OPENXSI_OT_memory_mouse(bpy.types.Operator):
    bl_idname='openxsi.memory_mouse';bl_label='Viewport Memory Mouse Control'
    @classmethod
    def poll(cls,c):return bool(c.area and c.area.type=='VIEW_3D' and c.region and c.region.type=='HEADER' and not layout_state.is_toolbar(c.area))
    def invoke(self,c,event):
        button=event.type;scale=c.preferences.system.ui_scale
        x=event.mouse_region_x;y=event.mouse_region_y
        if not (150*scale<=x<215*scale and abs(y-c.region.height/2)<=10*scale):return {'PASS_THROUGH'}
        slot=min(3,int((x/scale-150)/16.2));key=(c.space_data.as_pointer(),slot)
        if button=='RIGHTMOUSE':VIEW_BOOKMARKS.pop(key,None)
        elif button=='MIDDLEMOUSE':
            rv=c.space_data.region_3d
            VIEW_BOOKMARKS[key]=(rv.view_location.copy(),rv.view_rotation.copy(),rv.view_distance,rv.view_perspective,c.space_data.camera,rv.view_camera_zoom,rv.view_camera_offset[:])
        else:return bpy.ops.openxsi.view_bookmark('EXEC_DEFAULT',slot=slot)
        c.area.tag_redraw();return {'FINISHED'}

class OPENXSI_MT_view_camera_controls(bpy.types.Menu):
    bl_label='Camera / View Controls'
    def draw(self,c):
        viewport_menu.draw_camera_menu(self.layout,c)

class OPENXSI_MT_view_visibility(bpy.types.Menu):
    bl_label='Viewport Visibility'
    def draw(self,c):
        s=c.space_data
        self.layout.prop(s.overlay,'show_overlays',text='Overlays')
        for prop,label in [('show_extras','Cameras / Lights'),('show_relationship_lines','Relationships'),('show_floor','Floor Grid'),('show_ortho_grid','Orthographic Grid')]:self.layout.prop(s.overlay,prop,text=label)
        self.layout.separator()
        for prop,label in [('show_object_viewport_mesh','Polygon Meshes'),('show_object_viewport_curve','Curves'),('show_object_viewport_surface','Surfaces'),('show_object_viewport_armature','Skeletons'),('show_object_viewport_camera','Cameras'),('show_object_viewport_light','Lights')]:
            if hasattr(s,prop):self.layout.prop(s,prop,text=label)
        self.layout.popover(panel='OPENXSI_PT_display_options',text='Display Options...')

def viewport_letter(c):
    import xsi_explorer
    explorer=xsi_explorer.state(c.area)
    if explorer:return explorer.letter
    import openxsi_blender
    label=openxsi_blender.LABELS.get(c.area.as_pointer(),'')
    if isinstance(label,str) and label and label[0] in 'ABCD':return label[0]
    return {'Top':'A','Front':'C','Right':'D'}.get(orientation(c),'B')


def header(self,context):
    if layout_state.is_toolbar(context.area):
        if left_layouts.mode(context)!='STANDARD':
            self.layout.label(text=left_layouts.TITLES[left_layouts.MODES.index(left_layouts.mode(context))]);return
        row=self.layout.row(align=True)
        row.ui_units_x=context.region.width/(20*context.preferences.system.ui_scale)
        row.operator('openxsi.workflow_popup',text='Workflow Selector')
        return
    layout=self.layout
    row=layout.row(align=True)
    row.label(text='   ')
    selector=row.row(align=True);selector.ui_units_x=6
    selector.menu('OPENXSI_MT_view',text=orientation(context)+'  \u25be')
    memories=row.row(align=True);memories.scale_x=.9
    for i in range(4):
        saved=(context.space_data.as_pointer(),i) in VIEW_BOOKMARKS
        memories.operator('openxsi.view_bookmark',text='',icon='LAYER_ACTIVE' if saved else 'LAYER_USED',depress=saved).slot=i
    row.menu('OPENXSI_MT_view_tools_452',text='',icon='WINDOW')
    row.menu('OPENXSI_MT_view_camera_controls',text='',icon='CAMERA_DATA')
    row.menu('OPENXSI_MT_view_visibility',text='',icon='HIDE_OFF')
    axes=row.row(align=True);axes.scale_x=.65
    for axis,label in [('RIGHT','X'),('TOP','Y'),('FRONT','Z')]:axes.operator('openxsi.view',text=label,emboss=False).axis=axis
    layout.separator_spacer()
    layout.menu('OPENXSI_MT_view_display',text=__import__('texture_display').label(context.space_data))
    layout.operator('screen.screen_full_area',text='',icon='FULLSCREEN_EXIT' if context.screen.show_fullscreen else 'FULLSCREEN_ENTER')

def top_left(self,context):
    __import__('main_menu_bar').draw(self.layout,context)


def top_right(self,context):
    if context.window.width/(context.preferences.system.ui_scale or 1)>=1450:
        self.layout.label(text=(('Project: '+__import__('project_manager').ACTIVE_LABEL+'  |  ') if __import__('project_manager').ACTIVE_LABEL else '')+'Open XSI - Blender 0.483')

CLASSES=viewport_menu.CLASSES+[OPENXSI_OT_choose_render_pass,OPENXSI_MT_render_pass,OPENXSI_OT_memory_mouse,OPENXSI_OT_view_bookmark,OPENXSI_MT_view_camera_controls,OPENXSI_MT_view_visibility,OPENXSI_OT_workflow_popup,OPENXSI_PT_display_options,OPENXSI_MT_lighting,OPENXSI_MT_stereo_cameras,OPENXSI_MT_spot_lights,OPENXSI_MT_custom_displays,OPENXSI_MT_cameras,OPENXSI_OT_choose_camera,OPENXSI_PT_camera_popup,OPENXSI_PT_transform_popup,OPENXSI_PT_modeling_popup,OPENXSI_MT_navigation_help,OPENXSI_OT_workflow,OPENXSI_MT_workflow,OPENXSI_OT_strip,OPENXSI_OT_track_view,OPENXSI_OT_toolbar_command,OPENXSI_OT_view,OPENXSI_MT_view,OPENXSI_MT_view_display,OPENXSI_MT_native,OPENXSI_MT_window]

def start_strip():
    # Native keymaps dispatch one click at a time; no permanent modal tool can block Undo.
    return None

from bpy.app.handlers import persistent

def repair_after_load():
    import bottom_strip
    bottom_strip.configure()
    global FONT,FONT_BOLD
    if FONT_BOLD_PATH and FONT_BOLD_PATH!=FONT_PATH:
        try:blf.unload(FONT_BOLD_PATH)
        except RuntimeError:pass
        FONT_BOLD=blf.load(FONT_BOLD_PATH)
    if FONT_PATH:
        try:blf.unload(FONT_PATH)
        except RuntimeError:pass
        FONT=blf.load(FONT_PATH)
        if FONT_BOLD_PATH==FONT_PATH:FONT_BOLD=FONT
    import sys
    explorer=sys.modules.get('xsi_explorer')
    if explorer:explorer.FONT_READY=False
    for window in bpy.context.window_manager.windows:
        if not window.screen.get('openxsi_left_toolbar',False):continue
        for area in layout_state.views(window.screen):
            space=area.spaces.active
            space.show_region_toolbar=False;space.show_region_ui=False
            space.show_region_tool_header=False;space.show_gizmo_navigate=False
            space.overlay.show_text=False;area.tag_redraw()
        for area in window.screen.areas:area.tag_redraw()
    return None

@persistent
def scene_loaded(_):
    if not bpy.app.timers.is_registered(repair_after_load):bpy.app.timers.register(repair_after_load,first_interval=.3)


def apply_softimage_menu_theme():
    # Called only by our isolated launcher, never saved to Blender preferences.
    # Blender derives its Windows title-bar color from the top-bar header.
    top=bpy.context.preferences.themes[0].topbar.space
    header_text = ('header_text', 'header_text_hi') if hasattr(top, 'header_text') else ('text', 'text_hi')
    for prop,value in {'header':strip_background(bpy.context), **dict.fromkeys(header_text, (1,1,1))}.items():
        old=getattr(top,prop);THEME_BACKUP.setdefault(('__topbar__',prop),tuple(old));setattr(top,prop,value[:len(old)])
    interface=bpy.context.preferences.themes[0].user_interface
    for name in ['wcol_num','wcol_numslider','wcol_text']:
        widget=getattr(interface,name)
        for prop,value in {'inner':(.12,.12,.12,1),'text':(.96,.96,.96),'roundness':.65}.items():
            old=getattr(widget,prop);THEME_BACKUP.setdefault((name,prop),tuple(old) if hasattr(old,'__len__') else old)
            setattr(widget,prop,value[:len(old)] if hasattr(old,'__len__') else value)
    for name in ['wcol_tool','wcol_toggle','wcol_box']:
        widget=getattr(interface,name)
        settings={'roundness':.55,'show_shaded':True,'shadetop':22,'shadedown':-18}
        if name=='wcol_box':settings.update(inner=(.58,.58,.58,1),outline=(.38,.38,.38,1),roundness=.15)
        for prop,value in settings.items():
            old=getattr(widget,prop);THEME_BACKUP.setdefault((name,prop),tuple(old) if hasattr(old,'__len__') else old)
            setattr(widget,prop,value[:len(old)] if hasattr(old,'__len__') else value)
    style=bpy.context.preferences.ui_styles[0].widget
    THEME_BACKUP.setdefault(('__font__','points'),style.points);style.points=12
    for name in ['wcol_menu_back','wcol_menu_item','wcol_menu']:
        widget=getattr(interface,name)
        for prop,value in {'inner':(.64,.64,.64,1),'inner_sel':(.72,.78,.80,1),'text':(.06,.06,.06),'text_sel':(0,0,0),'outline':(.22,.22,.22,1)}.items():
            old=getattr(widget,prop);THEME_BACKUP.setdefault((name,prop),tuple(old));setattr(widget,prop,value[:len(old)])
    for name in ['wcol_menu_back','wcol_menu_item']:
        widget=getattr(interface,name)
        for prop,value in {'inner':(.87,.87,.87,1),'show_shaded':False,'text':(0,0,0),'roundness':0.0}.items():
            old=getattr(widget,prop);THEME_BACKUP.setdefault((name,prop),tuple(old) if hasattr(old,'__len__') else old)
            setattr(widget,prop,value[:len(old)] if hasattr(old,'__len__') else value)
    widget=interface.wcol_menu_item
    THEME_BACKUP.setdefault(('wcol_menu_item','outline'),tuple(widget.outline))
    widget.outline=(.87,.87,.87,0)


def restore_menu_theme():
    interface=bpy.context.preferences.themes[0].user_interface
    for (name,prop),value in THEME_BACKUP.items():
        target=bpy.context.preferences.ui_styles[0].widget if name=='__font__' else (bpy.context.preferences.themes[0].topbar.space if name=='__topbar__' else getattr(interface,name))
        setattr(target,prop,value)
    THEME_BACKUP.clear()

def register():
    global DRAW_HANDLE,HEADER_HANDLE,FONT,FONT_PATH,FONT_BOLD,FONT_BOLD_PATH
    font_path=Path('C:/Windows/Fonts/tahoma.ttf')
    if not font_path.exists():font_path=Path(bpy.utils.system_resource('DATAFILES',path='fonts/Inter.woff2'))
    FONT_PATH=str(font_path)
    FONT=blf.load(FONT_PATH)
    bold_path=Path('C:/Windows/Fonts/tahomabd.ttf')
    FONT_BOLD_PATH=str(bold_path) if bold_path.exists() else FONT_PATH
    FONT_BOLD=blf.load(FONT_BOLD_PATH)
    import window_chrome
    window_chrome.register()
    left_layouts.register()
    for cls in CLASSES:bpy.utils.register_class(cls)
    bpy.types.Scene.openxsi_workflow=bpy.props.EnumProperty(name='Workflow',items=[(s,s,'') for s in WORKFLOWS],default='Model',update=lambda s,c:refresh(c))
    bpy.app.handlers.load_post.append(scene_loaded)
    from bl_ui.space_topbar import TOPBAR_HT_upper_bar
    from bl_ui.space_view3d import VIEW3D_HT_header
    for cls,name,replacement in [(TOPBAR_HT_upper_bar,'draw_left',top_left),(TOPBAR_HT_upper_bar,'draw_right',top_right),(VIEW3D_HT_header,'draw',header)]:
        ORIGINALS[(cls,name)]=getattr(cls,name);setattr(cls,name,replacement)
    if not bpy.app.background:
        DRAW_HANDLE=bpy.types.SpaceView3D.draw_handler_add(draw_strip,(),'WINDOW','POST_PIXEL')
        HEADER_HANDLE=bpy.types.SpaceView3D.draw_handler_add(draw_workflow_header,(),'HEADER','POST_PIXEL')
    kc=bpy.context.window_manager.keyconfigs.addon
    if kc:
        memory_km=bpy.context.window_manager.keyconfigs.user.keymaps.get('User Interface') or bpy.context.window_manager.keyconfigs.user.keymaps.new(name='User Interface',space_type='EMPTY',region_type='WINDOW')
        for button in ['LEFTMOUSE','MIDDLEMOUSE','RIGHTMOUSE']:
            item=memory_km.keymap_items.new('openxsi.memory_mouse',button,'PRESS',head=True);KEYMAPS.append((memory_km,item))
        for name,space in [('Window','EMPTY'),('Screen','EMPTY'),('Property Editor','PROPERTIES'),('Graph Editor Generic','GRAPH_EDITOR'),('Dopesheet Generic','DOPESHEET_EDITOR'),('Node Generic','NODE_EDITOR'),('Outliner','OUTLINER'),('Image Generic','IMAGE_EDITOR'),('3D View','VIEW_3D'),('Object Mode','EMPTY'),('Mesh','EMPTY'),('Curve','EMPTY'),('Armature','EMPTY'),('Pose','EMPTY'),('Sculpt','EMPTY'),('Weight Paint','EMPTY'),('Vertex Paint','EMPTY'),('Image Paint','EMPTY'),('Curves','EMPTY'),('Sculpt Curves','EMPTY')]:
            km=kc.keymaps.new(name=name,space_type=space,region_type='WINDOW')
            for flow,key,ctrl in WORKFLOW_BINDINGS:
                item=km.keymap_items.new('openxsi.workflow',key,'PRESS',ctrl=ctrl,head=True);item.properties.name=flow;KEYMAPS.append((km,item))
            if name not in {'3D View','Object Mode','Mesh'}:continue
            # Poll separates the workflow strip from the four modeling viewports.
            tracker=km.keymap_items.new('openxsi.track_view','LEFTMOUSE','PRESS',head=True)
            KEYMAPS.append((km,tracker))
            tracker_shift=km.keymap_items.new('openxsi.track_view','LEFTMOUSE','PRESS',shift=True,head=True)
            KEYMAPS.append((km,tracker_shift))
            for key in ['LEFTMOUSE','MIDDLEMOUSE','RIGHTMOUSE','WHEELUPMOUSE','WHEELDOWNMOUSE','O','Z','V','C','X','F','T']:
                item=km.keymap_items.new('openxsi.workflow_strip',key,'PRESS',head=True)
                KEYMAPS.append((km,item))
            item=km.keymap_items.new('openxsi.workflow_strip','LEFTMOUSE','RELEASE',head=True)
            KEYMAPS.append((km,item))
    __import__('left_menu').register()
    __import__('animation_editor').register()
    __import__('space_select').register()
    __import__('viewport_divider').register()
    __import__('support_display').register()
    __import__('pass_manager').register()

def unregister():
    import window_chrome
    window_chrome.unregister()
    __import__('pass_manager').unregister()
    __import__('support_display').unregister()
    __import__('viewport_divider').unregister()
    __import__('space_select').unregister()
    __import__('animation_editor').unregister()
    __import__('left_menu').unregister()
    restore_menu_theme()
    global DRAW_HANDLE,HEADER_HANDLE,WORKFLOW_POPUP
    WORKFLOW_POPUP=None
    VIEW_BOOKMARKS.clear()
    for km,item in KEYMAPS:km.keymap_items.remove(item)
    KEYMAPS.clear()
    if DRAW_HANDLE is not None:bpy.types.SpaceView3D.draw_handler_remove(DRAW_HANDLE,'WINDOW');DRAW_HANDLE=None
    if HEADER_HANDLE is not None:bpy.types.SpaceView3D.draw_handler_remove(HEADER_HANDLE,'HEADER');HEADER_HANDLE=None
    for (cls,name),original in ORIGINALS.items():setattr(cls,name,original)
    ORIGINALS.clear()
    if scene_loaded in bpy.app.handlers.load_post:bpy.app.handlers.load_post.remove(scene_loaded)
    if bpy.app.timers.is_registered(repair_after_load):bpy.app.timers.unregister(repair_after_load)
    if FONT_PATH:blf.unload(FONT_PATH)
    if FONT_BOLD_PATH and FONT_BOLD_PATH!=FONT_PATH:blf.unload(FONT_BOLD_PATH)
    del bpy.types.Scene.openxsi_workflow
    left_layouts.unregister()
    for cls in reversed(CLASSES):bpy.utils.unregister_class(cls)






