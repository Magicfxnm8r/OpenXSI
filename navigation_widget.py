"""Hover-only viewport navigation cube. View changes never modify scene objects."""
import bpy,blf
from math import pi
from mathutils import Vector,Quaternion
import layout_state
HOVER={}
HOMES={}
CAMERA_HOMES={}
KEYMAPS=[]
DRAW_HANDLE=None
FACES=[('RIGHT',(1,0,0),[(1,-1,-1),(1,1,-1),(1,1,1),(1,-1,1)]),
       ('LEFT',(-1,0,0),[(-1,1,-1),(-1,-1,-1),(-1,-1,1),(-1,1,1)]),
       ('FRONT',(0,-1,0),[(-1,-1,-1),(1,-1,-1),(1,-1,1),(-1,-1,1)]),
       ('BACK',(0,1,0),[(1,1,-1),(-1,1,-1),(-1,1,1),(1,1,1)]),
       ('TOP',(0,0,1),[(-1,-1,1),(1,-1,1),(1,1,1),(-1,1,1)]),
       ('BOTTOM',(0,0,-1),[(-1,1,-1),(1,1,-1),(1,-1,-1),(-1,-1,-1)])]

def ui_scale(context):return context.preferences.system.ui_scale or 1.0

def cube_rotation(area):
    space=area.spaces.active
    if space.region_3d.view_perspective=='CAMERA':
        camera=space.camera if space.use_local_camera else bpy.context.scene.camera
        if camera:return camera.matrix_world.to_quaternion()
    return space.region_3d.view_rotation


def remember_home(area):
    space=area.spaces.active
    rv=space.region_3d
    camera=space.camera if space.use_local_camera else bpy.context.scene.camera
    if rv.view_perspective=='CAMERA' and camera:
        CAMERA_HOMES[(space.as_pointer(),camera.as_pointer())]=camera.matrix_world.copy()
    HOMES[area.spaces.active.as_pointer()]=(rv.view_rotation.copy(),rv.view_location.copy(),rv.view_distance,rv.view_perspective)

def geometry(area,region,scale):
    right=region.width-10*scale;top=region.height-8*scale
    header=next((r for r in area.regions if r.type=='HEADER'),None)
    if header and region.y<=header.y<region.y+region.height:top=min(top,header.y-region.y-8*scale)
    if area.spaces.active.show_region_ui:
        sidebar=next((r for r in area.regions if r.type=='UI'),None)
        if sidebar and sidebar.width>1:right=min(right,sidebar.x-region.x-10*scale)
    return right,top,(right-58*scale,top-59*scale)

def inside_corner(area,region,x,y,scale):
    right,top,_=geometry(area,region,scale)
    return right-120*scale<=x<=right+5*scale and top-120*scale<=y<=top+5*scale

def projected_faces(rotation,center,scale):
    inverse=rotation.inverted();out=[]
    # A separate miniature camera gives the widget depth without changing the view.
    distance=6.0;focal=(distance-1.0)*28*scale
    for name,normal,corners in FACES:
        facing=(inverse @ Vector(normal)).z
        if distance*facing-1.0<=.0001:continue
        points=[]
        for point in corners:
            p=inverse @ Vector(point)
            factor=focal/(distance-p.z)
            points.append((center[0]+p.x*factor,center[1]+p.y*factor))
        out.append((name,points,facing))
    return out

def point_in_polygon(point,polygon):
    x,y=point;inside=False
    for i,(ax,ay) in enumerate(polygon):
        bx,by=polygon[i-1]
        if (ay>y)!=(by>y) and x<(bx-ax)*(y-ay)/(by-ay)+ax:inside=not inside
    return inside

def face_target(name, points, x, y):
    _, normal, corners = next(face for face in FACES if face[0] == name)
    points = [Vector(point) for point in points]
    cursor = Vector((x,y))
    def lane(start, end):
        axis = points[end] - points[start]
        fraction = (cursor - points[start]).dot(axis) / axis.length_squared
        return -1 if fraction < .18 else 1 if fraction > .82 else 0
    u, v = lane(0,1), lane(0,3)
    direction = Vector(normal)
    direction += u * (Vector(corners[1]) - Vector(corners[0])) / 2
    direction += v * (Vector(corners[3]) - Vector(corners[0])) / 2
    return tuple(direction)


def face_controls(rotation, center, scale):
    if max((rotation.inverted() @ Vector(normal)).z for _,normal,_ in FACES) < .999:
        return ()
    x,y = center
    return tuple((action,x+dx*scale,y+dy*scale,label) for action,dx,dy,label in (
        ('UP',0,39,'↑'),('DOWN',0,-39,'↓'),('NEXT_LEFT',-39,0,'‹'),
        ('NEXT_RIGHT',39,0,'›'),('ROLL_LEFT',30,43,'↶'),('ROLL_RIGHT',45,29,'↷')))


def hit(area,region,x,y,scale):
    right,top,center=geometry(area,region,scale)
    if right-118*scale<x<right-91*scale and top-30*scale<y<top:return 'HOME'
    if right-20*scale<x<right+5*scale and top-120*scale<y<top-93*scale:return 'MENU'
    rotation=cube_rotation(area)
    for action,cx,cy,_ in face_controls(rotation,center,scale):
        if abs(x-cx)<7*scale and abs(y-cy)<7*scale:return action
    for name,points,facing in projected_faces(rotation,center,scale):
        if point_in_polygon((x,y),points):return face_target(name,points,x,y)
    return None

def available(area, region, scale):
    from xsi_explorer import state, tree_width
    explorer=state(area)
    return not explorer or (not explorer.tree_only and region.width-tree_width(region,explorer)>=130*scale)


def update_hover(context,event):
    window=context.window;screen=window.screen;ptr=window.as_pointer()
    if screen and (screen.get('openxsi_camera_display_window') or screen.get('openxsi_camera_roto_window') or screen.get('openxsi_ppg_title')):HOVER.pop(ptr,None);return
    previous=HOVER.get(ptr);current=None
    area=next((a for a in layout_state.views(screen) if a.x<=event.mouse_x<a.x+a.width and a.y<=event.mouse_y<a.y+a.height),None)
    if area and event.type!='WINDOW_DEACTIVATE':
        region=next((r for r in area.regions if r.type=='WINDOW'),None)
        if region:
            x,y=event.mouse_x-region.x,event.mouse_y-region.y
            scale=ui_scale(context)
            if 0<=x<region.width and 0<=y<region.height and available(area,region,scale):current=(area.spaces.active.as_pointer(),hit(area,region,x,y,scale))
    if current!=previous:
        if current:HOVER[ptr]=current
        else:HOVER.pop(ptr,None)
        for a in layout_state.views(screen):
            if (previous and a.spaces.active.as_pointer()==previous[0]) or (current and a.spaces.active.as_pointer()==current[0]):a.tag_redraw()

def draw():
    context=bpy.context;area=context.area
    if not area or area.type!='VIEW_3D' or layout_state.is_toolbar(area) or (context.screen and (context.screen.get('openxsi_camera_display_window') or context.screen.get('openxsi_camera_roto_window') or context.screen.get('openxsi_ppg_title'))):return
    hover=HOVER.get(context.window.as_pointer())
    if not hover or hover[0]!=area.spaces.active.as_pointer():return
    import gpu,xsi_layout
    from gpu_extras.batch import batch_for_shader
    scale=ui_scale(context);region=context.region
    right,top,center=geometry(area,region,scale)
    shader=gpu.shader.from_builtin('UNIFORM_COLOR')
    blend=gpu.state.blend_get()
    try:
        gpu.state.blend_set('ALPHA')
        def polygon(points,color):
            batch=batch_for_shader(shader,'TRI_FAN',{'pos':points});shader.bind();shader.uniform_float('color',color);batch.draw(shader)
        def line(points,color):
            batch=batch_for_shader(shader,'LINE_STRIP',{'pos':points});shader.bind();shader.uniform_float('color',color);batch.draw(shader)
        polygon([(right-124*scale,top-125*scale),(right+5*scale,top-125*scale),(right+5*scale,top+5*scale),(right-124*scale,top+5*scale)],(.45,.45,.45,.18))
        for name,points,facing in projected_faces(cube_rotation(area),center,scale):
            shade=.49+.25*facing
            polygon(points,(.48,.64,.74,1) if isinstance(hover[1],tuple) and Vector(hover[1]).dot(Vector(next(face[1] for face in FACES if face[0]==name)))>0 else (shade,shade,shade+.02,1))
            line(points+[points[0]],(.29,.30,.32,1))
            # Omit labels on almost edge-on faces; cube orientation still tracks the view.
            signed=sum(points[i-1][0]*p[1]-p[0]*points[i-1][1] for i,p in enumerate(points))
            if abs(signed)<430*scale*scale:continue
            cx=sum(p[0] for p in points)/4;cy=sum(p[1] for p in points)/4
            font=xsi_layout.FONT;blf.size(font,10*scale)
            width,height=blf.dimensions(font,name)
            blf.position(font,cx-width/2,cy-height/2,0);blf.color(font,.12,.16,.20,1);blf.draw(font,name)
        for action,cx,cy,label in face_controls(cube_rotation(area),center,scale):
            font=xsi_layout.FONT
            blf.size(font,14*scale)
            width,height=blf.dimensions(font,label)
            blf.position(font,cx-width/2,cy-height/2,0)
            blf.color(font,*( (.63,.83,1,1) if hover[1]==action else (.92,.92,.92,1) ))
            blf.draw(font,label)
        hx,hy=right-105*scale,top-15*scale
        color=(.70,.85,1,1) if hover[1]=='HOME' else (.84,.84,.84,1)
        polygon([(hx-7*scale,hy),(hx,hy+7*scale),(hx+7*scale,hy)],color)
        polygon([(hx-5*scale,hy),(hx+5*scale,hy),(hx+5*scale,hy-7*scale),(hx-5*scale,hy-7*scale)],color)
        polygon([(right-13*scale,top-104*scale),(right-3*scale,top-104*scale),(right-8*scale,top-110*scale)],(.86,.86,.86,1))
    finally:gpu.state.blend_set(blend)

class OPENXSI_OT_navigation_hover(bpy.types.Operator):
    bl_idname='openxsi.navigation_hover';bl_label='Viewport navigation hover'
    def invoke(self,context,event):
        if context.window and context.screen:update_hover(context,event)
        return {'PASS_THROUGH'}

class OPENXSI_OT_navigation_widget(bpy.types.Operator):
    bl_idname='openxsi.navigation_widget';bl_label='Viewport Navigation'
    bl_description='Click a cube face to align the view; drag to orbit; house restores the starting view'
    @classmethod
    def poll(cls,context):
        area=context.area
        return bool(area and area.type=='VIEW_3D' and not layout_state.is_toolbar(area) and context.region and context.region.type=='WINDOW' and HOVER.get(context.window.as_pointer(),(None,))[0]==context.space_data.as_pointer())
    def invoke(self,context,event):
        if layout_state.is_viewport_sidebar_edge(context,event):return {'PASS_THROUGH'}
        self.area=context.area;self.region=context.region;self.rv=context.space_data.region_3d
        self.scale=ui_scale(context)
        x,y=event.mouse_x-self.region.x,event.mouse_y-self.region.y
        if not inside_corner(self.area,self.region,x,y,self.scale):return {'PASS_THROUGH'}
        self.action=hit(self.area,self.region,x,y,self.scale)
        if not self.action:return {'PASS_THROUGH'}
        self.start=(event.mouse_x,event.mouse_y);self.last=self.start;self.dragged=False
        self.camera=layout_state.view_camera(context) if self.rv.view_perspective=='CAMERA' else None
        self.camera_before=self.camera.matrix_world.copy() if self.camera else None
        if self.camera:layout_state.sync_camera_view(context)
        self.before=(self.rv.view_rotation.copy(),self.rv.view_location.copy(),self.rv.view_distance,self.rv.view_perspective)
        HOMES.setdefault(context.space_data.as_pointer(),self.before)
        context.window_manager.modal_handler_add(self)
        return {'RUNNING_MODAL'}
    def modal(self,context,event):
        if event.type in {'ESC','RIGHTMOUSE','WINDOW_DEACTIVATE'}:
            self.rv.view_rotation,self.rv.view_location,self.rv.view_distance,self.rv.view_perspective=self.before
            if self.camera:self.camera.matrix_world=self.camera_before;context.view_layer.update()
            self.area.tag_redraw();update_hover(context,event);return {'CANCELLED'}
        if event.type=='MOUSEMOVE':
            if (event.mouse_x-self.start[0])**2+(event.mouse_y-self.start[1])**2>16*self.scale*self.scale:self.dragged=True
            if self.dragged:
                from openxsi_blender import orbit
                if not self.camera:self.rv.view_perspective='PERSP'
                self.rv.view_rotation=orbit(self.rv.view_rotation,event.mouse_x-self.last[0],event.mouse_y-self.last[1])
                if self.camera:layout_state.apply_camera_view(context,self.camera)
            self.last=(event.mouse_x,event.mouse_y)
            update_hover(context,event);self.area.tag_redraw();return {'RUNNING_MODAL'}
        if event.type=='LEFTMOUSE' and event.value=='RELEASE':
            if not self.dragged:
                x,y=event.mouse_x-self.region.x,event.mouse_y-self.region.y
                if self.action==hit(self.area,self.region,x,y,self.scale):
                    if self.action=='HOME':
                        self.rv.view_rotation,self.rv.view_location,self.rv.view_distance,self.rv.view_perspective=HOMES[context.space_data.as_pointer()]
                        if self.camera:
                            home=CAMERA_HOMES.get((context.space_data.as_pointer(),self.camera.as_pointer()),self.camera_before)
                            self.camera.matrix_world=home;context.view_layer.update()
                            layout_state.sync_camera_view(context);self.rv.view_perspective='CAMERA'
                    elif self.action=='MENU':bpy.ops.wm.call_menu('INVOKE_DEFAULT',name='OPENXSI_MT_view')
                    elif self.action:
                        rotation=self.rv.view_rotation.copy()
                        if isinstance(self.action,tuple):
                            rotation=Vector(self.action).to_track_quat('Z','Y')
                        else:
                            axis,sign={
                                'UP':((1,0,0),-1),'DOWN':((1,0,0),1),
                                'NEXT_LEFT':((0,1,0),-1),'NEXT_RIGHT':((0,1,0),1),
                                'ROLL_LEFT':((0,0,1),1),'ROLL_RIGHT':((0,0,1),-1),
                            }[self.action]
                            rotation=rotation @ Quaternion(axis,sign*pi/2)
                        if not self.camera:self.rv.view_perspective='ORTHO'
                        self.rv.view_rotation=rotation
                        if self.camera:layout_state.apply_camera_view(context,self.camera)
            if self.camera and self.camera.matrix_world!=self.camera_before and bpy.ops.ed.undo_push.poll():bpy.ops.ed.undo_push(message='Navigate Camera')
            self.area.tag_redraw();update_hover(context,event);return {'FINISHED'}
        return {'RUNNING_MODAL'}

CLASSES=[OPENXSI_OT_navigation_hover,OPENXSI_OT_navigation_widget]
from bpy.app.handlers import persistent
def capture_homes():
    for window in bpy.context.window_manager.windows:
        for area in layout_state.views(window.screen):remember_home(area)
    return None

@persistent
def loaded(_):
    HOVER.clear();HOMES.clear();CAMERA_HOMES.clear()
    bpy.app.timers.register(capture_homes,first_interval=.1)

def register():
    global DRAW_HANDLE
    for cls in CLASSES:bpy.utils.register_class(cls)
    kc=bpy.context.window_manager.keyconfigs.addon
    if kc:
        for name,space in [('Window','EMPTY'),('3D View','VIEW_3D'),('Object Mode','EMPTY'),('Mesh','EMPTY')]:
            km=kc.keymaps.new(name=name,space_type=space,region_type='WINDOW')
            for key in ['MOUSEMOVE','WINDOW_DEACTIVATE']:
                item=km.keymap_items.new('openxsi.navigation_hover',key,'ANY',head=True);KEYMAPS.append((km,item))
            if name!='Window':
                item=km.keymap_items.new('openxsi.navigation_widget','LEFTMOUSE','PRESS',head=True);KEYMAPS.append((km,item))
    if not bpy.app.background:DRAW_HANDLE=bpy.types.SpaceView3D.draw_handler_add(draw,(),'WINDOW','POST_PIXEL')
    bpy.app.handlers.load_post.append(loaded)

def unregister():
    global DRAW_HANDLE
    for km,item in KEYMAPS:km.keymap_items.remove(item)
    KEYMAPS.clear()
    if DRAW_HANDLE is not None:bpy.types.SpaceView3D.draw_handler_remove(DRAW_HANDLE,'WINDOW');DRAW_HANDLE=None
    if loaded in bpy.app.handlers.load_post:bpy.app.handlers.load_post.remove(loaded)
    if bpy.app.timers.is_registered(capture_homes):bpy.app.timers.unregister(capture_homes)
    for cls in reversed(CLASSES):bpy.utils.unregister_class(cls)
    HOVER.clear();HOMES.clear();CAMERA_HOMES.clear()
