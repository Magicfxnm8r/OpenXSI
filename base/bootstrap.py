import bpy, sys, pathlib, traceback
root=pathlib.Path(__file__).resolve().parent
sys.path.insert(0,str(root))
import openxsi_blender
openxsi_blender.register()
bpy.context.preferences.view.show_splash=False

def prepare_factory_scene():
    """Only used by the isolated factory-startup launcher, never on file load."""
    bpy.context.scene.frame_start=1;bpy.context.scene.frame_end=100
    if bpy.context.view_layer.name=='ViewLayer':bpy.context.view_layer.name='Default_Pass'
    cube=bpy.data.objects.get('Cube')
    if cube is not None and cube.type=='MESH':
        mesh=cube.data
        bpy.data.objects.remove(cube,do_unlink=True)
        if mesh.users==0:bpy.data.meshes.remove(mesh)
    # This path only runs for factory startup; never migrate cameras on file load.
    import camera_rig
    camera_rig.create_default(bpy.context)
    # Factory-only viewport hiding preserves rendering and camera evaluation.
    for obj in bpy.context.scene.objects:
        if obj.get('openxsi_camera_role') in {'ROOT','CAMERA','INTEREST'}:obj.hide_set(True)
    # The startup light has real emission nodes behind its Explorer shader.
    for obj in bpy.context.scene.objects:
        if obj.type=='LIGHT':
            obj.hide_set(True);__import__('light_properties').initialize_default(obj)


def configure():
    try:
        openxsi_blender.prepare_layout()
        bpy.context.preferences.view.show_splash=False
        bpy.context.preferences.use_preferences_save=False
        import xsi_layout
        theme=root/'themes'/('Softimage_XSI_B530.xml' if bpy.app.version >= (5,3,0) else 'Softimage_XSI_B520.xml')
        if theme.exists():
            bpy.ops.script.execute_preset(filepath=str(theme),menu_idname='USERPREF_MT_interface_theme_presets')
            xsi_layout.repair_after_load()
        else:xsi_layout.apply_softimage_menu_theme()
        xsi_layout.apply_softimage_menu_theme()
        prepare_factory_scene()
        __import__('project_manager').startup()
        print('OpenXSI: registered; four-view layout scheduled',flush=True)
    except Exception:
        traceback.print_exc()
    return None
bpy.app.timers.register(configure,first_interval=1.)

