"""Mouse editing for the compact proportional profile graph."""
import math,bpy
import proportional_profile as profile
from ppg_canvas import COLORS
TOOLS=['Select','Add','Remove','Linear','Smooth']

def pixel(x,y):return (39+(x+.4)/1.8*269,579-(y+.2)/1.4*147)
def value(x,y):return ((x-39)/269*1.8-.4,(579-y)/147*1.4-.2)
def init(op):
    op.curve_selected=0;op.curve_tool='Select';op.curve_drag=None;op.curve_edit=None;op.curve_buffer='';op.curve_history=[];op.curve_future=[]
    profile.ensure(bpy.context.scene)
def remember(op,s):
    op.curve_history.append((s.openxsi_prop_curve,s.openxsi_prop_custom,s.tool_settings.proportional_edit_falloff));op.curve_future.clear()
def remove(op,s):
    p=profile.points(s);i=op.curve_selected
    if 0<i<len(p)-1:remember(op,s);p.pop(i);op.curve_selected=max(0,i-1);profile.store(s,p)
def commit(op,s):
    if not op.curve_edit:return
    try:
        v=float(op.curve_buffer)
        if math.isfinite(v):
            if op.curve_edit=='distance':s.openxsi_prop_distance=max(.0001,v)
            elif op.curve_edit=='bias':s.openxsi_prop_bias=max(0.,min(1.,v))
            else:
                remember(op,s);p=profile.points(s);i=op.curve_selected;k=p[i];profile.move_point(p,i,v/100 if op.curve_edit=='time' else k['x'],v if op.curve_edit=='value' else k['y']);profile.store(s,p)
    except ValueError:pass
    op.curve_edit=None

def draw(op,c,r,text,border):
    s=c.scene;knots=profile.points(s);op.curve_selected=min(op.curve_selected,len(knots)-1)
    for y,path in [(153,'openxsi_prop_distance'),(185,'openxsi_prop_bias')]:
        state=profile.key_state(s,path);col={'NONE':(.53,.69,.49,1),'KEY':(1.,.8,.15,1),'ANIMATED':(.7,.45,.65,1)}[state]
        border(13,y,9,9,col)
    text(29,182,'Falloff (Bias)',10);border(100,180,211,18,COLORS['slider']);r(101,181,57,16,COLORS['entry']);r(158,181,1,16,COLORS['line']);r(160+s.openxsi_prop_bias*147,181,3,16,(.3,.3,.3,1));text(104,182,op.curve_buffer if op.curve_edit=='bias' else format(s.openxsi_prop_bias,'.4g'),10)
    if op.curve_edit=='distance':border(100,148,57,18,COLORS['entry']);text(104,150,op.curve_buffer,10)
    for i,label in enumerate(['>', '+', '-', '/', '~']):
        border(15+i*24,399,22,21,COLORS['light'] if op.curve_tool!=TOOLS[i] else (.85,.85,.82,1));text(21+i*24,402,label,12)
    # Compact vector tools: pointer, insert/delete knot, linear and smooth tangents.
    for i in range(5):
        x=15+i*24;r(x+2,401,18,17,COLORS['light'] if op.curve_tool!=TOOLS[i] else (.85,.85,.82,1))
        ink=(.12,.12,.12,1)
        if i==0:
            for j in range(10):r(x+6,404+j,1,1,ink);r(x+6+j*.7,404+j,1,1,ink)
            r(x+8,414,3,1,ink)
        elif i in {1,2}:
            r(x+6,407,4,4,ink);r(x+11,411,7,1,ink)
            if i==1:r(x+14,408,1,7,ink)
        elif i==3:
            for j in range(13):r(x+5+j,404+j,1,1,ink)
            r(x+4,403,3,3,ink);r(x+15,414,3,3,ink)
        else:
            for j in range(17):
                t=j/16;r(x+3+j,405+9*(3*t*t-2*t*t*t),1,1,ink)
    p=knots[op.curve_selected]
    for x,kind,v in [(139,'time',p['x']*100),(203,'value',p['y'])]:
        border(x,399,60,21,COLORS['entry']);text(x+3,402,op.curve_buffer if op.curve_edit==kind else format(v,'.3g'),10)
    border(267,399,23,21,COLORS['light']);text(275,402,'v',10);border(293,399,19,21,COLORS['light']);text(298,402,'?',11)
    r(39,432,269,147,(.62,.62,.62,1))
    for i in range(10):r(39+i*269/9,432,1,147,(.5,.5,.5,1))
    for i in range(8):r(39,432+i*147/7,269,1,(.5,.5,.5,1))
    def line(a,b,color,width=1):
        dx=b[0]-a[0];dy=b[1]-a[1];steps=max(1,int(max(abs(dx),abs(dy))*1.5))
        for i in range(steps+1):r(a[0]+dx*i/steps,a[1]+dy*i/steps,width,width,color)
    sample=profile.sampler(s);last=None
    for i in range(201):
        x=i/200;y=profile.evaluate(knots,x) if s.openxsi_prop_custom else __import__('proportional_preview').falloff(x,1,s.tool_settings.proportional_edit_falloff)
        pt=pixel(x,y)
        if last:line(last,pt,(.94,.95,.97,1),1.4)
        last=pt
    if s.openxsi_prop_custom:
        for i,p in enumerate(knots):
            pt=pixel(p['x'],p['y'])
            if i==op.curve_selected:
                for key in ['left','right']:
                    h=pixel(*p[key])
                    if 39<=h[0]<=308 and 432<=h[1]<=579:line(pt,h,(.15,.15,.15,1));r(h[0]-2,h[1]-2,4,4,(.12,.12,.12,1))
            r(pt[0]-2.5,pt[1]-2.5,5,5,(1.,.03,.03,1) if i==op.curve_selected else (.15,.15,.15,1))
    text(12,446,'1.0',9);text(12,551,'0.0',9);text(93,580,'0',9);text(239,580,'100',9)
    text(12,598,'Drag points / handles. Del removes a point.',9)

def event(op,c,e,x,y):
    s=c.scene
    if op.curve_edit and e.value=='PRESS':
        if e.type in {'RET','NUMPAD_ENTER','TAB'}:commit(op,s)
        elif e.type=='ESC':op.curve_edit=None
        elif e.type=='BACK_SPACE':op.curve_buffer=op.curve_buffer[:-1]
        elif e.unicode and e.unicode in '0123456789.eE+-':op.curve_buffer+=e.unicode
        return True
    if op.curve_drag:
        if e.type=='MOUSEMOVE':
            if op.curve_drag in {'distance','bias'}:
                v=op.curve_start+(x-op.curve_start_x)*(.08 if op.curve_drag=='distance' else .005)
                if op.curve_drag=='distance':s.openxsi_prop_distance=max(.0001,v)
                else:s.openxsi_prop_bias=max(0.,min(1.,v))
            else:
                p=profile.points(s);i,key=op.curve_drag;vx,vy=value(x,y);profile.move_point(p,i,vx,vy,key);profile.store(s,p)
        if e.type=='LEFTMOUSE' and e.value=='RELEASE':op.curve_drag=None
        return True
    if e.ctrl and e.value=='PRESS' and e.type in {'Z','Y'}:
        undo=e.type=='Z' and not e.shift;src=op.curve_history if undo else op.curve_future;dst=op.curve_future if undo else op.curve_history
        if src:dst.append((s.openxsi_prop_curve,s.openxsi_prop_custom,s.tool_settings.proportional_edit_falloff));s.openxsi_prop_curve,s.openxsi_prop_custom,s.tool_settings.proportional_edit_falloff=src.pop()
        return True
    if e.type in {'DEL','BACK_SPACE'} and e.value=='PRESS':remove(op,s);return True
    if e.type in {'LEFTMOUSE','RIGHTMOUSE'} and e.value=='PRESS':
        commit(op,s)
        if 10<=x<=27 and (148<=y<=167 or 180<=y<=198):
            path='openxsi_prop_distance' if y<170 else 'openxsi_prop_bias'
            if e.type=='RIGHTMOUSE':
                def menu(self,context):
                    for remove_,label in [(False,'Set Animation Key'),(True,'Remove Animation Key')]:
                        k=self.layout.operator('openxsi.prop_key',text=label);k.path=path;k.remove=remove_
                c.window_manager.popup_menu(menu,title='Animation')
            else:bpy.ops.openxsi.prop_key(path=path)
            return True
        if e.type!='LEFTMOUSE':return False
        if 100<=x<=311 and (148<=y<=169 or 180<=y<=200):
            kind='distance' if y<175 else 'bias'
            if x<160:op.curve_edit=kind;op.curve_buffer=''
            else:op.curve_drag=kind;op.curve_start=getattr(s,'openxsi_prop_'+kind);op.curve_start_x=x
            return True
        if 398<=y<=421:
            if x<135:
                i=int((x-15)//24)
                if i in range(5):
                    op.curve_tool=TOOLS[i]
                    if i==2:remove(op,s)
                    if i in {3,4}:
                        remember(op,s);p=profile.points(s);profile.tangent(p,op.curve_selected,i==4);profile.store(s,p)
            elif x<263:op.curve_edit='time' if x<203 else 'value';op.curve_buffer=''
            elif x<292:op.profile_menu=not op.profile_menu
            else:
                def help_(self,c):
                    for label in ['+ then click: add point','Drag red point or black handle','Time is percent of Distance Limit','Bias changes influence, not the profile shape','Linear / Smooth: selected point tangents','Ctrl Z / Ctrl Shift Z: curve undo / redo','Green boxes: set keys; right-click: remove'] :self.layout.label(text=label)
                c.window_manager.popup_menu(help_,title='Falloff Profile')
            return True
        if 39<=x<=308 and 432<=y<=579:
            p=profile.points(s);vx,vy=value(x,y)
            if op.curve_tool=='Add' and .001<vx<.999 and all(abs(k['x']-vx)>.002 for k in p):
                remember(op,s);i=next(i for i,k in enumerate(p) if k['x']>vx);p.insert(i,dict(x=vx,y=max(0.,min(1.,vy)),left=[vx,vy],right=[vx,vy]));profile.tangent(p,i,True);profile.store(s,p);op.curve_selected=i;return True
            candidates=[]
            for i,k in enumerate(p):
                px,py=pixel(k['x'],k['y']);candidates.append(((px-x)**2+(py-y)**2,i,None))
                if s.openxsi_prop_custom and i==op.curve_selected:
                    for key in ['left','right']:
                        px,py=pixel(*k[key]);candidates.append(((px-x)**2+(py-y)**2,i,key))
            distance,i,key=min(candidates,key=lambda a:a[0])
            if distance<100:
                op.curve_selected=i
                if op.curve_tool=='Remove':remove(op,s)
                else:remember(op,s);profile.store(s,p);op.curve_drag=(i,key)
            return True
    return False
