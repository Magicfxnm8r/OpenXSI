import bpy, sys, pathlib, traceback, os
root=pathlib.Path(__file__).resolve().parent
base=root/'base'
shared_userdata=root.parents[2]/'user-data' if len(root.parents)>2 else None
default_reg=(shared_userdata/'projects.json') if (shared_userdata and shared_userdata.is_dir()) else (root/'profile'/'projects.json')
os.environ.setdefault('OPENXSI_PROJECT_REGISTRY',str(default_reg))
sys.path.insert(0,str(base))
sys.path.insert(0,str(root))
import workspace_switch
workspace_switch.before_registration()
import openxsi_blender
from menu_system import CATALOG
CATALOG['View/General'] = [
    'XSI Explorer' if item == 'Explorer' else item
    for item in CATALOG['View/General']
]
__import__('primitive_names').install()
openxsi_blender.register()
__import__('creation_properties_window').register()
__import__('basic_emission').register(__import__('menu_system'))
__import__('particle_cache_window').register(__import__('menu_system'))
__import__('particle_force_window').register(__import__('menu_system'))
__import__('point_cloud_options').register(__import__('menu_system'))
__import__('live_primitive_properties').register(__import__('menu_system'))
__import__('model_presets').register(__import__('menu_system'))
__import__('material_presets').register(__import__('menu_system'))
__import__('null_interaction').register(__import__('menu_system'))
__import__('object_settings').register()
__import__('softimage_submenus').register()
__import__('rigging_ppg').register()
__import__('menu_parity').register()
__import__('openxsi_docs').register()
__import__('generic_ppg').register()
__import__('render_region').register()
__import__('softimage_editors').register()
__import__('geom_approx_ppg').register()
__import__('preferences_ppg').register()
__import__('softimage_keymap_ext').register()
__import__('component_manip').register()
__import__('object_pivot').register()
from footer_controls import OPENXSI_OT_footer_action
bpy.utils.register_class(OPENXSI_OT_footer_action)
__import__('right_tabs_ext').install()
__import__('scene_command_history').register()
workspace_switch.register()
__import__('animation_viewport').register()
__import__('play_control').register()
__import__('ice_tree').register()
__import__('scn_fabric_particles').register()
__import__('ice_workflows').register()
__import__('simulate_ice_parity').refresh_menu_mappings()
__import__('hair_ops_pro').refresh_menu_mappings()
bpy.context.preferences.view.show_splash=False


@bpy.app.handlers.persistent
def _enable_cycles_gpu(_scene=None):
    try:
        import render_preview as _rp
        backend, gpus = _rp.ensure_cycles_gpu()
        if gpus:
            print(f'OpenXSI: Cycles {backend} enabled ({len(gpus)}x {gpus[0]})', flush=True)
    except Exception:
        pass


_enable_cycles_gpu()
if _enable_cycles_gpu not in bpy.app.handlers.load_post:
    bpy.app.handlers.load_post.append(_enable_cycles_gpu)


def prepare_factory_scene():
    """Only used by the isolated factory-startup launcher, never on file load."""
    if bpy.data.filepath: return
    bpy.context.scene.frame_start=1;bpy.context.scene.frame_end=100
    if bpy.context.view_layer.name=='ViewLayer':bpy.context.view_layer.name='Default_Pass'
    cube=bpy.data.objects.get('Cube')
    if cube is not None and cube.type=='MESH':
        mesh=cube.data
        bpy.data.objects.remove(cube,do_unlink=True)
        if mesh.users==0:bpy.data.meshes.remove(mesh)
    import camera_rig
    camera_rig.create_default(bpy.context)
    for obj in bpy.context.scene.objects:
        if obj.get('openxsi_camera_role') in {'ROOT','CAMERA','INTEREST'}:obj.hide_set(True)
    for obj in bpy.context.scene.objects:
        if obj.type=='LIGHT':
            obj.hide_set(True);__import__('light_properties').initialize_default(obj)


def configure():
    try:
        openxsi_blender.prepare_layout()
        bpy.context.preferences.view.show_splash=False
        bpy.context.preferences.use_preferences_save=False
        __import__('workspace_theme').apply_openxsi(reversible=True)
        prepare_factory_scene()
        __import__('project_manager').startup()
        print('OpenXSI: registered; four-view layout scheduled',flush=True)
    except Exception:
        traceback.print_exc()
    return None
if '--blender-first' in sys.argv:
    bpy.context.preferences.use_preferences_save=False
else:
    bpy.app.timers.register(configure,first_interval=1.)
