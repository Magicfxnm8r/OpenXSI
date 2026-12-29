"""Real three-object camera rig; native defaults converted from Y-up to Z-up.

Registration/file loading never changes existing cameras. The factory launcher
alone configures its factory camera. Add Camera Rig always creates new objects.
"""
import bpy,math
from mathutils import Vector

def create(c, position=(0,-20,2), target=(0,0,0), camera=None):
    scene=c.scene
    root=bpy.data.objects.new('Camera_Root',None);scene.collection.objects.link(root)
    root.empty_display_type='PLAIN_AXES';root.empty_display_size=.7
    root.location=position;root['openxsi_camera_role']='ROOT'
    if camera is None:
        camera=bpy.data.objects.new('Camera',bpy.data.cameras.new('Camera'));scene.collection.objects.link(camera)
    # Only explicitly supplied factory cameras are wrapped. No user-camera migration.
    camera.parent=root;camera.matrix_parent_inverse.identity();camera.location=(0,0,0)
    camera.rotation_euler=(0,0,0);camera.scale=(1,1,1)
    camera['openxsi_camera_role']='CAMERA'
    interest=bpy.data.objects.new('Camera_Interest',None);scene.collection.objects.link(interest)
    interest.parent=root;interest.location=Vector(target)-Vector(position)
    interest.empty_display_type='PLAIN_AXES';interest.empty_display_size=.35
    interest['openxsi_camera_role']='INTEREST'
    con=camera.constraints.new('TRACK_TO');con.name='Camera Interest';con.target=interest
    con.track_axis='TRACK_NEGATIVE_Z';con.up_axis='UP_Y'
    camera.data.sensor_fit='HORIZONTAL';camera.data.sensor_width=35.3886851893;camera.data.angle=math.radians(53.638)
    camera.data.clip_start=.1;camera.data.clip_end=32768
    camera.hide_set(False)
    c.view_layer.update()
    return root,camera,interest

def create_default(c):
    if any(o.get('openxsi_camera_role')=='ROOT' for o in c.scene.objects):return
    camera=c.scene.camera
    # Factory-only entry point, called after removing the factory Cube.
    root,camera,interest=create(c,camera=camera)
    c.scene.camera=camera
    __import__('camera_parameters').adopt(camera,'Camera')
    return root,camera,interest

class AddCameraRig(bpy.types.Operator):
    bl_idname='openxsi.add_camera_rig';bl_label='Camera with Interest';bl_options={'REGISTER','UNDO'}
    bl_description='Create Camera_Root with independently movable Camera and Camera_Interest'
    @classmethod
    def poll(cls,c):return c.mode=='OBJECT'
    def execute(self,c):
        root,camera,interest=create(c)
        for obj in c.selected_objects:obj.select_set(False)
        root.select_set(True);c.view_layer.objects.active=root
        if c.scene.camera is None:c.scene.camera=camera
        return {'FINISHED'}

class AddBackground(bpy.types.Operator):
    bl_idname='openxsi.camera_background';bl_label='Add Camera Background';bl_options={'REGISTER','UNDO'}
    object_name:bpy.props.StringProperty()
    def execute(self,c):
        obj=c.scene.objects.get(self.object_name)
        if not obj or obj.type!='CAMERA':return {'CANCELLED'}
        obj.data.background_images.new();obj.data.show_background_images=True
        return {'FINISHED'}

def register():
    bpy.utils.register_class(AddCameraRig);bpy.utils.register_class(AddBackground)
def unregister():
    bpy.utils.unregister_class(AddBackground);bpy.utils.unregister_class(AddCameraRig)
