"""Default object names for primitives authored through OpenXSI."""
from functools import wraps
from importlib import import_module


def default_name(name):
    return 'SI_' + name.lower()


def name_new_object(obj, base=None):
    if not obj.name.startswith('SI_'):
        obj.name = default_name(base or obj.name)
    return obj


def named_factory(create):
    @wraps(create)
    def create_named(*args, **kwargs):
        return name_new_object(create(*args, **kwargs))
    return create_named


def install():
    # These factories create objects. Their corresponding adopt/rebuild
    # functions retain their own names and remain usable on imported scenes.
    for module_name in ('primitive_parameters', 'null_parameters', 'lattice_tools',
                        'camera_parameters', 'light_parameters'):
        module = import_module(module_name)
        module.create = named_factory(module.create)

    from sphere_parameters import OPENXSI_OT_sphere_parameters
    execute = OPENXSI_OT_sphere_parameters.execute

    @wraps(execute)
    def execute_sphere(self, context):
        if not self.object_name and self.sphere_name in {'sphere', 'Sphere', ''}:
            self.sphere_name = default_name('sphere')
        return execute(self, context)

    OPENXSI_OT_sphere_parameters.execute = execute_sphere

    from solid_primitives import OPENXSI_OT_geometry_preset
    create_solid = OPENXSI_OT_geometry_preset.execute

    @wraps(create_solid)
    def execute_solid(self, context):
        result = create_solid(self, context)
        if result == {'FINISHED'}:
            name_new_object(context.active_object, self.kind)
        return result

    OPENXSI_OT_geometry_preset.execute = execute_solid
