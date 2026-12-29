"""Animate toolbar equivalents. Unmapped XSI-specific behavior stays disabled."""
import bpy
from mathutils import Vector

def rotation_path(obj):
    return 'rotation_quaternion' if obj.rotation_mode=='QUATERNION' else ('rotation_axis_angle' if obj.rotation_mode=='AXIS_ANGLE' else 'rotation_euler')

def available(command,c):
    obj=c.object
    if command in {'MODE_EDIT','MODE_POSE','MODE_OBJECT','INSPECT_CHAIN'}:return bool(obj and obj.type=='ARMATURE' and c.mode in {'OBJECT','EDIT_ARMATURE','POSE'})
    if command in {'CHAIN','CHAIN_2D','CHAIN_3D','CURVE_BEZIER','CURVE_NURBS','CURVE_LINEAR','CACHE_MANAGER'}:return c.mode=='OBJECT'
    if not obj:return False
    if obj.library:return False
    if command in {'BONE_ADD','BONE_SPLIT','BONE_MOVE'}:return obj.type=='ARMATURE' and c.mode=='EDIT_ARMATURE'
    if command in {'POSE_RESET','POSE_KEY'}:return obj.type=='ARMATURE' and c.mode=='POSE'
    if command=='ENVELOPE_SET':return c.mode=='OBJECT' and obj.type=='ARMATURE' and any(o.type=='MESH' for o in c.selected_objects)
    if command.startswith('SHAPE_'):return obj.type=='MESH' and (c.mode=='OBJECT' or __import__('construction_modes').draft(obj) and command in {'SHAPE_MANAGER','SHAPE_STORE'})
    if command.startswith('WEIGHT_') or command=='ENVELOPE_REMOVE':return c.mode=='OBJECT' and obj.type=='MESH'
    return c.mode=='OBJECT'

class OPENXSI_OT_animate(bpy.types.Operator):
    bl_idname='openxsi.animate';bl_label='Animate';bl_options={'REGISTER','UNDO'}
    command:bpy.props.StringProperty()
    label:bpy.props.StringProperty(default='Animate')
    name:bpy.props.StringProperty(name='Name',default='Parameter')
    value:bpy.props.FloatProperty(name='Value',default=0)
    count:bpy.props.IntProperty(name='Bones',default=3,min=1,max=100)
    length:bpy.props.FloatProperty(name='Length',default=3,min=.01)
    region_shape:bpy.props.EnumProperty(name='Shape',items=__import__('construction_modes').shape_choices)
    target:bpy.props.StringProperty(name='Target Object')
    action_name:bpy.props.StringProperty(name='Action')
    start:bpy.props.IntProperty(name='Start',default=1)
    end:bpy.props.IntProperty(name='End',default=100)
    step:bpy.props.IntProperty(name='Step',default=1,min=1,max=100)
    visual:bpy.props.BoolProperty(name='Visual Keying',default=True)
    envelope_animation:bpy.props.BoolProperty(name='Yes - apply in Animation region',default=True)
    @classmethod
    def description(cls,context,properties):
        return next((note for op,props,note in MAPPINGS.values() if props.get('command')==properties.command),'Blender animation equivalent')
    def invoke(self,c,event):
        if not available(self.command,c):self.report({'WARNING'},'Select an appropriate object or mode first');return {'CANCELLED'}
        if not bpy.app.background:
            import animate_ppg
            if self.command in {'STORE_CURRENT','STORE_CURVES'}:
                return animate_ppg.open_store_action(c,self.command)
            if self.command in {'BAKE_ALL','BAKE_SRT_SHEAR','BAKE_ROTATION','BAKE_POSITION'}:
                return animate_ppg.open_plot_action(c,self.command)
            if self.command=='CACHE_MANAGER':
                return animate_ppg.open_cache_manager(c)
            if self.command=='ENVELOPE_SET':
                return animate_ppg.open_set_envelope(c)
            if self.command=='SHAPE_MANAGER':
                if __import__('construction_modes').draft(c.object):
                    try:__import__('construction_modes').commit(c.object,c)
                    except ValueError as error:self.report({'WARNING'},str(error));return {'CANCELLED'}
                if c.scene.openxsi_construction_mode=='MODELING' and c.scene.openxsi_construction_auto_update:c.scene.openxsi_construction_mode='SHAPE'
                return animate_ppg.open_shape_manager(c)
            if self.command in {'CHAIN','CHAIN_2D','CHAIN_3D'}:
                return __import__('rigging_ppg').open_create_chain_ppg(c,'3D' if self.command=='CHAIN_3D' else '2D')
            if self.command=='INSPECT_CHAIN':
                return __import__('rigging_ppg').open_chain_ppg(c,c.object)
            if self.command=='PATH':
                return animate_ppg.open_apply_path(c)
        if self.command=='ENVELOPE_SET' and c.scene.openxsi_construction_mode!='ANIMATION':return c.window_manager.invoke_props_dialog(self,width=440,confirm_text='Apply Envelope')
        if self.command=='SHAPE_MANAGER':
            if __import__('construction_modes').draft(c.object):
                try:__import__('construction_modes').commit(c.object,c)
                except ValueError as error:self.report({'WARNING'},str(error));return {'CANCELLED'}
            if c.scene.openxsi_construction_mode=='MODELING' and c.scene.openxsi_construction_auto_update:c.scene.openxsi_construction_mode='SHAPE'
            return c.window_manager.invoke_popup(self,width=410)
        self.start=c.scene.frame_start;self.end=c.scene.frame_end
        if self.command=='SHAPE_STORE':self.name='Shape'
        if self.command=='STORE_CURRENT' or self.command=='STORE_CURVES':self.name=c.object.name+' Action'
        if self.command in {'MODE_EDIT','MODE_POSE','MODE_OBJECT','KEY_TRANSFORM','POSE_KEY','POSE_RESET','BONE_ADD','BONE_SPLIT','BONE_MOVE','ENVELOPE_SET','ENVELOPE_REMOVE','WEIGHT_LOCK','WEIGHT_UNLOCK'}:return self.execute(c)
        return c.window_manager.invoke_props_dialog(self,width=410)
    def draw(self,c):
        l=self.layout;l.label(text=self.label)
        if self.command=='ENVELOPE_SET':
            l.label(text='Apply this envelope in the Animation region?');l.prop(self,'envelope_animation');l.label(text='Uncheck to use the current construction region.');return
        cmd=self.command;obj=c.object
        if cmd=='CHAIN':l.prop(self,'count');l.prop(self,'length');l.label(text='Straight Blender bone chain at the 3D cursor')
        elif cmd.startswith('PARAM_'):
            l.prop(self,'name')
            if cmd!='PARAM_REMOVE':l.prop(self,'value')
            l.label(text='Numeric custom property on the active object')
        elif cmd in {'SHAPE_STORE','STORE_CURRENT','STORE_CURVES'}:l.prop(self,'name')
        elif cmd in {'SHAPE_APPLY','SHAPE_SELECT','SHAPE_REPLACE'}:
            if __import__('construction_modes').managed(obj):l.prop(self,'region_shape')
            elif obj.data.shape_keys:l.prop_search(self,'name',obj.data.shape_keys,'key_blocks',text='Shape')
            else:l.label(text='Store a shape first')
            l.label(text='Blender relative shape key; no XSI mixer clip')
        elif cmd=='SHAPE_MANAGER':
            if __import__('construction_modes').managed(obj):
                __import__('construction_modes').draw_shapes(l,c,obj)
            elif obj.data.shape_keys:
                for key in obj.data.shape_keys.key_blocks[1:]:l.prop(key,'value',text=key.name)
            else:l.label(text='No shape keys. Use Store Shape Key first.')
        elif cmd=='ACTION_APPLY':l.prop_search(self,'action_name',bpy.data,'actions');l.label(text='Assigns a Blender action to the active object')
        elif cmd.startswith('BAKE_'):
            l.prop(self,'start');l.prop(self,'end');l.prop(self,'step');l.prop(self,'visual');l.label(text='New baked action; constraints are retained')
        elif cmd in {'PATH','DEFORM_CURVE','DEFORM_LATTICE','DEFORM_CAGE','SHRINKWRAP'}:
            l.prop_search(self,'target',c.scene,'objects');l.label(text='Choose the target object in this scene')
        elif cmd in {'CURVE_BEZIER','CURVE_NURBS','CURVE_LINEAR'}:l.label(text='Creates an editable spline; move control points in Edit mode')
    def execute(self,c):
        cmd=self.command;obj=c.object
        if not available(cmd,c):self.report({'WARNING'},'Select an appropriate object or mode first');return {'CANCELLED'}
        try:
            if cmd in {'MODE_EDIT','MODE_POSE','MODE_OBJECT'}:return bpy.ops.object.mode_set(mode={'MODE_EDIT':'EDIT','MODE_POSE':'POSE','MODE_OBJECT':'OBJECT'}[cmd])
            elif cmd=='INSPECT_CHAIN':
                return __import__('rigging_ppg').open_chain_ppg(c,obj)
            elif cmd in {'CHAIN','CHAIN_2D','CHAIN_3D'}:
                __import__('rigging_ppg').create_xsi_skeleton_chain(c,'3D' if cmd=='CHAIN_3D' else '2D',self.count,self.length,add_ik=True,enter_pose=False)
            elif cmd.startswith('CURVE_'):
                if cmd=='CURVE_BEZIER':bpy.ops.curve.primitive_bezier_curve_add()
                else:
                    bpy.ops.curve.primitive_nurbs_curve_add()
                    if cmd=='CURVE_LINEAR':
                        for spline in c.object.data.splines:spline.type='POLY'
                bpy.ops.object.mode_set(mode='EDIT')
            elif cmd.startswith('PARAM_'):
                if not self.name or self.name in obj.bl_rna.properties:raise ValueError('Use a nonempty custom name, not a built-in property name')
                if cmd=='PARAM_REMOVE':
                    if self.name not in obj:raise ValueError('Custom property not found')
                    del obj[self.name]
                else:
                    if cmd=='PARAM_ADD' and self.name in obj:raise ValueError('A property with this name already exists')
                    if cmd=='PARAM_EDIT' and self.name not in obj:raise ValueError('Custom property not found')
                    obj[self.name]=self.value;obj.id_properties_ui(self.name).update(description='OpenXSI animation parameter')
            elif cmd=='KEY_TRANSFORM':
                for o in c.selected_objects:
                    for path in ('location',rotation_path(o),'scale'):o.keyframe_insert(data_path=path,frame=c.scene.frame_current)
            elif cmd in {'STORE_CURRENT','STORE_CURVES','ACTION_APPLY'}:
                data=obj.animation_data_create()
                if cmd=='STORE_CURVES':
                    if not data.action:raise ValueError('Active object has no action to copy')
                    action=data.action.copy();action.name=self.name;action.use_fake_user=True
                elif cmd=='STORE_CURRENT':
                    old=data.action;slot=data.action_slot
                    action=bpy.data.actions.new(self.name);data.action=action
                    try:
                        for path in ('location',rotation_path(obj),'scale'):obj.keyframe_insert(data_path=path,frame=c.scene.frame_current)
                        action.use_fake_user=True
                    finally:
                        data.action=old
                        if old and slot:data.action_slot=slot
                else:
                    action=bpy.data.actions.get(self.action_name)
                    if not action:raise ValueError('Choose an existing Blender action')
                    # Match by ID type; Blender chooses a compatible slot on assignment.
                    if action.slots and not any(s.target_id_type=='OBJECT' for s in action.slots):raise ValueError('Choose an object action')
                    data.action=action
            elif cmd.startswith('SHAPE_'):
                if cmd=='SHAPE_STORE' and not obj.data.shape_keys and c.scene.openxsi_construction_auto_update:
                    if c.scene.openxsi_construction_mode=='MODELING':c.scene.openxsi_construction_mode='SHAPE'
                    elif c.scene.openxsi_construction_mode=='ANIMATION':c.scene.openxsi_construction_mode='SECONDARY'
                if __import__('construction_modes').managed(obj):
                    if cmd=='SHAPE_STORE':__import__('construction_modes').store(obj,c,self.name,bool(self.value))
                    elif cmd!='SHAPE_MANAGER':return __import__('construction_modes').shape_action(c,obj,cmd,self.name if any(i['name']==self.name for i in __import__('construction_modes').records(obj)) else self.region_shape)
                    return {'FINISHED'}
                if cmd=='SHAPE_STORE':
                    if not obj.data.shape_keys:obj.shape_key_add(name='Basis',from_mix=False)
                    key=obj.shape_key_add(name=self.name,from_mix=True)
                    if self.value: key.value=1;key.keyframe_insert(data_path='value',frame=c.scene.frame_current)
                    obj.active_shape_key_index=len(obj.data.shape_keys.key_blocks)-1
                elif cmd!='SHAPE_MANAGER':
                    keys=obj.data.shape_keys
                    key=keys.key_blocks.get(self.name) if keys else None
                    if not key or key==keys.reference_key:raise ValueError('Choose a stored shape other than Basis')
                    obj.active_shape_key_index=list(keys.key_blocks).index(key)
                    if cmd=='SHAPE_APPLY':key.value=1;key.keyframe_insert(data_path='value',frame=c.scene.frame_current)
                    elif cmd=='SHAPE_REPLACE':
                        temporary=obj.shape_key_add(name='_OpenXSI_mix',from_mix=True)
                        for a,b in zip(key.data,temporary.data):a.co=b.co
                        obj.shape_key_remove(temporary)
            elif cmd=='ENVELOPE_SET':
                meshes=[o for o in c.selected_objects if o.type=='MESH'];existing={o:{m.persistent_uid for m in o.modifiers} for o in meshes}
                if any(__import__('history_tools').batches(o) for o in meshes):raise ValueError('Re-enable history before applying an envelope')
                bar=__import__('main_menu_bar');previous=bar.BUSY;bar.BUSY=True
                try:
                    result=bpy.ops.object.parent_set(type='ARMATURE_AUTO')
                    if result=={'FINISHED'}:
                        cm=__import__('construction_modes');kind='ANIMATION' if self.envelope_animation else c.scene.openxsi_construction_mode
                        for o in meshes:
                            for m in o.modifiers:
                                if m.type=='ARMATURE' and m.persistent_uid not in existing[o]:cm.mark(o,m,kind)
                            cm.order(o)
                        if self.envelope_animation and c.scene.openxsi_construction_auto_update:c.scene.openxsi_construction_mode='ANIMATION'
                    return result
                finally:bar.BUSY=previous
            elif cmd=='ENVELOPE_REMOVE':
                for modifier in list(obj.modifiers):
                    if modifier.type=='ARMATURE':obj.modifiers.remove(modifier)
                if obj.parent and obj.parent.type=='ARMATURE':
                    matrix=obj.matrix_world.copy();obj.parent=None;obj.matrix_world=matrix
            elif cmd in {'WEIGHT_LOCK','WEIGHT_UNLOCK'}:
                for group in obj.vertex_groups:group.lock_weight=cmd=='WEIGHT_LOCK'
            elif cmd.startswith('DEFORM_') or cmd in {'SHRINKWRAP','WAVE','SMOOTH'}:
                types={'DEFORM_CURVE':('CURVE','CURVE'),'DEFORM_LATTICE':('LATTICE','LATTICE'),'DEFORM_CAGE':('MESH_DEFORM','MESH'),'SHRINKWRAP':('SHRINKWRAP','MESH')}
                if obj.type!='MESH':raise ValueError('Select a mesh to deform')
                if cmd in types:
                    kind,target_type=types[cmd];target=c.scene.objects.get(self.target)
                    if not target or target==obj or target.type!=target_type:raise ValueError('Choose another '+target_type.lower()+' object as target')
                    mod=obj.modifiers.new('OpenXSI '+self.label,kind)
                    if cmd=='SHRINKWRAP':mod.target=target
                    else:mod.object=target
                    if cmd=='DEFORM_CAGE':self.report({'INFO'},'Cage modifier added; bind it in Blender Modifier Properties')
                else:obj.modifiers.new('OpenXSI '+self.label,cmd)
            elif cmd=='PATH':
                target=c.scene.objects.get(self.target)
                if not target or target.type!='CURVE' or target==obj:raise ValueError('Choose a different curve object')
                constraint=obj.constraints.new('FOLLOW_PATH');constraint.target=target;constraint.use_fixed_location=True;constraint.use_curve_follow=True
                self.report({'INFO'},'Follow Path added. Animate Offset Factor in Constraints properties')
            elif cmd=='BONE_ADD':return bpy.ops.armature.extrude_move('INVOKE_DEFAULT')
            elif cmd=='BONE_SPLIT':return bpy.ops.armature.split()
            elif cmd=='BONE_MOVE':return bpy.ops.transform.translate('INVOKE_DEFAULT')
            elif cmd=='POSE_RESET':return bpy.ops.pose.rot_clear()
            elif cmd=='POSE_KEY':
                for bone in c.selected_pose_bones or []:
                    bone.keyframe_insert(data_path=rotation_path(bone),frame=c.scene.frame_current,group=bone.name)
            elif cmd=='BAKE_SRT_SHEAR':
                if self.start>self.end:raise ValueError('Start frame must be before the end frame')
                __import__('cache_manager_io').bake_shear_and_srt(c,obj,self.start,self.end,step=self.step,action_name=self.action_name)
                return {'FINISHED'}
            elif cmd=='CACHE_MANAGER':
                if not bpy.app.background:return __import__('animate_ppg').open_cache_manager(c)
                return {'FINISHED'}
            elif cmd.startswith('BAKE_'):
                if self.start>self.end:raise ValueError('Start frame must be before the end frame')
                return bpy.ops.nla.bake(frame_start=self.start,frame_end=self.end,step=self.step,only_selected=True,visual_keying=self.visual,clear_constraints=False,clear_parents=False,use_current_action=False,bake_types={'OBJECT'},channel_types={'LOCATION'} if cmd=='BAKE_POSITION' else ({'ROTATION'} if cmd=='BAKE_ROTATION' else {'LOCATION','ROTATION','SCALE'}))
            else:raise ValueError('Unknown animation command')
        except (ValueError,RuntimeError,TypeError) as error:self.report({'WARNING'},str(error));return {'CANCELLED'}
        return {'FINISHED'}

MAPPINGS={}
def add(branch,label,command,note,**props):MAPPINGS['Animate/'+branch+'/'+label]=('openxsi.animate',dict(command=command,label=label,**props),note)
for label,cmd in [('New Custom Parameter','PARAM_ADD'),('Remove Custom Parameter','PARAM_REMOVE'),('Edit Parameter Definition...','PARAM_EDIT')]:add('Create/Parameter',label,cmd,'Active-object numeric custom property')
for label,cmd in [('Draw Cubic by CVs','CURVE_NURBS'),('Draw Cubic by Bezier-Knot Points','CURVE_BEZIER'),('Draw Linear','CURVE_LINEAR')]:add('Create/Curve',label,cmd,'Create editable Blender spline; not XSI click drawing')
add('Create/Skeleton','2D Chain','CHAIN_2D','Softimage 2D IK bone chain with hinge joints and tip effector')
add('Create/Skeleton','3D Chain','CHAIN_3D','Softimage 3D IK bone chain with ball joints and tip effector')
add('Create/Skeleton','Inspect Chain Properties','INSPECT_CHAIN','Inspect Kinematic Chain FK/IK blend, Up Vector, and joint limits (Ctrl+R)')
for label,cmd in [('Add Bone to Chain','BONE_ADD'),('Break Chain at Bone','BONE_SPLIT'),('Move Joint/Branch','BONE_MOVE'),('Reset Bone to Preferred Rotation','POSE_RESET'),('Key All Bone Rotations','POSE_KEY')]:add('Create/Skeleton',label,cmd,'Selected Blender bones; Edit/Pose mode required')
add('Create/Path','Set Path','PATH','Blender Follow Path constraint; animate Offset Factor')
for label,cmd in [('Shape Manager...','SHAPE_MANAGER'),('Store Shape Key','SHAPE_STORE'),('Store and Apply Shape Key','SHAPE_STORE'),('Select Shape Key','SHAPE_SELECT'),('Replace Shape Key','SHAPE_REPLACE'),('Apply Shape Key','SHAPE_APPLY')]:add('Deform/Shape',label,cmd,'Blender relative shape keys; no mixer clips',**({'value':1} if label=='Store and Apply Shape Key' else {}))
for label,cmd in [('Set Envelope','ENVELOPE_SET'),('Remove Envelope','ENVELOPE_REMOVE'),('Lock Weights','WEIGHT_LOCK'),('Unlock Weights','WEIGHT_UNLOCK'),('Clear Weight Locks','WEIGHT_UNLOCK')]:add('Deform/Envelope',label,cmd,'Blender armature parenting / vertex groups')
for label,cmd in [('by Curve','DEFORM_CURVE'),('by Cage','DEFORM_CAGE'),('by Lattice','DEFORM_LATTICE'),('Shrink Wrap','SHRINKWRAP'),('Wave','WAVE'),('Smooth','SMOOTH'),('Relax','SMOOTH')]:add('Deform/Deform',label,cmd,'Editable Blender modifier; cage requires Bind')
add('Actions/Store','Transformations - Current Values','STORE_CURRENT','Copy current SRT into a separate saved Blender action')
add('Actions/Store','Transformations - Fcurves','STORE_CURVES','Copy the active Blender action, including its channels')
add('Actions/Apply','Action','ACTION_APPLY','Assign an existing Blender object action')
for label,cmd in [('All Transformations','BAKE_ALL'),('Shearing and SRT','BAKE_SRT_SHEAR'),('Rotations','BAKE_ROTATION'),('Positions','BAKE_POSITION'),('Constrained Transforms','BAKE_ALL'),('Cache Manager...','CACHE_MANAGER')]:add('Tools/Plot',label,cmd,'Bake selected object transforms to a new action; retain constraints' if cmd!='CACHE_MANAGER' else 'Softimage Cache Manager (Read / Write / Simulation)')
for label,cmd in [('Edit Bones','MODE_EDIT'),('Pose Mode','MODE_POSE'),('Object Mode','MODE_OBJECT')]:add('Create/Skeleton',label,cmd,'Blender armature mode')
CLASSES=[OPENXSI_OT_animate]
def register():
    for cls in CLASSES:bpy.utils.register_class(cls)
    __import__('animate_ppg').register()
    __import__('extra_animate_ppg').register()
def unregister():
    __import__('extra_animate_ppg').unregister()
    __import__('animate_ppg').unregister()
    for cls in reversed(CLASSES):bpy.utils.unregister_class(cls)

