"""Bottom controls: documented layout actions and bounded Blender command entry."""
import bpy, ast, re, time, io, contextlib, traceback
HISTORY=[]
DRAFT=''
CURSOR=0
SELECTED=False
LAST_OPERATOR=None
EDITING=False
STATUS=''
UNTIL=0
LAST_AREA=None
HINTS=('L  Select / drag','M  Orbit','R  Context menu')
KEYMAPS=[]
SCRIPT_WINDOW=None
PANEL_NAMES=('Toolbar Panel','Weight Paint Panel','Palette','Explorer and Preset Manager')

def redraw(c):
    for a in c.screen.areas:
        if a.type=='CONSOLE':a.tag_redraw()
def notice(c,message):
    global STATUS,UNTIL
    STATUS=str(message).replace('\n',' ')[:220];UNTIL=time.monotonic()+8;redraw(c)
def record(command):
    global DRAFT
    if command in HISTORY:HISTORY.remove(command)
    HISTORY.append(command);del HISTORY[:-64]
    if not EDITING:DRAFT=command

def target(c):
    import layout_state,xsi_layout
    a=next((a for a in c.screen.areas if a.as_pointer()==LAST_AREA and not layout_state.is_toolbar(a)),None)
    return a if a and a.type not in {'CONSOLE','PROPERTIES'} else xsi_layout.target_view(c)
def override(c,a):return c.temp_override(area=a,region=next(r for r in a.regions if r.type=='WINDOW'))
def execute(c,command):
    command=command.strip()
    if not command:return
    record(command)
    # These two documented commands are aliases only, not a native scripting runtime.
    match=re.fullmatch(r'SwitchToolbar\s*(?:\(\s*([1-5])\s*\)|\s+([1-5]))',command,re.I)
    if match:
        __import__('xsi_layout').set_workflow(c,('Model','Animate','Render','Simulate','Hair')[int(match[1] or match[2])-1]);notice(c,command);return
    match=re.fullmatch(r'OpenView\s*\((.*)\)',command,re.I)
    if match:
        name=ast.literal_eval(match[1])
        if name not in PANEL_NAMES:raise ValueError('Supported OpenView panels: '+', '.join(PANEL_NAMES))
        __import__('left_layouts').select(c,PANEL_NAMES.index(name));c.screen['openxsi_optional_module']=True;notice(c,command);return
    a=target(c)
    if not a:raise ValueError('No main editor is available')
    namespace={'bpy':bpy,'C':bpy.context,'D':bpy.data}
    output=io.StringIO()
    with override(c,a),contextlib.redirect_stdout(output):
        try:code=compile(command,'<OpenXSI command>','eval')
        except SyntaxError:exec(compile(command,'<OpenXSI command>','exec'),namespace);result=None
        else:result=eval(code,namespace)
    notice(c,output.getvalue().strip() or (str(result) if result is not None else 'Command completed'))

def script_editor(c):
    global SCRIPT_WINDOW
    existing=next((w for w in c.window_manager.windows if w.as_pointer()==SCRIPT_WINDOW),None)
    if existing:return existing
    a=target(c)
    if not a:raise ValueError('No main editor is available')
    with override(c,a):w,editor=__import__('batch_views').new_editor(c,'TEXT_EDITOR')
    for key in ('openxsi_left_toolbar','openxsi_right_panel','openxsi_layout_building'):w.screen[key]=False
    w.screen['openxsi_text_window']=True
    text=bpy.data.texts.get('OpenXSI Script.py')
    if text is None:
        text=bpy.data.texts.new('OpenXSI Script.py');text.write('# OpenXSI scripts use Blender Python. Alt+P runs this text.\nimport bpy\n')
    editor.spaces.active.text=text;editor.spaces.active.show_line_numbers=True
    SCRIPT_WINDOW=w.as_pointer();notice(c,'Script Editor opened: Blender Python; Alt+P runs the script')
    return w

def shelf_area(screen):
    if not screen.get('openxsi_optional_shelf', False):
        return None
    consoles = [area for area in screen.areas if area.type == 'CONSOLE']
    return max(consoles, key=lambda area: area.y) if len(consoles) > 1 else None


def content(c):
    import layout_state
    from right_panel import AREAS
    screen=c.screen
    areas=[a for a in screen.areas if
           not layout_state.is_toolbar(a)
           and a.as_pointer() not in AREAS
           and a.type not in {'CONSOLE','TOPBAR','STATUSBAR'}
           and not (a.type=='DOPESHEET_EDITOR' and a.spaces.active.mode=='TIMELINE'
                    and a.y==min(other.y for other in screen.areas) and a.height<260)
           and not (a.type=='PROPERTIES' and screen.get('openxsi_right_panel')
                    and a.x==max(other.x for other in screen.areas))]
    if len(areas)==3 and c.screen.get('openxsi_footer_preset')=='editor':
        return sorted(areas,key=lambda a:(-a.y,a.x))
    if len(areas)==4:
        mid=(min(a.y+a.height/2 for a in areas)+max(a.y+a.height/2 for a in areas))/2
        return sorted(areas,key=lambda a:(0 if a.y+a.height/2>mid else 1,a.x))
    return sorted(areas,key=lambda a:(a.x,-a.y))
def clean_explorer(c,a):
    import xsi_explorer
    if xsi_explorer.state(a):
        with override(c,a):xsi_explorer.restore(c,xsi_explorer.state(a))
def snapshot(a):
    d={'type':a.ui_type}
    if a.type=='VIEW_3D':
        s=a.spaces.active;r=s.region_3d
        state=__import__('viewport_regions').STATES.get(s.as_pointer(),{})
        d['construction']={k:state.get(k,default) for k,default in [('mode','RESULT'),('feedback',True),('points',False)]}
        d.update(show_gizmo=s.show_gizmo,show_overlays=s.overlay.show_overlays,location=list(r.view_location),rotation=list(r.view_rotation),distance=r.view_distance,perspective=r.view_perspective,shading=s.shading.type,camera=s.camera.name if s.camera else '',zoom=r.view_camera_zoom,offset=list(r.view_camera_offset))
    return d
def restore(a,d):
    a.ui_type=d['type']
    if a.type=='VIEW_3D' and 'rotation' in d:
        s=a.spaces.active;r=s.region_3d
        r.view_location=d['location'];r.view_rotation=d['rotation'];r.view_distance=d['distance'];r.view_perspective=d['perspective'];s.shading.type=d['shading'];s.camera=bpy.data.objects.get(d['camera']);r.view_camera_zoom=d['zoom'];r.view_camera_offset=d['offset']
        s.show_region_ui=False;s.show_region_toolbar=False
        s.show_region_header=True
        s.show_gizmo=d['show_gizmo']
        s.overlay.show_overlays=d['show_overlays']
        with bpy.context.temp_override(area=a,region=next(r for r in a.regions if r.type=='WINDOW')):
            vr=__import__('viewport_regions');settings=vr.state(bpy.context);settings.update(d.get('construction',{}));vr.save(bpy.context,settings)

CENTER_LAYOUTS = {}
MAXIMIZED_LAYOUTS = {}

def join_center(c, keep, remove):
    def center(area):
        return area.x + area.width // 2, area.y + area.height // 2
    with c.temp_override(area=keep):
        result=bpy.ops.screen.area_join(source_xy=center(keep),target_xy=center(remove))
    if result!={'FINISHED'}:
        raise RuntimeError('Could not join center viewports')

def resize_footer_layout(c, main, footer, sides, show_range):
    """Recreate the footer using area joins and splits, without a divider drag."""
    import bottom_strip
    import layout_state
    import right_panel

    for left, area, width in sides:
        if not aligned_neighbors(main,area):
            raise RuntimeError('Side panel does not share the center edge')
        pointer=area.as_pointer()
        space_pointer=area.spaces.active.as_pointer()
        join_center(c,main,area)
        layout_state.TOOLBAR_SPACES.discard(space_pointer)
        right_panel.AREAS.discard(pointer)
        yield
        main,=content(c)

    if not aligned_neighbors(main,footer):
        raise RuntimeError('Timeline does not share the full viewport edge')
    join_center(c,main,footer)
    yield
    main,=content(c)
    desired=(110 if show_range else 89)*(c.preferences.system.ui_scale or 1)
    with c.temp_override(area=main):
        if bpy.ops.screen.area_split(direction='HORIZONTAL',factor=desired/main.height)!={'FINISHED'}:
            raise RuntimeError('Could not recreate the timeline area')
    yield
    footer=min(content(c),key=lambda area:area.y)
    footer.type='CONSOLE'
    footer.spaces.active.show_region_header=False
    bottom_strip.STRIP_SPACES.add(footer.spaces.active.as_pointer())
    c.screen['openxsi_optional_range']=show_range
    main,=content(c)

    for left, _, width in sides:
        fraction=width/main.width
        with c.temp_override(area=main):
            if bpy.ops.screen.area_split(direction='VERTICAL',factor=fraction if left else 1-fraction)!={'FINISHED'}:
                raise RuntimeError('Could not restore the side panel')
        yield
        side,main=sorted(content(c),key=lambda area:area.x,reverse=not left)
        if left:
            space=side.spaces.active
            layout_state.TOOLBAR_SPACES.add(space.as_pointer())
            space.show_region_header=True
            space.show_region_tool_header=False
            space.show_region_toolbar=False
            space.show_region_ui=False
            space.show_gizmo=False
            space.overlay.show_overlays=False
        else:
            with c.temp_override(area=side):
                right_panel.setup(side,resize=False)
    return main


def reset_center_views(c,areas):
    for area,axis in zip(areas,('TOP','CAMERA','FRONT','RIGHT')):
        clean_explorer(c,area)
        area.type='VIEW_3D'
        with override(c,area):
            result=bpy.ops.openxsi.view(axis=axis)
            if result=={'CANCELLED'} and axis=='CAMERA':
                bpy.ops.openxsi.view(axis='PERSP')

def front_render_tree_pair(c, target):
    if c.screen.show_fullscreen or c.screen.get('openxsi_footer_preset','4')!='4':
        return None
    areas=content(c)
    if len(areas)!=4 or target!=areas[2] or target.type!='VIEW_3D':
        return None
    with override(c,target):
        if __import__('xsi_layout').orientation(c)!='Front':
            return None
    neighbor=areas[3]
    if target.x<neighbor.x and abs(target.y-neighbor.y)<=3 and aligned_neighbors(target,neighbor):
        return target,neighbor
    return None


WIDE_DISPLAYS = frozenset({'FCURVES', 'DOPESHEET', 'SPREADSHEET', 'NLA_EDITOR', 'GeometryNodeTree', 'ShaderNodeTree'})
SPANNED_ROWS = {}


def display_row_change(context, target, display):
    if context.screen.show_fullscreen:
        return False
    rows = SPANNED_ROWS.get(context.screen.as_pointer(), {})
    if target.as_pointer() in rows:
        return display not in WIDE_DISPLAYS
    if display not in WIDE_DISPLAYS:
        return False
    panes = content(context)
    if len(panes) != 4 and not rows:
        return False
    return any(other != target and abs(other.y - target.y) <= 3
               and abs(other.height - target.height) <= 3
               and aligned_neighbors(target, other) for other in panes)


def change_display_row(context, target, display, axis=None):
    screen = context.screen
    rows = SPANNED_ROWS.setdefault(screen.as_pointer(), {})
    pointer = target.as_pointer()
    import openxsi_blender
    import xsi_layout
    if pointer in rows:
        split, right, neighbor_state, selected_letter, neighbor_letter = rows[pointer]
        x, y = target.x, target.y
        with context.temp_override(area=target):
            result = bpy.ops.screen.area_split(direction='VERTICAL', factor=split)
        if result != {'FINISHED'}:
            raise RuntimeError('Could not restore the neighboring viewport')
        yield
        pair = sorted((area for area in content(context) if abs(area.y-y)<=3
                       and (area.x >= x-3)), key=lambda area:area.x)
        if len(pair) != 2:
            raise RuntimeError('Could not locate the restored viewport pair')
        chosen, neighbor = (pair[1], pair[0]) if right else pair
        rows.pop(pointer)
        openxsi_blender.LABELS[chosen.as_pointer()] = selected_letter + ' View'
        openxsi_blender.LABELS[neighbor.as_pointer()] = neighbor_letter + ' View'
        restore(neighbor, neighbor_state)
    else:
        neighbor = next(other for other in content(context) if other != target
                        and abs(other.y-target.y)<=3 and abs(other.height-target.height)<=3
                        and aligned_neighbors(target, other))
        right = target.x > neighbor.x
        left = neighbor if right else target
        split = left.width / (target.width + neighbor.width)
        with override(context, target):
            selected_letter = xsi_layout.viewport_letter(context)
        with override(context, neighbor):
            neighbor_letter = xsi_layout.viewport_letter(context)
        state = snapshot(neighbor)
        edge, y = left.x, target.y
        clean_explorer(context, neighbor)
        join_center(context, target, neighbor)
        yield
        chosen = next(area for area in content(context)
                      if abs(area.x-edge)<=3 and abs(area.y-y)<=3)
        rows[chosen.as_pointer()] = (split, right, state, selected_letter, neighbor_letter)
        openxsi_blender.LABELS[chosen.as_pointer()] = selected_letter + ' View'
    with override(context, chosen):
        bpy.ops.openxsi.display(display=display, keep_layout=True)
    if axis:
        with override(context, chosen):
            bpy.ops.openxsi.view(axis=axis)
    redraw(context)

def center_layout(c,count,target=None,preset_name=None,*,shelf=None,reset=False,restore_maximized=False,panel=None,show_range=None,front_render_tree=False,row_display=None,row_axis=None):
    if row_display is not None:
        yield from change_display_row(c,target,row_display,row_axis)
        return
    if c.screen.show_fullscreen:
        raise ValueError('Restore the full-screen viewport first')
    areas=content(c)
    if not areas or len(areas)>4:
        raise ValueError('Center layouts require OpenXSI viewports')
    current=c.screen.get('openxsi_footer_preset','4')
    reflow=shelf is not None or panel is not None or show_range is not None
    if reflow:
        preset_name=current
        count=len(areas)
    elif not reset and preset_name not in {'editor','mixed','1up3down'} and len(areas)==count and current==preset_name:
        return
    if reset and current=='4' and len(areas)==4 and not reflow:
        reset_center_views(c,areas)
        notice(c,'4 center viewports')
        return
    footer=None
    sides=[]
    if show_range is not None:
        import layout_state
        import right_panel
        screen=c.screen
        floor=min(area.y for area in screen.areas)
        footer=next((area for area in screen.areas
                     if area.y==floor and area.type=='CONSOLE'),None)
        if footer is None:
            raise ValueError('No OpenXSI timeline area is available')
        shelf_host=shelf_area(screen)
        other=[area for area in screen.areas
               if area not in areas and area!=footer and area!=shelf_host]
        for side in other:
            if layout_state.is_toolbar(side):
                sides.append((True,side,side.width))
            elif side.type=='PROPERTIES' and (side.as_pointer() in right_panel.AREAS
                                              or screen.get('openxsi_right_panel')):
                sides.append((False,side,side.width))
            else:
                raise ValueError('Range can resize the standard OpenXSI layout only')
        if len(sides)!=len({left for left,_,_ in sides}):
            raise ValueError('Range requires one area per side panel')
        upper=[area for area in screen.areas if area!=footer]
        left=min(area.x for area in upper)
        right=max(area.x+area.width for area in upper)
        if abs(left-footer.x)>3 or abs(right-footer.x-footer.width)>3:
            raise ValueError('Range requires a full-width timeline')
        from bottom_strip import resize_timeline_boundary
        desired=(110 if show_range else 89)*(c.preferences.system.ui_scale or 1)
        if abs(footer.height-desired)>1 and resize_timeline_boundary(c.window,footer,desired):
            yield
        if abs(footer.height-desired)<=2:
            c.screen['openxsi_optional_range']=show_range
            redraw(c)
            return
    key=c.screen.as_pointer()
    explorer=__import__('xsi_explorer')
    def capture(a):
        data=snapshot(a)
        if a.type!='VIEW_3D':return data
        view=a.spaces.active
        data.update(color=view.shading.color_type,local_camera=view.use_local_camera,
                    lock_camera=view.lock_camera)
        state=explorer.state(a)
        if state:
            data['explorer']={k:getattr(state,k) for k in ('expanded','cursor','width','filter','scope','scope_label','focus','offset','lock','track','tree_only')}
        return data
    if front_render_tree:
        pair=front_render_tree_pair(c,target)
        if pair is None:
            return
        saved=[capture(area) for area in areas]
        keep,remove=pair
        clean_explorer(c,remove)
        join_center(c,keep,remove)
        yield
        panes=content(c)
        if len(panes)!=3:
            raise RuntimeError('Render Tree could not span the bottom row')
        CENTER_LAYOUTS[key]=saved
        c.screen['openxsi_footer_preset']='editor'
        bottom=min(panes,key=lambda area:area.y)
        __import__('openxsi_blender').LABELS[bottom.as_pointer()]='C View'
        with override(c,bottom):
            bpy.ops.openxsi.display(display='ShaderNodeTree')
        redraw(c)
        return
    if current=='editor' and len(areas)==3:
        areas=sorted(areas,key=lambda area:(-area.y,area.x))
    current_views=[capture(area) for area in areas]
    if count==1 and len(areas)>1:
        MAXIMIZED_LAYOUTS[key]=current_views
    maximized_views=MAXIMIZED_LAYOUTS.get(key) if restore_maximized else None
    chosen=capture(target) if target in areas else current_views[0]
    if (len(areas)==4 and current=='4') or key not in CENTER_LAYOUTS:
        CENTER_LAYOUTS[key]=current_views[:]
    saved=CENTER_LAYOUTS[key][:]
    if current=='4' or current=='1up3down':
        view_b=current_views[1] if len(current_views)>1 else chosen
    elif current=='mixed':
        view_b=capture(max(areas,key=lambda area:(area.x,area.y)))
    elif current=='editor':
        view_b=capture(max(areas,key=lambda area:(area.y,area.x)))
    else:
        view_b=saved[1] if len(saved)>1 else chosen

    target_pointer=target.as_pointer() if target in areas else None
    __import__('viewport_regions').suspend()
    for area in areas:
        clean_explorer(c,area)

    def split(area,direction,factor=.5):
        with c.temp_override(area=area):
            if bpy.ops.screen.area_split(direction=direction,factor=factor)!={'FINISHED'}:
                raise RuntimeError('Could not split center viewport')

    # These presets share two columns. Split or merge only the affected column.
    reuse = not reflow and current in {'2','3','4','mixed'} and preset_name in {'2','3','4','mixed'}
    if reuse:
        left_edge=min(area.x for area in areas)
        columns=([a for a in areas if a.x==left_edge],[a for a in areas if a.x!=left_edge])
        wanted=(2 if count==4 else 1,2 if count>=3 else 1)
        reuse=all(1<=len(column)<=2 and (len(column)==1 or aligned_neighbors(*column))
                  for column in columns)
    if reuse:
        for column,size in zip(columns,wanted):
            if len(column)==size:continue
            if size==1:
                upper,lower=sorted(column,key=lambda area:-area.y)
                join_center(c,upper,lower)
            else:
                split(column[0],'HORIZONTAL')
            yield
    else:
        # Join only full shared edges so the side panels and footer stay in place.
        while len(areas)>1:
            pairs=[(a,b) for i,a in enumerate(areas) for b in areas[i+1:] if aligned_neighbors(a,b)]
            if not pairs:
                raise ValueError('Center viewports do not form a supported layout')
            keep,remove=next((pair for pair in pairs if any(
                area.as_pointer()==target_pointer for area in pair)),pairs[0])
            if remove.as_pointer()==target_pointer:
                keep,remove=remove,keep
            join_center(c,keep,remove)
            yield
            refreshed=content(c)
            if len(refreshed)!=len(areas)-1:
                raise RuntimeError('Center viewport join did not complete')
            areas=refreshed
        main,=areas
        existing_shelf=shelf_area(c.screen)
        show_shelf=bool(existing_shelf) if shelf is None else shelf
        if existing_shelf and (shelf is False or panel or show_range is not None):
            join_center(c,main,existing_shelf)
            yield
            main,=content(c)
            existing_shelf=None

        if show_range is not None:
            main=yield from resize_footer_layout(c,main,footer,sides,show_range)

        if panel:
            import layout_state, right_panel
            left=panel=='module'
            prop='openxsi_optional_'+panel
            side=next((a for a in c.screen.areas if layout_state.is_toolbar(a)),None) if left else next(
                (a for a in c.screen.areas if a.type=='PROPERTIES' and a.as_pointer() in right_panel.AREAS),None)
            if not side and not left and c.screen.get('openxsi_right_panel'):
                side=next((a for a in c.screen.areas if a.type=='PROPERTIES' and a not in content(c)),None)
            if side:
                c.screen[prop+'_width']=side.width
                space_pointer=side.spaces.active.as_pointer()
                area_pointer=side.as_pointer()
                join_center(c,main,side)
                yield
                layout_state.TOOLBAR_SPACES.discard(space_pointer)
                right_panel.AREAS.discard(area_pointer)
                c.screen[prop]=False
                if not left:
                    c.screen['openxsi_right_panel']=False
                main,=content(c)
            else:
                scale=c.preferences.system.ui_scale or 1
                width=c.screen.get(prop+'_width',(106 if left else 166)*scale)
                fraction=min(.35,width/main.width)
                split(main,'VERTICAL',fraction if left else 1-fraction)
                yield
                side=(min if left else max)(content(c),key=lambda area:area.x)
                if left:
                    side.type='VIEW_3D'
                    space=side.spaces.active
                    layout_state.TOOLBAR_SPACES.add(space.as_pointer())
                    space.show_region_header=True
                    space.show_region_tool_header=False
                    space.show_region_toolbar=False
                    space.show_region_ui=False
                    space.show_gizmo=False
                    space.overlay.show_overlays=False
                else:
                    with c.temp_override(area=side):
                        right_panel.setup(side,resize=False)
                c.screen[prop]=True
                main,=content(c)

        if show_shelf and not existing_shelf:
            scale=c.preferences.system.ui_scale or 1
            split(main,'HORIZONTAL',max(.6,1-62*scale/main.height))
            yield
            shelf_host=max(content(c),key=lambda area:area.y)
            shelf_host.type='CONSOLE'
            shelf_host.spaces.active.show_region_header=False
            main,=content(c)
        c.screen['openxsi_optional_shelf']=show_shelf

        if preset_name=='editor':
            split(main,'HORIZONTAL')
            yield
            split(max(content(c),key=lambda area:area.y),'VERTICAL')
            yield
        elif preset_name=='1up3down':
            split(main,'HORIZONTAL')
            yield
            split(min(content(c),key=lambda a:a.y),'VERTICAL',1/3)
            yield
            floor=min(a.y for a in content(c))
            split(max((a for a in content(c) if a.y==floor),key=lambda a:a.x),'VERTICAL')
            yield
        else:
            if count>=2:
                split(main,'VERTICAL')
                yield
            if count>=3:
                split(max(content(c),key=lambda a:a.x),'HORIZONTAL')
                yield
            if count==4:
                split(min(content(c),key=lambda a:a.x),'HORIZONTAL')
                yield
    areas=content(c)
    if len(areas)!=count:
        raise RuntimeError(f'Expected {count} center viewports, found {len(areas)}')
    labels=__import__('openxsi_blender').LABELS
    slots={2:(0,1),3:(0,1,3),4:(0,1,2,3)}
    states=[chosen] if count==1 else [saved[i] if i<len(saved) else chosen for i in slots[count]]
    if preset_name=='editor' and count==3:
        bottom=min(areas,key=lambda area:area.y)
        areas=sorted((a for a in areas if a!=bottom),key=lambda area:area.x)+[bottom]
    if preset_name in {'mixed','editor'} and count==3:
        states[1]=view_b
    if reflow:
        states=current_views
    if maximized_views and len(maximized_views)==count:
        states=maximized_views
    if preset_name=='editor' and not reflow and not maximized_views:
        states[2]={'type':workflow_editor(c.scene.openxsi_workflow)}
    c.screen['openxsi_footer_preset']=preset_name or str(count)
    for i,(area,data) in enumerate(zip(areas,states)):
        labels[area.as_pointer()]='ABCD'[i]+' View'
        restore(area,data)
        if area.type!='VIEW_3D':
            if preset_name=='editor' and i==2:
                area.spaces.active.show_region_header=True
                if area.ui_type=='ShaderNodeTree':
                    __import__('render_tree').prepare_pane(c,area)
            continue
        view=area.spaces.active
        view.shading.color_type=data['color']
        view.use_local_camera=data['local_camera']
        view.lock_camera=data['lock_camera']
        if 'explorer' in data:
            with override(c,area):
                bpy.ops.openxsi.xsi_explorer('INVOKE_DEFAULT',tree_only=data['explorer'].get('tree_only',False))
                state=explorer.state(area)
                if state:
                    for attr,value in data['explorer'].items():
                        setattr(state,attr,value)
                    explorer.preview(c,state,c.scene.objects.get(state.focus))
                    view.shading.type=data['shading']
                    view.shading.color_type=data['color']
    if preset_name in {'mixed','editor'} and not reflow and not maximized_views:
        left,upper,lower=areas
        left.type='VIEW_3D'
        if preset_name=='editor':
            clean_explorer(c,left)
            clean_explorer(c,upper)
            with override(c,upper):
                if upper.spaces.active.region_3d.view_perspective!='CAMERA':
                    bpy.ops.openxsi.view(axis='CAMERA')
                upper.spaces.active.shading.type='SOLID'
        if not explorer.state(left):
            with override(c,left):
                bpy.ops.openxsi.xsi_explorer('INVOKE_DEFAULT',tree_only=preset_name=='editor')
        if preset_name=='mixed':
            state=explorer.state(left)
            if state:
                state.scope=[]
                state.scope_label='Scene Root'
            with override(c,lower):
                bpy.ops.openxsi.view(axis='PERSP')
    if reset:reset_center_views(c,areas)
    if preset_name=='1up3down' and not reflow:
        __import__('xsi_layout').LAST_VIEW=areas[3].spaces.active.as_pointer()
    if restore_maximized:
        MAXIMIZED_LAYOUTS.pop(key,None)
    notice(c,f'{count} center viewport'+('s' if count!=1 else ''))

def workflow_editor(workflow):
    if workflow in {'ICE','Simulate'}:
        return 'GeometryNodeTree'
    if workflow=='Animate':
        return 'FCURVES'
    return 'ShaderNodeTree'


def aligned_neighbors(a,b):
    def close(x,y):
        return abs(x-y)<=3
    return (
        close(a.y,b.y) and close(a.height,b.height)
        and (close(a.x+a.width,b.x) or close(b.x+b.width,a.x))
    ) or (
        close(a.x,b.x) and close(a.width,b.width)
        and (close(a.y+a.height,b.y) or close(b.y+b.height,a.y))
    )


LAYOUT_TRANSITIONS = set()
LAYOUT_STEP_INTERVAL = .01
LAYOUT_REVEAL_INTERVAL = .025

def request_center_layout(c,count,target,preset_name=None,**options):
    window,screen=c.window,c.screen
    window_pointer=window.as_pointer()
    key=screen.as_pointer()
    if key in LAYOUT_TRANSITIONS:
        return
    started=time.perf_counter()
    steps=None
    release=None
    if not bpy.app.background:
        try:
            release=__import__('layout_preview').hold_frame(window)
        except Exception:
            traceback.print_exc()
    if release is not None:
        # The frame is temporary even if Blender closes or changes the layout.
        bpy.app.timers.register(release,first_interval=4)
    capture_ms=(time.perf_counter()-started)*1000
    LAYOUT_TRANSITIONS.add(key)

    def advance():
        nonlocal steps
        live_window=None
        continuing=False
        try:
            live_window=next((candidate for candidate in bpy.context.window_manager.windows
                              if candidate.as_pointer()==window_pointer),None)
            if live_window and live_window.screen.as_pointer()==key:
                with bpy.context.temp_override(window=live_window,area=None,region=None):
                    if steps is None:
                        steps=center_layout(bpy.context,count,target,preset_name,**options)
                    next(steps)
                continuing=True
                # Let Blender refresh its area geometry between topology changes.
                return LAYOUT_STEP_INTERVAL
        except StopIteration:
            pass
        except Exception as exc:
            traceback.print_exc()
            if live_window:
                with bpy.context.temp_override(window=live_window,area=None,region=None):
                    notice(bpy.context,f'Layout change failed: {exc}')
        finally:
            if not continuing:
                LAYOUT_TRANSITIONS.discard(key)
                elapsed=(time.perf_counter()-started)*1000
                action=panel_name if (panel_name:=options.get('panel')) else next(
                    (label for field,label in (('show_range','range'),('shelf','shelf')) if field in options),
                    preset_name or str(count))
                print(f'OpenXSI layout {action}: {elapsed:.0f} ms through layout update ({capture_ms:.0f} ms frame capture)',flush=True)
                if release is not None:
                    if live_window:
                        for area in live_window.screen.areas:
                            area.tag_redraw()
                    if bpy.app.timers.is_registered(release):
                        bpy.app.timers.unregister(release)
                        bpy.app.timers.register(release,first_interval=LAYOUT_REVEAL_INTERVAL)
        return None

    bpy.app.timers.register(advance,first_interval=LAYOUT_STEP_INTERVAL)

def action(c,key):
    if key in {'1','2','3','4'}:
        request_center_layout(c,int(key),target(c),key,reset=key=='4')
        record('bpy.ops.openxsi.footer_action(action='+repr(key)+')')
        return
    if key in {'mixed','editor','1up3down'}:
        request_center_layout(c,4 if key=='1up3down' else 3,target(c),key)
        record('bpy.ops.openxsi.footer_action(action='+repr(key)+')')
        return
    if key=='script':script_editor(c);return
    if key=='debug':bpy.ops.openxsi.batch_view('INVOKE_DEFAULT',command='DEBUG');return
    if key=='shelf':
        request_center_layout(c,len(content(c)),target(c),shelf=shelf_area(c.screen) is None)
        record("bpy.ops.openxsi.footer_action(action='shelf')")
        return
    if key in {'left','right'}:
        request_center_layout(c,len(content(c)),target(c),panel={'left':'module','right':'mcp'}[key])
        record('bpy.ops.openxsi.footer_action(action='+repr(key)+')')
        return
    if key=='range':
        prop='openxsi_optional_range'
        show=not c.screen.get(prop,True)
        if bpy.app.background:
            c.screen[prop]=show
        else:
            request_center_layout(c,len(content(c)),target(c),show_range=show)
        record("bpy.ops.openxsi.footer_action(action='range')")
        if c.area and c.area.type=='CONSOLE':
            c.area.tag_redraw()
        return
    raise ValueError(f'Unknown footer action: {key}')


class OPENXSI_OT_footer_action(bpy.types.Operator):
    bl_idname='openxsi.footer_action';bl_label='Bottom Panel / Layout Preset'
    action:bpy.props.StringProperty()
    def execute(self,c):
        try:
            if self.action=='maximize':
                count=len(content(c))
                if count>1:
                    c.screen['openxsi_previous_view_count']=count
                    c.screen['openxsi_previous_view_preset']=c.screen.get('openxsi_footer_preset',str(count))
                if count==1:
                    request_center_layout(c,c.screen.get('openxsi_previous_view_count',4),c.area,c.screen.get('openxsi_previous_view_preset','4'),restore_maximized=True)
                else:
                    request_center_layout(c,1,c.area)
            else:action(c,self.action)
        except Exception as exc:notice(c,str(exc));self.report({'WARNING'},str(exc));return {'CANCELLED'}
        return {'FINISHED'}
class OPENXSI_OT_command_run(bpy.types.Operator):
    bl_idname='openxsi.command_run';bl_label='Execute OpenXSI Command';bl_options={'REGISTER','UNDO'}
    command:bpy.props.StringProperty()
    def execute(self,c):
        try:execute(c,self.command)
        except Exception as exc:notice(c,type(exc).__name__+': '+str(exc));self.report({'WARNING'},str(exc))
        return {'FINISHED'}
class OPENXSI_OT_command_recall(bpy.types.Operator):
    bl_idname='openxsi.command_recall';bl_label='Recall Command (Enter to Execute)'
    command:bpy.props.StringProperty()
    def execute(self,c):
        global DRAFT
        DRAFT=self.command;redraw(c);return {'FINISHED'}
class OPENXSI_MT_command_history(bpy.types.Menu):
    bl_label='Recent Commands - recall, then Enter to execute'
    def draw(self,c):
        if not HISTORY:self.layout.label(text='No commands in this session')
        for cmd in reversed(HISTORY):self.layout.operator('openxsi.command_recall',text=cmd[:120],translate=False).command=cmd
class OPENXSI_OT_command_edit(bpy.types.Operator):
    bl_idname='openxsi.command_edit';bl_label='Edit Command';bl_options={'INTERNAL','BLOCKING'}
    def invoke(self,c,event):
        global EDITING,CURSOR,SELECTED
        if EDITING:return {'CANCELLED'}
        EDITING=True;self.original=DRAFT;self.pos=len(DRAFT);self.select=False;self.index=len(HISTORY);CURSOR=self.pos;SELECTED=False
        if event.type=='TEXTINPUT' and event.unicode:self.insert(event.unicode);CURSOR=self.pos
        c.window_manager.modal_handler_add(self);redraw(c);return {'RUNNING_MODAL'}
    def finish(self,c):
        global EDITING
        EDITING=False;redraw(c)
    def cancel(self,c):self.finish(c)
    def insert(self,value):
        global DRAFT
        if self.select:DRAFT='';self.pos=0;self.select=False
        value=value.replace('\r',' ').replace('\n',' ')[:8192-len(DRAFT)]
        DRAFT=DRAFT[:self.pos]+value+DRAFT[self.pos:];self.pos+=len(value)
    def modal(self,c,e):
        global DRAFT,CURSOR,SELECTED
        if e.type=='ESC' and e.value=='PRESS':DRAFT=self.original;self.finish(c);return {'CANCELLED'}
        if e.type in {'RET','NUMPAD_ENTER'} and e.value=='PRESS':
            self.finish(c);bpy.ops.openxsi.command_run('EXEC_DEFAULT',True,command=DRAFT);return {'FINISHED'}
        if e.type in {'LEFTMOUSE','RIGHTMOUSE','MIDDLEMOUSE'} and e.value=='PRESS':
            self.finish(c);return {'FINISHED'}
        if e.value=='PRESS' or e.type=='TEXTINPUT':
            if e.ctrl and e.type=='A':self.select=True
            elif e.ctrl and e.type in {'C','X'}:
                if self.select:
                    c.window_manager.clipboard=DRAFT
                    if e.type=='X':DRAFT='';self.pos=0;self.select=False
            elif e.ctrl and e.type=='V':self.insert(c.window_manager.clipboard)
            elif e.type in {'UP_ARROW','DOWN_ARROW'}:
                self.index=max(0,min(len(HISTORY),self.index+(-1 if e.type=='UP_ARROW' else 1)));DRAFT=HISTORY[self.index] if self.index<len(HISTORY) else self.original;self.pos=len(DRAFT);self.select=False
            elif e.type in {'LEFT_ARROW','RIGHT_ARROW','HOME','END'}:
                self.pos={'LEFT_ARROW':max(0,self.pos-1),'RIGHT_ARROW':min(len(DRAFT),self.pos+1),'HOME':0,'END':len(DRAFT)}[e.type];self.select=False
            elif e.type in {'BACK_SPACE','DEL'}:
                if self.select:DRAFT='';self.pos=0;self.select=False
                elif e.type=='BACK_SPACE' and self.pos:DRAFT=DRAFT[:self.pos-1]+DRAFT[self.pos:];self.pos-=1
                elif e.type=='DEL':DRAFT=DRAFT[:self.pos]+DRAFT[self.pos+1:]
            elif not(e.ctrl or e.alt or e.oskey) and e.unicode:self.insert(e.unicode)
            CURSOR=self.pos;SELECTED=self.select;redraw(c)
        return {'RUNNING_MODAL'}
class OPENXSI_OT_status_pointer(bpy.types.Operator):
    bl_idname='openxsi.status_pointer';bl_label='Mouse Status';bl_options={'INTERNAL'}
    @classmethod
    def poll(cls,c):return c.screen and c.screen.get('openxsi_left_toolbar',False)
    def invoke(self,c,e):
        global LAST_AREA,HINTS
        import layout_state
        prev_hints=HINTS
        if c.area and c.area.type=='VIEW_3D' and not layout_state.is_toolbar(c.area):
            LAST_AREA=c.area.as_pointer()
            left='L  Select '+({'EDIT_MESH':'components','POSE':'bones'}.get(c.mode,'objects'))
            HINTS=(left,'M  Pan' if e.shift else ('M  Zoom' if e.ctrl else 'M  Orbit'),'R  Context menu')
        elif c.area:
            LAST_AREA=c.area.as_pointer()
            import ice_tree
            if ice_tree.active(c):
                ice_tree.pointer_hints(c,c.area,e)
            else:
                HINTS=('L  Editor action','M  Pan editor','R  Context menu')
        if HINTS!=prev_hints:redraw(c)
        return {'PASS_THROUGH'}

def observe():
    global LAST_OPERATOR
    if bpy.app.background:return None
    ops=bpy.context.window_manager.operators
    if ops:
        op=ops[-1];ptr=op.as_pointer()
        if ptr!=LAST_OPERATOR:
            LAST_OPERATOR=ptr;name=op.bl_idname
            ignore=('OPENXSI_OT_command_','OPENXSI_OT_footer_','OPENXSI_OT_status_','OPENXSI_OT_bottom_','SCREEN_OT_','WM_OT_')
            if '_OT_' in name and not name.startswith(ignore) and not EDITING:
                module,identifier=name.split('_OT_',1)
                try:
                    args=op.as_keywords();parts=[]
                    for key,value in args.items():
                        if isinstance(value,(bool,int,float,str,tuple,list,set)) and len(repr(value))<600:parts.append(key+'='+repr(value))
                    record('bpy.ops.'+module.lower()+'.'+identifier+'('+', '.join(parts)+')')
                except Exception:pass
    return .6

CLASSES=(OPENXSI_OT_footer_action,OPENXSI_OT_command_run,OPENXSI_OT_command_recall,OPENXSI_MT_command_history,OPENXSI_OT_command_edit,OPENXSI_OT_status_pointer)
def register():
    for cls in CLASSES:bpy.utils.register_class(cls)
    if not bpy.app.background:bpy.app.timers.register(observe,first_interval=5)
    if not bpy.app.background:
        kc=bpy.context.window_manager.keyconfigs.user;km=kc.keymaps.get('User Interface') or kc.keymaps.new(name='User Interface',space_type='EMPTY',region_type='WINDOW')
        item=km.keymap_items.new('openxsi.status_pointer','MOUSEMOVE','ANY',head=True);KEYMAPS.append((km,item))
def unregister():
    if bpy.app.timers.is_registered(observe):bpy.app.timers.unregister(observe)
    for km,item in KEYMAPS:km.keymap_items.remove(item)
    KEYMAPS.clear()
    for cls in reversed(CLASSES):bpy.utils.unregister_class(cls)
