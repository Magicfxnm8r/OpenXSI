"""Opt-in startup check in a disposable factory-startup process."""
import bpy, pathlib, runpy, json, time
root = pathlib.Path(__file__).resolve().parent
started = time.monotonic()
scratch=root/'profile'/'desktop-temp'
scratch.mkdir(parents=True,exist_ok=True)
bpy.context.preferences.filepaths.temporary_directory=str(scratch)
bpy.context.preferences.filepaths.file_preview_type='NONE'
runpy.run_path(str(root/'bootstrap.py'), run_name='__main__')

def prepare_dialog_fixture():
    bpy.ops.mesh.primitive_cube_add()
    obj=bpy.context.object
    obj.shape_key_add(name='Basis');obj.shape_key_add(name='Dialog Shape')
    obj.data.materials.append(bpy.data.materials.new('Dialog Material'))
    obj.vertex_groups.new(name='Dialog Weight')
    return None
bpy.app.timers.register(prepare_dialog_fixture,first_interval=3)

def exercise_popup():
    import openxsi_blender,layout_state,menu_equivalents
    if openxsi_blender.bl_info['version'][1]<84:return None
    area=next(area for area in bpy.context.screen.areas if layout_state.is_toolbar(area))
    region=next(region for region in area.regions if region.type=='WINDOW')
    recipes=list(menu_equivalents.RECIPES.values())
    key='Property' # Includes the three new property inspectors.
    popup_check['key']=key
    with bpy.context.temp_override(area=area,region=region):
        bpy.ops.openxsi.left_menu('INVOKE_DEFAULT',key=key,anchor_x=area.x+area.width,anchor_y=region.y+region.height)
    return None
bpy.app.timers.register(exercise_popup,first_interval=4)

popup_check={'passed':False}
def verify_popup_before_dialog():
    import left_menu
    assert left_menu.ACTIVE is not None,'Popup did not open'
    panel=left_menu.ACTIVE.panels[0]
    assert panel['width']<=bpy.context.window.width-2
    assert 0<=panel['top']-panel['height'] and panel['top']<=bpy.context.window.height
    popup_check['passed']=True
    bpy.ops.screen.screenshot(filepath=str(root/'validation'/'property-menu.png'))
    return None
bpy.app.timers.register(verify_popup_before_dialog,first_interval=4.75)

dialog_check = {'requested':False}
def exercise_new_dialog():
    import menu_equivalents,layout_state
    recipes=list(menu_equivalents.RECIPES.values())
    if not recipes:return None
    r=recipes[-1]
    dialog_kinds={'INSPECT','GROUP_NEW','PARENT_NEW','CLUSTER_NEW','WEIGHT_MAP','COLOR_ATTRIBUTE','ANNOTATION'}
    if r['kind'] not in dialog_kinds:return None
    area=next(iter(layout_state.views(bpy.context.screen)))
    with bpy.context.temp_override(area=area,region=next(x for x in area.regions if x.type=='WINDOW')):
        if menu_equivalents.available(r,bpy.context):
            result=bpy.ops.openxsi.menu_equivalent('INVOKE_DEFAULT',command=r['path'])
            assert result=={'RUNNING_MODAL'},(r['path'],result)
            dialog_check.update(requested=True,path=r['path'])
    return None
bpy.app.timers.register(exercise_new_dialog,first_interval=5)

def exercise_batch30_dialog():
    import layout_state
    area=next(iter(layout_state.views(bpy.context.screen)))
    with bpy.context.temp_override(area=area,region=next(r for r in area.regions if r.type=='WINDOW')):
        result=bpy.ops.openxsi.interface_batch30('INVOKE_DEFAULT',command='Property/Render Map')
        assert result=={'RUNNING_MODAL'},result
        dialog_check.update(requested=True,path='Property/Render Map')
    return None
bpy.app.timers.register(exercise_batch30_dialog,first_interval=5.5)

def capture_batch30_dialog():
    bpy.ops.screen.screenshot(filepath=str(root/'validation'/'render-map-dialog.png'))
    return None
bpy.app.timers.register(capture_batch30_dialog,first_interval=6.5)
def finish():
    try:
        areas = [area.type for area in bpy.context.screen.areas]
        assert areas.count('VIEW_3D') >= 4, areas
        assert hasattr(bpy.types, 'OPENXSI_PT_blender_trial')
        import openxsi_blender
        result = {'passed':True,'version':list(openxsi_blender.bl_info['version']),'blender':bpy.app.version_string,'areas':areas,'elapsed_seconds':time.monotonic()-started,'manual_visual_review':False}
        result['new_command_dialog']=dialog_check
        if openxsi_blender.bl_info['version'][1]>=84:
            import left_menu
            assert popup_check['passed'],'Popup was not verified before opening the command dialog'
            result['popup_draw_check']=True
            result['popup_key']=popup_check.get('key')
            if left_menu.ACTIVE is not None:left_menu.ACTIVE.finish(bpy.context)
        (root/'desktop-results.json').write_text(json.dumps(result,indent=2))
        print('OPEN_XSI_DESKTOP_PASS',result,flush=True)
    except Exception as error:
        (root/'desktop-results.json').write_text(json.dumps({'passed':False,'error':str(error)}))
        raise
    finally:
        bpy.ops.wm.quit_blender()
bpy.app.timers.register(finish, first_interval=8)
