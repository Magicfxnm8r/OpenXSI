"""The four Softimage toolbar arrangements, checked in the installed reference app."""
import bpy

MODES=('STANDARD','PAINT','COLORS','EXPLORER')
TITLES=('Model','Paint Tools','Wire Colors','Explorer')
WIDTHS=(106,106,106,106)
COLORS=((1,0,0),(0,1,0),(0,0,1),(1,.2,0),(.1,.35,0),(.35,0,.25),
        (1,0,.4),(1,.7,.1),(0,.6,.6),(.9,.1,.6),(1,1,0),(.35,.1,0),(0,0,0))

def mode(c):return c.screen.get('openxsi_left_layout','STANDARD')

def select(c,index):
    c.screen['openxsi_left_layout']=MODES[index]
    import xsi_layout
    xsi_layout.refresh(c)

def rows(c,width,height):
    """Shared draw/hit geometry; no invisible controls below the clipping edge."""
    s=c.preferences.system.ui_scale or 1;y=height-4*s+c.screen.get('openxsi_left_scroll_'+mode(c),0);result=[]
    def row(label,key='',height=26):
        nonlocal y
        y-=height*s;result.append((label,key,(4*s,y,width-4*s,y+(height-3)*s),None))
    def section(label):row(label,'',19)
    m=mode(c)
    if m=='PAINT':
        section('Paint Tools')
        for label,key in [('Weight Paint','paint'),('Brush Settingsâ€¦','settings'),('Set Weight','weight_set'),('Normalize All','normalize'),('Smooth Weightsâ€¦','smooth'),('Clean Weightsâ€¦','clean')]:row(label,key)
        section('Deformers')
        obj=c.view_layer.objects.active
        if obj:
            for group in obj.vertex_groups:row(group.name,'group:'+group.name,22)
        row('Select a mesh to paint' if not obj or obj.type!='MESH' else 'Uses Blender vertex groups','',22)
    elif m=='COLORS':
        section('Wire Colors');top=y
        for i,color in enumerate(COLORS):
            x=5*s+(i%3)*28*s;yy=top-(i//3+1)*28*s
            result.append(('',f'color:{i}',(x,yy,x+23*s,yy+23*s),color))
        y-=140*s;section('Display Types')
        for i,(label,key) in enumerate([('B','BOUNDS'),('W','WIRE'),('H *','HIDDEN'),('C','FLAT'),('S','SOLID'),('T','MATERIAL'),('D *','DECAL')]):
            x=5*s+(i%3)*28*s;yy=y-(i//3+1)*27*s
            result.append((label,'display:'+key,(x,yy,x+24*s,yy+23*s),None))
    elif m=='EXPLORER':
        section('Scene Root')
        for obj in sorted(c.scene.objects,key=lambda o:o.name.casefold()):
            row(('    ' if obj.parent else '')+obj.name,'object:'+obj.name,23)
        section('Materials')
        for mat in bpy.data.materials:row(mat.name,'material:'+mat.name,23)
        if not bpy.data.materials:row('No materials in this scene','',22)
        row('Assign Material','assign')
    return result

def draw(c,rect,rounded,polygon):
    import xsi_layout as ui
    s=c.preferences.system.ui_scale or 1;obj=c.view_layer.objects.active
    for label,key,(x1,y1,x2,y2),swatch in rows(c,c.region.width,c.region.height):
        if y2<0:continue
        selected=(key=='object:'+(obj.name if obj else '') or key=='material:'+c.screen.get('openxsi_browser_material',''))
        color=tuple(swatch)+(1,) if swatch else ((.48,.65,.72,1) if selected else ((.62,.55,.65,1) if not key else (.68,.68,.68,1)))
        rounded(x1+1,y1-1,x2+1,y2-1,3*s,(.4,.4,.4,1))
        rounded(x1,y1,x2,y2,3*s,color)
        ui.blf.size(ui.FONT_BOLD,11*s);ui.blf.color(ui.FONT_BOLD,*((.38,.38,.38,1) if key in {'display:HIDDEN','display:DECAL'} else (0,0,0,1)))
        if ui.blf.dimensions(ui.FONT_BOLD,label)[0]>x2-x1-8*s:
            while label and ui.blf.dimensions(ui.FONT_BOLD,label+'â€¦')[0]>x2-x1-8*s:label=label[:-1]
            label+='â€¦'
        ui.blf.position(ui.FONT_BOLD,x1+4*s,y1+6*s,0);ui.blf.draw(ui.FONT_BOLD,label)

def click(c,event):
    if event.type in {'WHEELUPMOUSE','WHEELDOWNMOUSE'}:
        region=next(r for r in c.area.regions if r.type=='WINDOW')
        prop='openxsi_left_scroll_'+mode(c);current=c.screen.get(prop,0)
        boxes=rows(c,region.width,region.height)
        limit=max(0,current-min((box[1] for _,_,box,_ in boxes),default=0))
        c.screen[prop]=min(limit,max(0,current+(45 if event.type=='WHEELDOWNMOUSE' else -45)))
        c.area.tag_redraw();return {'FINISHED'}
    if event.type!='LEFTMOUSE' or event.value!='RELEASE':return {'FINISHED'}
    region=next(r for r in c.area.regions if r.type=='WINDOW')
    x=event.mouse_x-region.x;y=event.mouse_y-region.y
    hit=next((key for _,key,(x1,y1,x2,y2),_ in rows(c,region.width,region.height) if key and x1<=x<=x2 and y1<=y<=y2),None)
    if hit:perform(c,hit)
    for a in c.screen.areas:a.tag_redraw()
    return {'FINISHED'}

def perform(c,key):
    import xsi_layout
    obj=c.view_layer.objects.active
    if key.startswith('object:'):
        obj=c.scene.objects.get(key[7:])
        if obj:
            for other in c.selected_objects:other.select_set(False)
            obj.select_set(True);c.view_layer.objects.active=obj
        return
    if key.startswith('material:'):c.screen['openxsi_browser_material']=key[9:];return
    if key=='assign':
        mat=bpy.data.materials.get(c.screen.get('openxsi_browser_material',''))
        if mat:
            for item in c.selected_objects:
                if item.type=='MESH':
                    if item.data.materials:item.data.materials[item.active_material_index]=mat
                    else:item.data.materials.append(mat)
            __import__('viewport_behavior').manage(mat)
        return
    if key.startswith('group:'):
        if obj:obj.vertex_groups.active_index=obj.vertex_groups.find(key[6:])
        return
    if key.startswith('color:'):
        color=COLORS[int(key[6:])]
        for item in c.selected_objects:item.color=(*color,1)
        import layout_state
        for area in layout_state.views(c.screen):
            area.spaces.active.shading.wireframe_color_type='OBJECT'
        return
    if key.startswith('display:'):
        kind=key[8:]
        if kind in {'HIDDEN','DECAL'}:return
        import layout_state
        for item in c.selected_objects:item.display_type=kind if kind in {'BOUNDS','WIRE'} else 'TEXTURED'
        for area in layout_state.views(c.screen):
            shading=area.spaces.active.shading
            __import__('wire_display').configure(area.spaces.active,'WIREFRAME' if kind=='WIRE' else ('MATERIAL' if kind=='MATERIAL' else 'SOLID'))
            if kind=='FLAT':shading.light='FLAT';shading.color_type='OBJECT'
            if kind=='SOLID':
                shading.light='STUDIO';shading.color_type='MATERIAL'
                for mat in bpy.data.materials:__import__('viewport_behavior').manage(mat)
        return
    if key=='settings':bpy.ops.openxsi.weight_settings('INVOKE_DEFAULT');return
    target=xsi_layout.target_view(c)
    if not target or not obj or obj.type!='MESH':return
    with c.temp_override(area=target,region=next(r for r in target.regions if r.type=='WINDOW')):
        if key=='paint':
            if obj.mode!='WEIGHT_PAINT':bpy.ops.object.mode_set(mode='WEIGHT_PAINT')
            target.spaces.active.shading.type='SOLID'
            return
        operations={'weight_set':bpy.ops.paint.weight_set,'normalize':bpy.ops.object.vertex_group_normalize_all,'smooth':bpy.ops.object.vertex_group_smooth,'clean':bpy.ops.object.vertex_group_clean}
        op=operations.get(key)
        if op and op.poll():op('INVOKE_DEFAULT')

class OPENXSI_OT_weight_settings(bpy.types.Operator):
    bl_idname='openxsi.weight_settings';bl_label='Weight Paint Settings'
    def invoke(self,c,event):return c.window_manager.invoke_props_dialog(self,width=310)
    def draw(self,c):
        settings=c.scene.tool_settings;brush=settings.weight_paint.brush
        if brush:
            self.layout.prop(brush,'weight');self.layout.prop(brush,'size',text='Radius');self.layout.prop(brush,'strength')
        else:self.layout.label(text='Activate Weight Paint and choose a brush first')
        self.layout.prop(settings,'use_auto_normalize',text='Normalize')
    def execute(self,c):return {'FINISHED'}

def register():bpy.utils.register_class(OPENXSI_OT_weight_settings)
def unregister():bpy.utils.unregister_class(OPENXSI_OT_weight_settings)
