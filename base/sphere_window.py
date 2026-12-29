"""Dedicated native Blender window for the parametric sphere property editor."""

import bpy,sys,os

WINDOWS=set()
EDITOR_HANDLES={}

STATE=None

SYNCING=0

CLIPBOARD=None
MENU_KEY='radius'





def curves(obj):

    animation=obj.animation_data

    if not animation or not animation.action:return []

    action=animation.action;result=[]

    if hasattr(action,'fcurves'):result.extend(action.fcurves)

    for layer in getattr(action,'layers',[]):

        for strip in layer.strips:

            if not hasattr(strip,'channelbag') or not animation.action_slot:continue

            bag=strip.channelbag(animation.action_slot)

            if bag:result.extend(bag.fcurves)

    return result



def animated(obj,key):

    path='["openxsi_sphere"]["'+key+'"]'

    return any(curve.data_path==path for curve in curves(obj))



def indicator_state(obj,key,frame,dirty=False):

    if dirty:return 'dirty'

    path='["openxsi_sphere"]["'+key+'"]'

    channels=[curve for curve in curves(obj) if curve.data_path==path] if obj else []

    if not channels:return 'available'

    if any(abs(point.co.x-frame)<1e-4 for curve in channels for point in curve.keyframe_points):return 'keyed'

    return 'animated'



def refresh(c):

    for window in c.window_manager.windows:

        for area in window.screen.areas:area.tag_redraw()



EDIT_HISTORY={}

def edit_snapshot(obj):
    import sphere_parameters as sphere
    values={name:obj['openxsi_sphere'][name] for name in sphere.PARAMETERS}
    values.update(sphere_name=obj.name,subdivision_rule=obj.get('openxsi_subdivision_rule','CATMULL_CLARK'))
    return values

def remember_edit(state,obj,key):
    # Scene edits now use the global command stack; no private edit stack.
    return

def step_edit(c,redo=False):
    return __import__('sphere_global_history').step(c,redo)

class OPENXSI_OT_sphere_revert(bpy.types.Operator):
    bl_idname='openxsi.sphere_revert';bl_label='Undo/Redo Property Change'
    bl_description='Undo or redo the last scene operation in the shared global history'
    redo:bpy.props.BoolProperty(default=False,options={'SKIP_SAVE'})
    def execute(self,c):
        try:return {'FINISHED'} if step_edit(c,self.redo) else {'CANCELLED'}
        except (ValueError,RuntimeError) as error:
            self.report({'WARNING'},str(error));return {'CANCELLED'}


def live_update(key):

    def update(state,c):

        if SYNCING or not state.object_name:return

        import sphere_parameters as sphere

        obj=c.scene.objects.get(state.object_name)

        if not sphere.can_edit(obj) or obj.mode!='OBJECT':return

        remember_edit(state,obj,key)

        if key=='sphere_name':

            obj.name=state.sphere_name;state.object_name=obj.name;return

        if key=='subdivision_rule':

            obj['openxsi_subdivision_rule']=state.subdivision_rule

            for modifier in obj.modifiers:

                if modifier.type=='SUBSURF':modifier.subdivision_type=state.subdivision_rule

            refresh(c);return

        params={name:getattr(state,name) for name in sphere.PARAMETERS}
        if key!='radius' and obj['openxsi_sphere']['radius']>__import__('sphere_radius_limits').FLOAT_MAX:params['radius']=obj['openxsi_sphere']['radius']

        if obj.get('openxsi_sphere_schema',1)<3 and (params['end_u']<=params['start_u'] or params['end_v']<=params['start_v']):return

        changed=obj['openxsi_sphere'][key]!=params[key]

        sphere.replace_geometry(obj,params)

        for name,value in params.items():obj['openxsi_sphere'][name]=value

        if changed and key in sphere.ANIMATABLE and animated(obj,key):

            flags=list(state.key_flags);flags[sphere.ANIMATABLE.index(key)]=True;state.key_flags=flags

        if changed and key in sphere.ANIMATABLE and c.scene.tool_settings.use_keyframe_insert_auto:key_parameter(c,state,key)

        refresh(c)

    return update



def sync_editors(scene):

    global SYNCING

    SYNCING+=1

    try:

        import sphere_parameters as sphere

        for window in bpy.context.window_manager.windows:

            if window.scene!=scene or not window.screen.get('openxsi_sphere_window'):continue

            state=window.screen.openxsi_sphere_editor;obj=scene.objects.get(state.object_name)

            if not obj or not obj.get('openxsi_sphere'):continue

            for key in sphere.PARAMETERS:setattr(state,key,obj['openxsi_sphere'][key])

            state.sphere_name=obj.name;state.key_flags=(False,)*7

            for area in window.screen.areas:area.tag_redraw()

    finally:SYNCING-=1



def key_parameter(c,state,key):

    obj=c.scene.objects.get(state.object_name)

    if not obj or obj.mode!='OBJECT' or not obj.get('openxsi_sphere'):return False

    import sphere_parameters as sphere

    if state.locked[sphere.ANIMATABLE.index(key)]:return False

    if key=='radius' and obj['openxsi_sphere']['radius']>__import__('sphere_radius_limits').FLOAT_MAX:return False
    obj['openxsi_sphere'][key]=getattr(state,key)

    obj.keyframe_insert(data_path='["openxsi_sphere"]["'+key+'"]',frame=c.scene.frame_current,group='Sphere Geometry')

    path='["openxsi_sphere"]["'+key+'"]'
    for curve in curves(obj):
        if curve.data_path==path:
            for point in curve.keyframe_points:
                if abs(point.co.x-c.scene.frame_current)<1e-4:point.interpolation=obj.get('openxsi_key_interpolation','BEZIER')
            curve.update()

    import sphere_parameters as sphere

    flags=list(state.key_flags);flags[sphere.ANIMATABLE.index(key)]=False;state.key_flags=flags

    refresh(c);return True



def native_windows():

    if sys.platform!='win32':return set()

    import window_chrome

    c,w,user,dwm,callback=window_chrome._api();result=set()

    def visit(hwnd,_):

        pid=w.DWORD();user.GetWindowThreadProcessId(hwnd,c.byref(pid))

        if pid.value==os.getpid():

            name=c.create_unicode_buffer(128);user.GetClassNameW(hwnd,name,128)

            if name.value.startswith('GHOST_WindowClass'):result.add(int(hwnd))

        return True

    user.EnumWindows(callback(visit),0)

    return result





def fit_native(handle, state):
    """Fit only an owned Blender inspector, retaining its actual OS frame."""
    if sys.platform!='win32':return
    import window_chrome,ppg_canvas
    c,w,user,dwm,callback=window_chrome._api()
    user.GetClientRect.argtypes=[w.HWND,c.POINTER(w.RECT)]
    user.SetWindowPos.argtypes=[w.HWND,w.HWND,c.c_int,c.c_int,c.c_int,c.c_int,w.UINT]
    outer=w.RECT();client=w.RECT()
    if not user.GetWindowRect(handle,c.byref(outer)) or not user.GetClientRect(handle,c.byref(client)):return
    width=ppg_canvas.BASE_WIDTH+(outer.right-outer.left)-(client.right-client.left)
    height=max(240,ppg_canvas.content_height(state)+(outer.bottom-outer.top)-(client.bottom-client.top))
    if (outer.right-outer.left,outer.bottom-outer.top)!=(width,height):
        user.SetWindowPos(handle,None,0,0,width,height,0x0002|0x0004|0x0010)


def size_native(new_handles):

    # Only the exact window created by this editor may be resized or retitled.

    if sys.platform!='win32' or len(new_handles)!=1:return

    import window_chrome

    c,w,user,dwm,callback=window_chrome._api();handle=next(iter(new_handles))

    user.SetWindowPos.argtypes=[w.HWND,w.HWND,c.c_int,c.c_int,c.c_int,c.c_int,w.UINT]

    user.SetWindowTextW.argtypes=[w.HWND,w.LPCWSTR]

    import quit_guard
    quit_guard.watch_editor(handle)

    rect=w.RECT();user.GetWindowRect(handle,c.byref(rect))

    user.SetWindowTextW(handle,'Scene_Root : '+(bpy.context.screen.openxsi_sphere_editor.sphere_name if hasattr(bpy.context.screen,'openxsi_sphere_editor') else 'sphere')+' (General)')

    fit_native(handle,bpy.context.screen.openxsi_sphere_editor)





def maintain():

    live={window.as_pointer() for window in bpy.context.window_manager.windows}

    WINDOWS.intersection_update(live)
    for window in bpy.context.window_manager.windows:
        handle=EDITOR_HANDLES.get(window.as_pointer())
        if handle and window.as_pointer() in WINDOWS:
            import window_chrome
            c,w,user,dwm,callback=window_chrome._api()
            user.SetWindowTextW(handle,'Scene_Root : '+window.screen.openxsi_sphere_editor.sphere_name+' (General)')
            # Preserve user resizing; only the initial open fits the default form.

    if not WINDOWS:

        import sphere_parameters as sphere

        sphere.dialog_theme(bpy.context,restore=True)

        return None

    return .25





def open_editor(c,source):

    global SYNCING

    import sphere_parameters as sphere

    native_before=native_windows()
    window=__import__('inspector_windows').reuse(c)
    if window is None:
        before={window.as_pointer() for window in c.window_manager.windows}
        result=bpy.ops.screen.area_dupli('INVOKE_DEFAULT')
        created=[window for window in c.window_manager.windows if window.as_pointer() not in before]
        if result!={'FINISHED'} or len(created)!=1:raise RuntimeError('Could not create the Sphere Properties window')
        window=created[0]
    screen=window.screen

    for key in ['openxsi_left_toolbar','openxsi_right_panel','openxsi_layout_building']:

        if key in screen:del screen[key]

    screen['openxsi_sphere_window']=True

    state=screen.openxsi_sphere_editor

    SYNCING+=1

    try:

        for key in sphere.OPENXSI_OT_sphere_parameters.__annotations__:setattr(state,key,getattr(source,key))

        # Preserve older generated data, including radii below the native minimum.
        existing=c.scene.objects.get(source.object_name)
        if existing and existing.get('openxsi_sphere_schema',1)<2:
            for key in sphere.PARAMETERS:setattr(state,key,existing['openxsi_sphere'][key])

    finally:SYNCING-=1

    __import__('sphere_global_history').track(window,c.scene.objects.get(state.object_name))
    area=screen.areas[0];area.type='VIEW_3D';space=area.spaces.active
    # The canvas replaces Blender's redo HUD; showing both duplicates controls.
    space.show_region_ui=False;space.show_region_toolbar=False;space.show_region_header=False;space.show_region_hud=False;space.show_gizmo=False;space.overlay.show_overlays=False
    with c.temp_override(window=window,area=area,region=next(r for r in area.regions if r.type=='WINDOW')):
        bpy.ops.openxsi.ppg_canvas('INVOKE_DEFAULT')

    WINDOWS.add(window.as_pointer());area.tag_redraw()

    sphere.ACTIVE_DIALOG=None

    new_handles=native_windows()-native_before
    if screen.get('openxsi_settings_hwnd'):new_handles={screen['openxsi_settings_hwnd']}
    size_native(new_handles)
    if len(new_handles)==1:EDITOR_HANDLES[window.as_pointer()]=next(iter(new_handles))

    if not bpy.app.timers.is_registered(maintain):bpy.app.timers.register(maintain,first_interval=.25)

    __import__('inspector_windows').opened(c,window,'openxsi_sphere_window')
    return window





def channel_sets(obj):

    animation=obj.animation_data

    if not animation or not animation.action:return []

    action=animation.action;result=[]

    if hasattr(action,'fcurves'):result.append(action.fcurves)

    for layer in getattr(action,'layers',[]):

        for strip in layer.strips:

            if hasattr(strip,'channelbag') and animation.action_slot:

                bag=strip.channelbag(animation.action_slot)

                if bag:result.append(bag.fcurves)

    return result



def target(c):

    state=c.screen.openxsi_sphere_editor

    return state,c.scene.objects.get(state.object_name)



class OPENXSI_OT_sphere_animation(bpy.types.Operator):

    bl_idname='openxsi.sphere_animation';bl_label='Sphere Animation'

    bl_options={'REGISTER','UNDO'}

    action:bpy.props.StringProperty()

    key:bpy.props.StringProperty()

    def execute(self,c):

        global CLIPBOARD

        import sphere_parameters as sphere

        state,obj=target(c)

        if not obj:return {'CANCELLED'}

        if self.action in {'REMOVE_ALL_KEYS','REMOVE_ALL_ANIMATION','CONSTANT','LINEAR','BEZIER','AUTOKEY'}:
            sphere_curves=[curve for curve in curves(obj) if curve.data_path.startswith('["openxsi_sphere"]')]
            if self.action=='AUTOKEY':
                c.scene.tool_settings.use_keyframe_insert_auto=not c.scene.tool_settings.use_keyframe_insert_auto
            elif self.action=='REMOVE_ALL_KEYS':
                frame=c.scene.frame_current+c.scene.frame_subframe
                for curve in sphere_curves:
                    if curve.lock:continue
                    for point in list(curve.keyframe_points):
                        if abs(point.co.x-frame)<1e-4:curve.keyframe_points.remove(point,fast=True)
                    curve.update()
                c.scene.frame_set(c.scene.frame_current,subframe=c.scene.frame_subframe)
            elif self.action=='REMOVE_ALL_ANIMATION':
                for collection in channel_sets(obj):
                    for curve in list(collection):
                        if curve in sphere_curves and not curve.lock:collection.remove(curve)
                sync_editors(c.scene)
            else:
                obj['openxsi_key_interpolation']=self.action
                for curve in sphere_curves:
                    if curve.lock:continue
                    for point in curve.keyframe_points:point.interpolation=self.action
                    curve.update()
                c.scene.frame_set(c.scene.frame_current,subframe=c.scene.frame_subframe)
            refresh(c);return {'FINISHED'}

        if self.action.startswith('TIME452:'):
            import time_tools_452
            action=self.action.split(':',1)[1]
            if action not in time_tools_452.SPHERE or not time_tools_452.sphere(c.scene,curves(obj),action):
                return {'CANCELLED'}
            refresh(c)
            return {'FINISHED'}

        if self.action=='SET_ALL':
            for key in sphere.ANIMATABLE:
                if not state.locked[sphere.ANIMATABLE.index(key)]:key_parameter(c,state,key)
            return {'FINISHED'}

        path='["openxsi_sphere"]["'+self.key+'"]'

        channels=[curve for curve in curves(obj) if curve.data_path==path]

        if self.action in {'PREV','NEXT','FIRST','LAST'}:

            points=sorted({float(point.co.x) for curve in curves(obj) if (not self.key or curve.data_path==path) for point in curve.keyframe_points})

            current=c.scene.frame_current+c.scene.frame_subframe

            eligible=[frame for frame in points if frame<current-1e-4] if self.action=='PREV' else [frame for frame in points if frame>current+1e-4]

            frame=(max(eligible) if self.action=='PREV' else min(eligible)) if eligible else None

            if self.action in {'FIRST','LAST'}:frame=(points[0] if self.action=='FIRST' else points[-1]) if points else None

            if frame is not None:c.scene.frame_set(int(frame),subframe=frame-int(frame))

        elif self.action=='SET':

            if not key_parameter(c,state,self.key):return {'CANCELLED'}

        elif self.action=='REMOVE_KEY':

            if channels:obj.keyframe_delete(data_path=path,frame=c.scene.frame_current+c.scene.frame_subframe)

            c.scene.frame_set(c.scene.frame_current,subframe=c.scene.frame_subframe)

        elif self.action=='COPY':

            CLIPBOARD=[dict(frame=float(point.co.x),value=float(point.co.y),interpolation=point.interpolation,easing=point.easing,left=tuple(point.handle_left),right=tuple(point.handle_right),left_type=point.handle_left_type,right_type=point.handle_right_type) for curve in channels for point in curve.keyframe_points]

        elif self.action=='PASTE':

            if not CLIPBOARD:return {'CANCELLED'}

            for collection in channel_sets(obj):

                for curve in list(collection):

                    if curve.data_path==path:collection.remove(curve)

            for point in CLIPBOARD:

                obj['openxsi_sphere'][self.key]=round(point['value']) if self.key in {'u','v'} else point['value']

                obj.keyframe_insert(data_path=path,frame=point['frame'],group='Sphere Geometry')

            for curve in curves(obj):

                if curve.data_path!=path:continue

                for point,saved in zip(curve.keyframe_points,sorted(CLIPBOARD,key=lambda item:item['frame'])):

                    point.interpolation=saved['interpolation'];point.easing=saved['easing']

                    point.handle_left_type=saved['left_type'];point.handle_right_type=saved['right_type']

                    point.handle_left=saved['left'];point.handle_right=saved['right']

                curve.update()

            c.scene.frame_set(c.scene.frame_current,subframe=c.scene.frame_subframe)

        elif self.action=='REMOVE_ANIMATION':

            for collection in channel_sets(obj):

                for curve in list(collection):

                    if curve.data_path==path:collection.remove(curve)

            sync_editors(c.scene)

        elif self.action in {'LOCK','UNLOCK'}:

            flags=list(state.locked);flags[sphere.ANIMATABLE.index(self.key)]=self.action=='LOCK';state.locked=flags

            for curve in channels:curve.lock=self.action=='LOCK'

        elif self.action=='UNMARK':state.marked=(False,)*7

        elif self.action in {'EDITOR','DRIVERS'}:

            main=next((window for window in c.window_manager.windows if not window.screen.get('openxsi_sphere_window') and not window.screen.get('openxsi_animation_editor') and any(area.type=='VIEW_3D' and area.width>260 for area in window.screen.areas)),None)

            if not main:return {'CANCELLED'}

            area=next((area for area in main.screen.areas if area.type=='VIEW_3D' and area.width>260),None)

            if not area:return {'CANCELLED'}

            before={window.as_pointer() for window in c.window_manager.windows}
            native_before=native_windows()

            with c.temp_override(window=main,area=area):bpy.ops.screen.area_dupli('INVOKE_DEFAULT')

            for window in c.window_manager.windows:

                if window.as_pointer() not in before:

                    window.screen.areas[0].type='GRAPH_EDITOR'

                    window.screen.areas[0].spaces.active.mode='DRIVERS' if self.action=='DRIVERS' else 'FCURVES'
                    if self.action=='EDITOR':
                        __import__('animation_editor').configure(window,obj)
                        handles=native_windows()-native_before
                        if len(handles)==1:
                            handle=next(iter(handles));window.screen['openxsi_native_handle']=handle;__import__('quit_guard').watch_editor(handle)
                            if sys.platform=='win32':
                                import window_chrome
                                cc,ww,user,dwm,callback=window_chrome._api();user.SetWindowTextW.argtypes=[ww.HWND,ww.LPCWSTR]
                                user.SetWindowTextW(handle,'Animation Editor - Fcurve Editor | OpenXSI')
                                def caption(handle=handle,user=user):
                                    user.SetWindowTextW(handle,'Animation Editor - Fcurve Editor | OpenXSI');return None
                                bpy.app.timers.register(caption,first_interval=.7)

        refresh(c);return {'FINISHED'}



def animation_item(layout,label,action,key='',enabled=True):

    row=layout.row();row.enabled=enabled

    row.operator_context='EXEC_DEFAULT'

    op=row.operator('openxsi.sphere_animation',text=label,emboss=False);op.action=action;op.key=key



def draw_toolbar_menu(layout,c):
    state,obj=target(c)
    column=layout.column(align=True);column.scale_y=.9
    channels=[curve for curve in curves(obj) if curve.data_path.startswith('["openxsi_sphere"]')] if obj else []
    points=sorted({float(point.co.x) for curve in channels for point in curve.keyframe_points})
    frame=c.scene.frame_current+c.scene.frame_subframe
    animation_item(column,'Animation Editor...','EDITOR',enabled=bool(obj))
    import time_tools_452
    timing=column.column(align=True);timing.enabled=bool(obj)
    timing.separator()
    for action,label in time_tools_452.SPHERE.items():
        animation_item(timing,label,'TIME452:'+action,enabled=(bool(points) if action=='PREVIEW' else c.scene.use_preview_range if action=='CLEAR' else True))
    column.separator()
    animation_item(column,'Remove Key','REMOVE_ALL_KEYS',enabled=any(abs(point-frame)<1e-4 for point in points))
    animation_item(column,'Remove Animation','REMOVE_ALL_ANIMATION',enabled=bool(channels))
    column.separator()
    animation_item(column,'First Key','FIRST',enabled=bool(points and abs(points[0]-frame)>1e-4))
    animation_item(column,'Last Key','LAST',enabled=bool(points and abs(points[-1]-frame)>1e-4))
    column.separator()
    row=column.row();row.operator_context='EXEC_DEFAULT'
    op=row.operator('openxsi.sphere_animation',text='Autokey',icon='CHECKMARK' if c.scene.tool_settings.use_keyframe_insert_auto else 'NONE',emboss=False);op.action='AUTOKEY'
    column.separator()
    interpolation=obj.get('openxsi_key_interpolation','BEZIER') if obj else 'BEZIER'
    for label,mode in [('Constant','CONSTANT'),('Linear','LINEAR'),('Spline','BEZIER')]:
        row=column.row();row.enabled=bool(obj);row.operator_context='EXEC_DEFAULT'
        op=row.operator('openxsi.sphere_animation',text=label,icon='CHECKMARK' if interpolation==mode else 'NONE',emboss=False);op.action=mode


def draw_context_menu(layout,c,index):
    global MENU_KEY

    import sphere_parameters as sphere

    state,obj=target(c);key=sphere.ANIMATABLE[index]

    MENU_KEY=key

    has_curve=animated(obj,key) if obj else False

    animation_item(layout,'Unmark All Parameters','UNMARK',key,any(state.marked))

    layout.separator()

    animation_item(layout,'Set Key','SET',key,not state.locked[index])

    animation_item(layout,'Remove Key','REMOVE_KEY',key,indicator_state(obj,key,c.scene.frame_current)=='keyed')

    layout.separator()

    for label in ['Set Expression…','Set Scripted Operator…']:animation_item(layout,label,'UNAVAILABLE',key,False)

    layout.separator()

    animation_item(layout,'Copy Animation','COPY',key,has_curve)

    animation_item(layout,'Paste Animation','PASTE',key,bool(CLIPBOARD) and not state.locked[index])

    animation_item(layout,'Remove Animation','REMOVE_ANIMATION',key,has_curve)

    layout.separator()

    for label in ['Copy Layer Animation','Remove Layer Animation','Link With…','Link with Multi…','Link with Orientation…','Set Relative Values']:animation_item(layout,label,'UNAVAILABLE',key,False)

    layout.separator();layout.menu('OPENXSI_MT_sphere_go_key',text='Go To Key')

    animation_item(layout,'Animation Editor…','EDITOR',key)

    animation_item(layout,'Expression Editor (Drivers)…','DRIVERS',key)

    animation_item(layout,'Parameter Connection Editor…','UNAVAILABLE',key,False)

    layout.separator();layout.menu('OPENXSI_MT_sphere_locks',text='Locks')

    animation_item(layout,'Tags','UNAVAILABLE',key,False)



class OPENXSI_MT_sphere_go_key(bpy.types.Menu):

    bl_label='Go To Key'

    def draw(self,c):

        for label,action in [('Previous Key','PREV'),('Next Key','NEXT'),('First Key','FIRST'),('Last Key','LAST')]:animation_item(self.layout,label,action,MENU_KEY)



class OPENXSI_MT_sphere_locks(bpy.types.Menu):

    bl_label='Locks'

    def draw(self,c):

        animation_item(self.layout,'Lock Parameter','LOCK',MENU_KEY)

        animation_item(self.layout,'Unlock Parameter','UNLOCK',MENU_KEY)



class OPENXSI_OT_sphere_inspect(bpy.types.Operator):
    bl_idname='openxsi.sphere_inspect';bl_label='Properties Navigation'
    bl_description='Inspect the parent Scene Root, or move between the sphere and Scene Root property editors'
    action:bpy.props.StringProperty()
    def execute(self,c):
        root=c.screen.get('openxsi_inspector_page','SPHERE')=='ROOT'
        if self.action in {'UP','FORWARD'} and not root:c.screen['openxsi_inspector_page']='ROOT'
        elif self.action=='BACK' and root:c.screen['openxsi_inspector_page']='SPHERE'
        refresh(c);return {'FINISHED'}

class OPENXSI_OT_sphere_preset(bpy.types.Operator):
    bl_idname='openxsi.sphere_preset';bl_label='Sphere Parameter Preset'
    bl_description='Load or save sphere geometry settings as a JSON preset'
    bl_options={'REGISTER','UNDO'}
    filepath:bpy.props.StringProperty(subtype='FILE_PATH')
    filter_glob:bpy.props.StringProperty(default='*.json',options={'HIDDEN'})
    save:bpy.props.BoolProperty(default=False)
    def invoke(self,c,event):
        if not self.filepath:self.filepath='Sphere.json'
        c.window_manager.fileselect_add(self);return {'RUNNING_MODAL'}
    def execute(self,c):
        import json,math
        from pathlib import Path
        import sphere_parameters as sphere
        global SYNCING
        state,obj=target(c)
        if not obj:return {'CANCELLED'}
        try:
            if self.save:
                path=Path(self.filepath)
                if path.suffix.lower()!='.json':path=path.with_suffix('.json')
                path.write_text(json.dumps({'format':'OpenXSI Sphere 1','parameters':dict(obj['openxsi_sphere']),'subdivision_rule':state.subdivision_rule},indent=2),encoding='utf-8')
            else:
                data=json.loads(Path(self.filepath).read_text(encoding='utf-8'));values=data['parameters']
                if data.get('format')!='OpenXSI Sphere 1':raise ValueError('Not an OpenXSI sphere preset')
                for key in sphere.PARAMETERS:
                    value=values[key];prop=state.bl_rna.properties[key]
                    if key=='smooth':
                        if type(value)!=bool:raise ValueError('Invalid smooth setting')
                    elif type(value) not in {int,float} or not math.isfinite(value) or not prop.hard_min<=value<=(__import__('sphere_radius_limits').DOUBLE_MAX if key=='radius' else prop.hard_max) or (key in {'u','v'} and int(value)!=value):raise ValueError('Invalid '+key)
                if obj.get('openxsi_sphere_schema',1)<3 and (values['end_u']<=values['start_u'] or values['end_v']<=values['start_v']):raise ValueError('Invalid angle range')
                rule=data.get('subdivision_rule','CATMULL_CLARK')
                if rule not in {'CATMULL_CLARK','SIMPLE'}:raise ValueError('Invalid subdivision rule')
                if not sphere.can_edit(obj) or obj.mode!='OBJECT':raise ValueError('Sphere geometry cannot be edited')
                SYNCING+=1
                try:
                    for key in sphere.PARAMETERS:setattr(state,key,values[key])
                    state.subdivision_rule=rule
                finally:SYNCING-=1
                __import__('sphere_radius_limits').set_radius(c,state,obj,values['radius']);live_update('subdivision_rule')(state,c)
        except (OSError,ValueError,KeyError,TypeError) as error:
            self.report({'ERROR'},str(error));return {'CANCELLED'}
        return {'FINISHED'}

class OPENXSI_MT_sphere_presets(bpy.types.Menu):
    bl_idname='OPENXSI_MT_sphere_presets';bl_label='Sphere Presets'
    def draw(self,c):
        self.layout.operator('openxsi.sphere_preset',text='Load Preset...',icon='FILE_FOLDER').save=False
        self.layout.operator('openxsi.sphere_preset',text='Save Preset...',icon='FILE_TICK').save=True


class OPENXSI_PT_sphere_window(bpy.types.Panel):

    bl_space_type='VIEW_3D';bl_region_type='UI';bl_category='Tool'

    bl_label='Sphere Properties';bl_options={'HIDE_HEADER'}

    @classmethod

    def poll(cls,c):return bool(c.screen.get('openxsi_sphere_window'))

    def draw(self,c):

        import sphere_parameters as sphere

        state=c.screen.openxsi_sphere_editor

        obj=c.scene.objects.get(state.object_name)

        controls=self.layout.column();controls.enabled=bool(obj and obj.mode=='OBJECT' and sphere.can_edit(obj))

        strip=controls.split(factor=.43,align=True)
        toolbar=strip.row(align=True)

        root=c.screen.get('openxsi_inspector_page','SPHERE')=='ROOT'
        toolbar.enabled=not root
        toolbar.alignment='LEFT';toolbar.scale_y=.95
        states=[indicator_state(obj,key,c.scene.frame_current,state.key_flags[i]) for i,key in enumerate(sphere.ANIMATABLE)]
        status=next((value for value in ['dirty','keyed','animated'] if value in states),'available')
        op=toolbar.operator('openxsi.sphere_animation',text='',icon_value=sphere.toolbar_key_icon(status));op.action='SET_ALL' 

        for icon,action in [('TRIA_LEFT','PREV'),('TRIA_RIGHT','NEXT')]:

            op=toolbar.operator('openxsi.sphere_animation',text='',icon=icon);op.action=action

        toolbar=strip.row(align=True);toolbar.alignment='RIGHT';toolbar.scale_y=.95
        for icon,action in [('TRIA_UP','UP'),('BACK','BACK'),('FORWARD','FORWARD')]:
            nav=toolbar.row(align=True);nav.enabled=root if action=='BACK' else not root
            op=nav.operator('openxsi.sphere_inspect',text='',icon=icon);op.action=action
        undo=toolbar.row(align=True);undo.enabled=not root and bpy.ops.ed.undo.poll()
        undo.operator('openxsi.sphere_revert',text='',icon='LOOP_BACK')
        toolbar.menu('OPENXSI_MT_sphere_presets',text='',icon='FILE_FOLDER')
        help_button=toolbar.row();help_button.enabled=False;help_button.label(text='',icon='QUESTION')

        if root:
            box=controls.box();box.label(text='Scene_Root',icon='TRIA_DOWN')
            box.prop(c.scene,'name',text='Name')
            reference=box.row();reference.enabled=False;reference.label(text='Referenced Model');reference.label(text='',icon='CHECKBOX_DEHLT')
        else:sphere.draw_controls(controls,state,c)

        self.layout.separator()

        row=self.layout.row(align=True)

        row.operator('openxsi.sphere_window_close',text='Close')





class OPENXSI_OT_sphere_window_apply(bpy.types.Operator):

    bl_idname='openxsi.sphere_window_apply';bl_label='Apply Sphere Parameters'

    bl_description='Create or update the sphere and commit requested keys, keeping this window open'

    def execute(self,c):

        import sphere_parameters as sphere

        state=c.screen.openxsi_sphere_editor

        values={key:getattr(state,key) for key in sphere.PARAMETERS}

        values.update(object_name=state.object_name,sphere_name=state.sphere_name,key_flags=tuple(state.key_flags),subdivision_rule=state.subdivision_rule)

        previous=c.scene.objects.get(state.object_name) if state.object_name else None

        result=bpy.ops.openxsi.sphere_parameters('EXEC_DEFAULT',**values)

        if result=={'FINISHED'}:

            obj=previous if previous else c.active_object

            if obj:state.object_name=obj.name;state.sphere_name=obj.name

            state.key_flags=(False,)*7

        sphere.dialog_theme(c)

        for window in c.window_manager.windows:

            for area in window.screen.areas:area.tag_redraw()

        return result





class OPENXSI_OT_sphere_window_close(bpy.types.Operator):

    bl_idname='openxsi.sphere_window_close';bl_label='Close Sphere Properties'

    bl_description='Close this window; the sphere and live changes remain in the scene'

    def execute(self,c):

        return bpy.ops.wm.window_close()





def register():

    global STATE

    import sphere_parameters as sphere

    annotations={}

    for key,prop in sphere.OPENXSI_OT_sphere_parameters.__annotations__.items():

        options=dict(prop.keywords)

        if key=='radius':options['min']=.0001  # legacy storage; the new canvas enforces native minimums

        if key in sphere.PARAMETERS or key in {'sphere_name','subdivision_rule'}:options['update']=live_update(key)

        annotations[key]=prop.function(**options)

    annotations.update(locked=bpy.props.BoolVectorProperty(size=7,default=(False,)*7),marked=bpy.props.BoolVectorProperty(size=7,default=(False,)*7),menu_key=bpy.props.StringProperty(default='radius'))

    STATE=type('OPENXSI_PG_sphere_editor',(bpy.types.PropertyGroup,),{'__module__':__name__,'__annotations__':annotations})

    bpy.utils.register_class(STATE)

    bpy.types.Screen.openxsi_sphere_editor=bpy.props.PointerProperty(type=STATE,options={'SKIP_SAVE'})

    __import__('ppg_canvas').register()
    __import__('sphere_global_history').register()

    for cls in [OPENXSI_OT_sphere_revert,OPENXSI_OT_sphere_inspect,OPENXSI_OT_sphere_preset,OPENXSI_MT_sphere_presets,OPENXSI_OT_sphere_animation,OPENXSI_MT_sphere_go_key,OPENXSI_MT_sphere_locks,OPENXSI_PT_sphere_window,OPENXSI_OT_sphere_window_apply,OPENXSI_OT_sphere_window_close]:bpy.utils.register_class(cls)





def unregister():

    global STATE

    if bpy.app.timers.is_registered(maintain):bpy.app.timers.unregister(maintain)

    __import__('quit_guard').unregister()

    __import__('sphere_global_history').unregister()
    __import__('ppg_canvas').unregister()

    WINDOWS.clear();EDITOR_HANDLES.clear();EDIT_HISTORY.clear()

    for cls in [OPENXSI_OT_sphere_window_close,OPENXSI_OT_sphere_window_apply,OPENXSI_PT_sphere_window,OPENXSI_MT_sphere_locks,OPENXSI_MT_sphere_go_key,OPENXSI_OT_sphere_animation,OPENXSI_MT_sphere_presets,OPENXSI_OT_sphere_preset,OPENXSI_OT_sphere_inspect,OPENXSI_OT_sphere_revert]:bpy.utils.unregister_class(cls)

    del bpy.types.Screen.openxsi_sphere_editor

    bpy.utils.unregister_class(STATE);STATE=None



