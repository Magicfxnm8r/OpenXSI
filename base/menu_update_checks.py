"""Behavioral regressions for the resumed menu batch; no parity claim."""
import bpy,types
import left_menu as popup,menu_system as menus,xsi_layout as ui

class Layout:
    def __init__(self,records=None):self.records=[] if records is None else records;self.enabled=True
    def row(self,**kw):return Layout(self.records)
    def separator(self,**kw):pass
    def label(self,**kw):self.records.append(('label',kw.get('text',''),self.enabled))
    def operator(self,name,**kw):self.records.append(('operator',kw.get('text',''),self.enabled));return types.SimpleNamespace()
    def menu(self,name,**kw):self.records.append(('menu',kw.get('text',''),self.enabled))
    def prop(self,obj,name,**kw):self.records.append(('prop',kw.get('text',''),self.enabled))
    def popover(self,**kw):self.records.append(('popover',kw.get('text',''),self.enabled))

def panel(items=None,height=80):
    items=items or [('command','Alpha','a'),('separator','',''),('command','Beta','b'),('command','Bravo','c'),('command','Disabled','d'),('command','Omega','o')]
    heights=[7 if item[0]=='separator' else 18 for item in items]
    return dict(items=items,heights=heights,enabled=[i[0]!='separator' and i[1]!='Disabled' for i in items],hover=-1,top=160,x=10,width=170,height=height,offset=0)

def event(kind,**kw):
    values=dict(type=kind,value='PRESS',mouse_x=20,mouse_y=140,unicode='',ctrl=False,alt=False,oskey=False)
    values.update(kw);return types.SimpleNamespace(**values)

def controller(panels):
    fake=types.SimpleNamespace(panels=panels,scale=1)
    cls=popup.OPENXSI_OT_left_menu
    def hover(context,depth,index,top,expand=True):
        fake.panels=fake.panels[:depth+1];fake.panels[depth]['hover']=index
    fake.hover=hover;fake.locate=lambda x,y:None;fake.finish=lambda c:None
    fake.typeahead=lambda c,text:cls.typeahead(fake,c,text)
    fake.choose=lambda c,depth,index:cls.choose(fake,c,depth,index)
    fake.open_branch=lambda c,depth,index:cls.open_branch(fake,c,depth,index)
    return fake

def run(check,stage):
    context=types.SimpleNamespace(screen=types.SimpleNamespace(areas=[]),window=types.SimpleNamespace(width=800,height=600))
    cls=popup.OPENXSI_OT_left_menu
    if stage>=78:
        layout=Layout();menus.draw_reference(layout,bpy.context,'Model/Get/Primitive/Polygon Mesh')
        check(all(' — ' not in text for kind,text,enabled in layout.records),'Reference labels exclude implementation notes')
    if stage>=79:
        layout=Layout();__import__('viewport_menu').draw_camera_menu(layout,bpy.context)
        check(not any('[unavailable]' in text for kind,text,enabled in layout.records),'Camera labels preserve wording when disabled')
    if stage>=80:
        layout=Layout();menus.draw_reference(layout,bpy.context,'File/Export')
        check(any(kind=='menu' and not enabled for kind,text,enabled in layout.records),'Unresolved submenu is disabled')
    if stage>=81:
        layout=Layout();menus.draw_reference(layout,bpy.context,'Display/Objects')
        check(any(kind=='prop' for kind,text,enabled in layout.records) and not any('(active view)' in text for kind,text,enabled in layout.records),'Viewport toggles retain concise labels')
    if stage>=82:
        reported=[];fake=types.SimpleNamespace(path='not/a/command',report=lambda *args:reported.append(args))
        check(ui.OPENXSI_OT_toolbar_command.invoke(fake,bpy.context,None)=={'CANCELLED'} and reported,'Unknown dispatcher path cancels safely')
    if stage>=83:
        for scale in [1,1.5,2]:
            width,heights=popup.dimensions([('command','Very long command '*12,'x')],scale,lambda t:len(t)*7*scale,120)
            check(width<=120 and heights==[18*scale],'Popup fits narrow window at scale '+str(scale))
    if stage>=84:
        check(popup.elide('Long menu label',8,len)=='Long ...','Oversized label elides within bounds')
        check(popup.elide('Text',2,len)=='','Label handles space narrower than suffix')
    if stage>=85:
        p=panel(height=50);p['offset']=9;fake=controller([p])
        check(cls.locate(fake,30,155)[1]==-1,'Clipped top row cannot be clicked')
        check(cls.locate(fake,30,143)[1]==1,'Visible separator still has stable layout')
    if stage>=86:
        fake=controller([panel()]);fake.window_size=(900,600);cancel=[];fake.finish=lambda c:cancel.append(True)
        check(cls.modal(fake,context,event('MOUSEMOVE'))=={'CANCELLED'} and cancel,'Resizing cancels stale popup geometry')
    if stage>=88:
        p=panel();fake=controller([p]);cls.modal(fake,context,event('END'))
        check(p['hover']==5 and p['offset']>0,'End reveals last enabled menu item')
        cls.modal(fake,context,event('HOME'));check(p['hover']==0 and p['offset']==0,'Home restores first item and scroll position')
    if stage>=89:
        p=panel(height=44);p['hover']=0;fake=controller([p]);cls.modal(fake,context,event('PAGE_DOWN'))
        check(p['hover']==2,'Page Down skips separator')
        cls.modal(fake,context,event('PAGE_UP'));check(p['hover']==0,'Page Up returns to preceding item')
    if stage>=90:
        p=panel();fake=controller([p]);cls.modal(fake,context,event('B',unicode='b'))
        check(p['hover']==2,'Typeahead finds first matching enabled item')
        cls.modal(fake,context,event('R',unicode='r'));check(p['hover']==3,'Typeahead refines a multi-character prefix')
        cls.modal(fake,context,event('D',unicode='d'));check(p['hover']==3,'Typeahead cannot select disabled command')
    if stage>=91:
        p=panel();fake=controller([p]);cls.modal(fake,context,event('UP_ARROW'));check(p['hover']==5,'Initial Up selects last enabled entry')
    if stage>=92:
        parent=panel([('branch','Child','child')]);parent['hover']=0
        child=panel([('command','Disabled','d')]*8+[('command','Enabled','e')],height=50)
        fake=controller([parent]);fake.hover=lambda *args:fake.panels.append(child)
        check(cls.open_branch(fake,context,0,0) and child['hover']==8 and child['offset']>0,'Child keyboard focus scrolls into view')
    if stage>=93:
        p=panel();p['hover']=2;fake=controller([p]);cls.modal(fake,context,event('LEFT_ARROW'))
        check(p['hover']==2 and len(fake.panels)==1,'Left at root does not move selection')
    if stage>=97:
        parent=panel([('branch','Child','child')]);parent['x']=15
        fake=controller([parent]);fake.make_panel=lambda *args:dict(panel(),x=1,width=250)
        cls.hover(fake,types.SimpleNamespace(window=types.SimpleNamespace(width=200)),0,0,140)
        check(fake.panels[-1]['x']>=1,'Flipped child does not get a negative origin')
    if stage>=98:
        fake=types.SimpleNamespace(region=types.SimpleNamespace(x=0,y=0,width=100,height=500),area=types.SimpleNamespace(tag_redraw=lambda:None),pressed=False)
        chosen=[];fake.close=lambda c,name=None:chosen.append(name) or {'CANCELLED'}
        ctx=types.SimpleNamespace(preferences=types.SimpleNamespace(system=types.SimpleNamespace(ui_scale=1)))
        def send(ev):return ui.OPENXSI_OT_workflow_popup.modal(fake,ctx,ev)
        ui.WORKFLOW_POPUP={'hover':'Model'}
        check(send(event('LEFTMOUSE',mouse_x=500,mouse_y=400))=={'CANCELLED'} and chosen==[None],'Workflow outside press cancels')
        if stage>=99:
            ui.WORKFLOW_POPUP={'hover':'Model'};check(send(event('WINDOW_DEACTIVATE',value='NOTHING'))=={'CANCELLED'},'Workflow deactivation cancels')
        if stage>=100:
            ui.WORKFLOW_POPUP={'hover':'Render'};send(event('END'));check(ui.WORKFLOW_POPUP['hover']=='Hair','Workflow End selects Hair')
            send(event('HOME'));check(ui.WORKFLOW_POPUP['hover']=='Model','Workflow Home selects Model')
        if stage>=101:
            send(event('I',unicode='i'));check(ui.WORKFLOW_POPUP['hover']=='ICE','Workflow letter selects ICE')
        if stage>=102:
            ui.WORKFLOW_POPUP={'hover':'Hair'};send(event('WHEELDOWNMOUSE'));check(ui.WORKFLOW_POPUP['hover']=='Model','Workflow wheel wraps to first entry')
            ui.apply_softimage_menu_theme()
            check(bpy.context.preferences.themes[0].user_interface.wcol_menu_item.outline[3]==0,'Menu rows do not have opaque button outlines')
            ui.restore_menu_theme()
        ui.WORKFLOW_POPUP=None
