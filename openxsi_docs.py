"""Context-sensitive offline HTML documentation launcher for OpenXSI.

Resolves any PPG title, shader name, editor name, or menu topic to its matching
page in Open-XSI-Blender-0.647/docs/index.html#<slug> so OpenXSI works 100%
offline on any user's machine (with or without Softimage/Redshift installed).
"""
from pathlib import Path
import os
import webbrowser
import bpy

DOCS_DIR = Path(__file__).resolve().parent / 'docs'
INDEX_HTML = DOCS_DIR / 'index.html'
HTML_DIR = DOCS_DIR / 'html'
GO_DIR = DOCS_DIR / 'go'

# Ordered keyword -> topic slug rules (most specific first)
_TOPIC_RULES = (
    # Deprecated Redshift shaders
    (('architectural', 'matte shadow catcher', 'normal map', 'normalmap', 'deprecated'), 'redshift-deprecated'),
    # Redshift specific PPGs & shaders
    (('redshift_environment', 'environment shader', 'environment', 'volume', 'height fog'), 'redshift-environment'),
    (('redshift_matte', 'matte parameter', 'matte_parameter', 'shadow catcher'), 'redshift-matte'),
    (('redshift_mesh', 'mesh parameter', 'tessellation'), 'redshift-mesh'),
    (('redshift_light', 'light', 'spot', 'area light'), 'redshift-lights'),
    (('redshift_options', 'render options', 'scene render options', 'renderer options', 'unified sampling'), 'redshift-options'),
    (('redshift_bump', 'bumpmap', 'bump map', 'displacement', 'ambient occlusion', 'round corners', 'fresnel', 'ray switch', 'curvature', 'wireframe', 'attribute'), 'redshift-utilities'),
    (('redshift_material', 'standard material', 'redshift shader', 'car paint', 'material blender', 'subsurface', 'sss', 'incandescent'), 'redshift-materials'),
    # Modeling & UVs (check Texture Editor before generic image/texture rules)
    (('texture editor', 'uv', 'projection'), 'texture-editor'),
    # Materials, Clips, Render Tree
    (('image clip', 'clip', '.pic', 'color profile', 'rotoscop', 'image'), 'image-clips'),
    (('render tree', 'shader node', 'shader'), 'render-tree'),
    (('material manager', 'material library', 'material'), 'material-manager'),
    # Rendering & Passes
    (('render region', 'region option', 'preview'), 'render-region'),
    (('pass option', 'render pass', 'pass shader', 'partition', 'pass'), 'render-passes'),
    # Animation & Rigging
    (('animation mixer', 'mixer', 'nla'), 'animation-mixer'),
    (('animation editor', 'fcurve', 'dopesheet', 'curve'), 'animation-editor'),
    (('shape manager', 'shape key', 'blendshape'), 'shape-manager'),
    (('skeleton', 'chain', 'joint', 'ik', 'envelope', 'rig'), 'skeletons-ik'),
    (('constraint', 'cnscomp', 'chldcomp'), 'constraints'),
    (('playback', 'timeline', 'kp/l', 'key marked', 'play control'), 'playback-timeline'),
    # Modeling & Construction History
    (('construction history', 'history', 'freeze'), 'construction-history'),
    (('primitive', 'sphere', 'cube', 'cylinder', 'cone', 'torus', 'grid', 'disc', 'null', 'model', 'surface', 'deform', 'push', 'immediate', 'polygon', 'geometry', 'subdivision', 'approx', 'icosahedron', 'dodecahedron', 'tetrahedron', 'octahedron', 'soccer'), 'modeling-workflow'),
    # ICE, Hair, Simulate, Face Robot
    (('face robot', 'facerobot', 'hair', 'cloth', 'lagoa', 'fur'), 'hair-and-facerobot'),
    (('ice', 'particle', 'emission', 'point cloud', 'force', 'collision', 'simulate'), 'ice-and-particles'),
    # Interface, Project, Import, Scripting
    (('project manager', 'project'), 'project-manager'),
    (('import', '.scn', 'softimage scene'), 'scn-import'),
    (('explorer', 'scene search', 'debugger', 'info scene', 'info selection'), 'xsi-explorer'),
    (('keyboard', 'shortcut', 'hotkey', 'keymap'), 'keyboard-shortcuts'),
    (('display', 'visibility', 'camera', 'viewport', 'navigation', 'capture'), 'viewport-navigation'),
    (('property', 'ppg'), 'property-editors'),
    (('sdk', 'python', 'script', 'command'), 'python-sdk'),
    (('menu',), 'menu-reference'),
    (('install', 'license', 'about'), 'installation'),
    (('interface', 'layout', 'toolbar', 'mcp'), 'interface-overview'),
)


def valid_slugs():
    if not HTML_DIR.is_dir():
        return set()
    return {p.stem for p in HTML_DIR.glob('*.html')}


def resolve_topic(hint=''):
    """Map any PPG title, shader name, or menu label to a valid offline docs topic slug."""
    raw = (hint or '').strip()
    if not raw:
        return 'welcome'
    slugs = valid_slugs()
    low = raw.lower()
    if low in slugs:
        return low
    norm = low.replace(' ', '-').replace('_', '-')
    if norm in slugs:
        return norm
    for keywords, slug in _TOPIC_RULES:
        if any(kw in low for kw in keywords):
            if not slugs or slug in slugs:
                return slug
    return 'welcome'


def help_url(hint=''):
    slug = resolve_topic(hint)
    go_page = GO_DIR / f'{slug}.html'
    if go_page.is_file():
        return go_page.as_uri()
    if INDEX_HTML.is_file():
        return INDEX_HTML.as_uri() + '#' + slug
    page = HTML_DIR / f'{slug}.html'
    if page.is_file():
        return page.as_uri()
    return ''


def open_help(hint='', context=None):
    """Open the context-sensitive OpenXSI offline HTML docs page in the default browser."""
    slug = resolve_topic(hint)
    go_page = GO_DIR / f'{slug}.html'
    url = help_url(slug)
    if not url:
        return False
    opened = False
    if not bpy.app.background:
        # On Windows, ShellExecuteW strips #fragments from file:/// URLs, so we open
        # the tiny static redirect file docs/go/<slug>.html (no fragment in the OS call)
        # which immediately navigates in-browser to ../index.html#<slug>.
        if os.name == 'nt' and go_page.is_file():
            try:
                os.startfile(str(go_page))
                opened = True
            except Exception:
                opened = False
        if not opened:
            try:
                opened = bool(webbrowser.open(url))
            except Exception:
                opened = False
        if not opened:
            try:
                bpy.ops.wm.url_open(url=url)
                opened = True
            except Exception:
                pass
        try:
            ctx = context or bpy.context
            if ctx and getattr(ctx, 'screen', None):
                __import__('footer_controls').notice(ctx, f'Opened OpenXSI Help: {slug}')
        except Exception:
            pass
    return opened or bpy.app.background


class OPENXSI_OT_open_help(bpy.types.Operator):
    bl_idname = 'openxsi.open_help'
    bl_label = 'OpenXSI Help'
    bl_description = 'Open the OpenXSI offline HTML documentation'
    topic: bpy.props.StringProperty(default='welcome')

    def execute(self, context):
        if open_help(self.topic, context=context):
            return {'FINISHED'}
        self.report({'WARNING'}, 'OpenXSI offline docs not found in docs/index.html')
        return {'CANCELLED'}


def register():
    if not hasattr(bpy.types, OPENXSI_OT_open_help.__name__):
        bpy.utils.register_class(OPENXSI_OT_open_help)


def unregister():
    try:
        bpy.utils.unregister_class(OPENXSI_OT_open_help)
    except Exception:
        pass
