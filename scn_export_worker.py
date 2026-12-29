# Runs inside the Softimage 2015 SP2 batch worker (Python 2).
import json,os,sys,traceback
sys.path.insert(0,os.environ['OPENXSI_SCN_MODULES'])

Application.OpenScene(os.environ['OPENXSI_SCN_SOURCE'], False)
# Switch to a pass without partition material overrides before FBXExport and base
# material metadata capture so objects export with their true local/scene materials
# (e.g. 'chrome' on 'grid') instead of a matte pass's partition override.
orig_pass_name = ''
temp_base_pass = None
try:
    orig_pass_name = str(Application.GetValue('Passes.current'))
except Exception:
    orig_pass_name = ''
try:
    clean_pass = None
    for _p in Application.ActiveProject.ActiveScene.Passes:
        has_mat_override = False
        try:
            for _part in _p.Partitions:
                for _prop in _part.Properties:
                    if str(_prop.Type).lower() == 'material':
                        has_mat_override = True
                        break
                if has_mat_override:
                    break
        except Exception:
            pass
        if not has_mat_override:
            clean_pass = _p
            break
    if clean_pass is None:
        try:
            temp_base_pass = Application.CreatePass('', 'OpenXSI_BaseMatTemp')
            clean_pass = temp_base_pass
        except Exception:
            clean_pass = None
    if clean_pass is not None:
        Application.SetCurrentPass(clean_pass.FullName)
except Exception:
    traceback.print_exc()

# The installed exporter remembers these options across sessions.
Application.FBXExportSelection(False)
Application.FBXExportCameras(True)
Application.FBXExportLights(True)
fbx = os.environ['OPENXSI_SCN_FBX']
Application.FBXExport(fbx)
if not os.path.isfile(fbx) or not os.path.getsize(fbx):
    raise RuntimeError('Softimage did not export an FBX scene')
with open(fbx + '.ready', 'w') as receipt:
    receipt.write('FBX export finished\n')

sys.path.insert(0,os.environ['OPENXSI_SCN_OVERLAY'])
# Collect base material metadata while still on the clean (non-overridden) pass.
base_metadata = None
try:
    import scn_metadata_worker
    scn_metadata_worker.Application = Application
    base_metadata = scn_metadata_worker.collect()
except Exception:
    traceback.print_exc()

# Restore original pass (and remove temporary clean pass if created) before capturing passes.
try:
    if orig_pass_name:
        Application.SetCurrentPass(orig_pass_name)
    if temp_base_pass is not None:
        Application.DeleteObj(temp_base_pass)
except Exception:
    traceback.print_exc()
try:
    import scn_camera_capture
    scn_camera_capture.capture_cameras(Application, fbx + '.cameras.json')
except Exception:
    traceback.print_exc()
try:
    import scn_anim_capture
    scn_anim_capture.capture_rotations(Application, fbx + '.anim.json')
except Exception:
    traceback.print_exc()
try:
    import scn_skeleton_capture
    scn_skeleton_capture.capture_skeletons(Application, fbx + '.skel.json')
except Exception:
    traceback.print_exc()
try:
    import scn_ice_inventory
    scn_ice_inventory.capture(Application.ActiveSceneRoot, fbx + '.ice.json')
except Exception:
    traceback.print_exc()
try:
    import scn_pass_capture
    scn_pass_capture.write_passes(Application,os.environ['OPENXSI_SCN_SOURCE'],os.environ['OPENXSI_SCN_FBX']+'.passes.json')
except Exception:
    import traceback
    traceback.print_exc()

try:
    import scn_metadata_worker
    scn_metadata_worker.Application = Application
    metadata = base_metadata if base_metadata is not None else scn_metadata_worker.collect()
    roots = Application.ActiveSceneRoot
    def hierarchy(parent):
        for child in parent.Children:
            yield {'name': child.FullName, 'parent': parent.FullName, 'type': str(child.Type)}
            for entry in hierarchy(child):
                yield entry
    try:
        metadata['hierarchy'] = list(hierarchy(roots))
    except Exception:
        traceback.print_exc()
    try:
        if roots.HasMixer():
            mixer = roots.Mixer
            metadata['mixer'] = {
                'tracks': [{'name': track.Name, 'clips': [clip.Name for clip in track.Clips]}
                           for track in mixer.Tracks],
                'sources': [item.Name for item in roots.Sources],
            }
    except Exception:
        traceback.print_exc()
    try:
        lib_mats = []
        mat_lib_map = {}
        primary_lib = 'DefaultLib'
        seen_names = set(e.get('name', '') for e in metadata.get('materials', {}).values())
        for lib in Application.ActiveProject.ActiveScene.MaterialLibraries:
            lib_name = str(lib.Name)
            if primary_lib == 'DefaultLib' and lib_name:
                primary_lib = lib_name
            for mat in lib.Items:
                m_name = str(mat.Name)
                mat_lib_map[m_name] = lib_name
                if m_name in seen_names:
                    continue
                seen_names.add(m_name)
                nodes = {}
                root = scn_metadata_worker.graph(mat, nodes)
                lib_mats.append({'library': lib_name, 'name': m_name, 'root': root, 'nodes': nodes, 'objects': []})
        # Tag every assigned material entry with its Softimage MaterialLibrary name too
        for entry in metadata.get('materials', {}).values():
            m_name = str(entry.get('name', ''))
            if m_name in mat_lib_map:
                entry['library'] = mat_lib_map[m_name]
            elif 'Sources.Materials.' in str(entry.get('root', '')):
                parts = str(entry.get('root', '')).split('.')
                if len(parts) >= 3:
                    entry['library'] = parts[2]
            else:
                entry['library'] = primary_lib
        metadata['library_materials'] = lib_mats
        metadata['material_libraries'] = mat_lib_map
        metadata['primary_library'] = primary_lib
    except Exception:
        traceback.print_exc()
    try:
        clips_out = []
        for clip in Application.ActiveProject.ActiveScene.ImageClips:
            c_name = str(clip.Name)
            src_path = ''
            try:
                src_path = str(clip.Source.FileName.Value)
            except Exception:
                try:
                    src_path = str(clip.GetFileName())
                except Exception:
                    src_path = ''
            rec = {'name': c_name, 'file_path': src_path}
            for attr, key in (('RenderColorProfile', 'color_profile'), ('Exposure', 'exposure'), ('DisplayGamma', 'display_gamma')):
                try:
                    p_obj = clip.Parameters(attr)
                    if p_obj is not None:
                        rec[key] = p_obj.Value
                except Exception:
                    pass
            clips_out.append(rec)
        metadata['image_clips'] = clips_out
    except Exception:
        traceback.print_exc()
    with open(fbx + '.json.partial', 'w') as stream:
        json.dump(metadata, stream, indent=2)
    os.rename(fbx + '.json.partial', fbx + '.json')
except Exception:
    traceback.print_exc()



