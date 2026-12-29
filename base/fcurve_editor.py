"""Dedicated OpenXSI Fcurve canvas. Blender owns curve data and scene evaluation."""
import bpy, math, time, json
from bpy.app.handlers import persistent
import fcurve_constraints as constraints
SESSIONS={}
DRAW=None
CLIPBOARD=[]
LOAD_HANDLES={}
GRAY=(.663,.659,.655,1);INK=(.06,.06,.06,1);WHITE=(1,1,1,1)

def curves(obj):
    import sphere_window
    if not obj:return []
    targets=[obj]
    data=getattr(obj,'data',None)
    if data:targets.append(data)
    shape=getattr(data,'shape_keys',None) if data else None
    if shape:targets.append(shape)
    return [curve for target in targets for curve in sphere_window.curves(target)]

def friendly(obj,fc):
    path=fc.data_path
    if path.startswith('["openxsi_sphere"]'):name=path.split('["')[-1].split('"]')[0]
    elif path.startswith('key_blocks['):name='shape.'+path.split('["')[-1].split('"]')[0]
    else:
        name=path.split('.')[-1]
        if name in {'location','rotation_euler','scale'}:name+='.'+'xyz'[min(fc.array_index,2)]
    return obj.name+'.'+name

def key_color(curve,key,hle=False):
    mask=constraints.flags(curve,key)
    return (.12,.55,.22,1) if mask==3 else (.2,1,.2,1) if mask==1 else (.15,.3,1,1) if mask==2 else (.25,.8,.25,1) if hle else WHITE if not key.select_control_point else (.92,.05,.05,1)


def nice_step(span,pixels):
    raw=max(abs(span)/max(pixels/85,1),1e-8);base=10**math.floor(math.log10(raw))
    return next((n*base for n in [1,2,5,10] if n*base>=raw),10*base)

class Snapshot(list):pass

def snapshot(items):
    items=list(items)
    result=Snapshot([[dict(co=tuple(k.co),left=tuple(k.handle_left),right=tuple(k.handle_right),lt=k.handle_left_type,rt=k.handle_right_type,interpolation=k.interpolation,easing=k.easing,selected=k.select_control_point,constraints=constraints.flags(fc,k)) for k in fc.keyframe_points] for fc in items])
    result.settings=[dict(sampled=[tuple(point.co) for point in fc.sampled_points],extrapolation=fc.extrapolation,mute=fc.mute,lock=fc.lock,cycles=[(m.mode_before,m.mode_after) for m in fc.modifiers if m.type=='CYCLES']) for fc in items]
    return result

def restore(items,data):
    for index,(fc,keys) in enumerate(zip(items,data)):
        if fc.sampled_points:fc.convert_to_keyframes(start=math.floor(fc.sampled_points[0].co.x),end=math.ceil(fc.sampled_points[-1].co.x)+1)
        if hasattr(data,'settings'):
            settings=data.settings[index];fc.extrapolation=settings['extrapolation'];fc.mute=settings['mute'];fc.lock=settings['lock']
            for modifier in list(fc.modifiers):
                if modifier.type=='CYCLES':fc.modifiers.remove(modifier)
            for before,after in settings['cycles']:
                modifier=fc.modifiers.new('CYCLES');modifier.mode_before=before;modifier.mode_after=after
        fc.keyframe_points.clear()
        for saved in keys:
            k=fc.keyframe_points.insert(*saved['co'],options={'FAST'})
            k.interpolation=saved['interpolation'];k.easing=saved['easing']
            k.handle_left_type=saved['lt'];k.handle_right_type=saved['rt']
            k.handle_left=saved['left'];k.handle_right=saved['right'];k.select_control_point=saved['selected']
        sampled=data.settings[index].get('sampled',[]) if hasattr(data,'settings') else []
        if sampled:
            for x,y in sampled:fc.keyframe_points.insert(x,y,options={'FAST'}).interpolation='LINEAR'
            fc.update();fc.convert_to_samples(start=math.floor(sampled[0][0]),end=math.ceil(sampled[-1][0])+1)
        fc.update()
        constraints.write(fc,[(saved['co'][0],saved.get('constraints',0)) for saved in keys])

class Session:
    def __init__(self,obj):
        self.object_name=obj.name;self.object_names=[obj.name];self.hidden=set();self.active=0;self.collapsed=False
        self.xmin=0;self.xmax=100;self.ymin=0;self.ymax=10
        self.hits=[];self.menu=None;self.hover='';self.drag=None;self.entry=None
        self.undo=[];self.redo=[];self.handles=True;self.channel_scroll=0
        self.panel_transform=False;self.panel_extra=False;self.editor='FCURVE';self.supra=None;self.hle=None;self.ripple=False;self.region=None;self.input_mode='OFFSET';self.tool='SELECT';self.pivot=None;self.buffer=[];self.buffer_state=None;self.buffer_signature=None;self.show_buffer=False
        self.retime_snap=True;self.retime_clear=True;self.retime_markers=[];self.retime_locks=set();self.retime_serial=0;self.retime_context=None;self.hle_modes={};self.tracking=True;self.snap=False;self.snap_value=.1;self.priority=False;self.last_signature=None
        self.frame_all()
    @property
    def menu(self):
        return self._menu

    @menu.setter
    def menu(self, value):
        self._menu = value
        self.menu_offset = 0
        self.menu_cursor = None

    @property
    def obj(self):return bpy.data.objects.get(self.object_name)
    @property
    def source_channels(self):return [fc for name in self.object_names for fc in curves(bpy.data.objects.get(name))]
    @property
    def channels(self):return self.hle.curves if self.hle else self.source_channels
    def owner(self,index):
        offset=0
        for name in self.object_names:
            obj=bpy.data.objects.get(name);count=len(curves(obj))
            if index<offset+count:return obj
            offset+=count
        return self.obj
    def selected(self):return [(i,j,k) for i,fc in enumerate(self.channels) for j,k in enumerate(fc.keyframe_points) if k.select_control_point]
    def commit(self,before):
        constraints.enforce(self.channels,before)
        if self.drag and self.drag['kind']=='retime':before.retime_state=[dict(marker) for marker in self.drag['markers']]
        after=snapshot(self.channels)
        if before!=after or getattr(before,'settings',None)!=after.settings:
            self.undo.append(before);self.undo=self.undo[-80:];self.redo.clear()
            if not bpy.app.background:
                try:bpy.ops.ed.undo_push(message='OpenXSI Fcurve Edit')
                except RuntimeError:pass
    def bounds(self,w,h):return (246,32,w-12,h-55)
    def point(self,frame,value,w,h):
        l,b,r,t=self.bounds(w,h)
        return l+(frame-self.xmin)/(self.xmax-self.xmin)*(r-l),b+(value-self.ymin)/(self.ymax-self.ymin)*(t-b)
    def value(self,x,y,w,h):
        l,b,r,t=self.bounds(w,h)
        return self.xmin+(x-l)/(r-l)*(self.xmax-self.xmin),self.ymin+(y-b)/(t-b)*(self.ymax-self.ymin)
    def frame_all(self,selected=False):
        points=[tuple(k.co) for i,fc in enumerate(self.channels) if i not in self.hidden for k in fc.keyframe_points if not selected or k.select_control_point]
        if not selected:points.extend(tuple(point.co) for i,fc in enumerate(self.channels) if i not in self.hidden for point in fc.sampled_points)
        if self.hle:points.extend(tuple(k.co) for fc in self.hle.slaves for k in fc.keyframe_points)
        if not points:
            if selected:self.frame_all(False)
            return
        xs,ys=zip(*points);dx=max(max(xs)-min(xs),2);dy=max(max(ys)-min(ys),.2)
        self.xmin=min(xs)-dx*.035;self.xmax=max(xs)+dx*.035
        self.ymin=min(ys)-dy*.12;self.ymax=max(ys)+dy*.12
    def evaluate(self,c):
        if self.drag and 'before' in self.drag:constraints.enforce(self.channels,self.drag['before'])
        for fc in self.channels:fc.update()
        if self.hle:self.hle.apply()
        c.scene.frame_set(c.scene.frame_current,subframe=c.scene.frame_subframe)
        for window in c.window_manager.windows:
            for area in window.screen.areas:area.tag_redraw()
    def channel_y(self,index,h):
        row=h-55-15+self.channel_scroll;offset=0
        for name in self.object_names:
            count=len(curves(bpy.data.objects.get(name)));row-=21
            if index<offset+count:return row-(index-offset)*19
            row-=count*19;offset+=count
        return row
    def key_point(self,index,key,w,h):
        x,y=self.point(*key.co,w,h)
        return (x,self.channel_y(index,h)+5) if self.editor=='DOPE' else (x,y)
    def key_hit(self,x,y,w,h):
        found=None;distance=8
        for i,fc in enumerate(self.channels):
            if i in self.hidden:continue
            for j,k in enumerate(fc.keyframe_points):
                px,py=self.key_point(i,k,w,h);d=math.hypot(px-x,py-y)
                if d<distance:found=(i,j);distance=d
        return found
    def handle_hit(self,x,y,w,h):
        if not self.handles or self.editor=='DOPE':return None
        for i,j,k in self.selected():
            for side in ['handle_left','handle_right']:
                px,py=self.point(*getattr(k,side),w,h)
                if math.hypot(px-x,py-y)<7:return i,j,side
        return None

    def region_bounds(self):
        points=[tuple(k.co) for i,j,k in self.selected()]
        if not points:return None
        xs,ys=zip(*points);dy=max((max(ys)-min(ys))*.04,(self.ymax-self.ymin)*.015)
        return min(xs),max(xs),min(ys)-dy,max(ys)+dy
    def region_hit(self,x,y,w,h):
        bounds=self.region_bounds()
        if not bounds:return None
        a,b,cc,d=bounds;l,bot=self.point(a,cc,w,h);r,top=self.point(b,d,w,h)
        if not l-7<=x<=r+7 or not bot-7<=y<=top+7:return None
        sides=('L' if abs(x-l)<7 else 'R' if abs(x-r)<7 else '')+('B' if abs(y-bot)<7 else 'T' if abs(y-top)<7 else '')
        return sides or 'MOVE'


import time_tools_452, fcurve_popup

MENUS={
'Time':[(label,'time452:'+action) for action,label in time_tools_452.ANIMATION.items()],
'Retime Marker':[('Key at Marker','retime_key'),('Remove Marker','retime_remove'),('Ripple','ripple')],
'Retime Span':[('Locked','retime_span_lock'),('Ripple','ripple')],
'Toolbar':[('Transform Panel','panel_transform'),('Additional Curve Controls','panel_extra')],
'Explorer':[('Track Selection','track'),('Lock Inspector','track'),('',None),('Expand All','expand'),('Collapse All','collapse'),('',None),('Show All Curves','show_all'),('Show Selected Curve','solo')],
'Input':[('Absolute Offset','input:OFFSET'),('Relative Offset','input:RELATIVE'),('Absolute Scaling','input:SCALE')],
'Editor':[('Fcurve Editor','editor:FCURVE'),('Dopesheet','editor:DOPE'),('Expression Editor (not implemented)',None)],
'File':[('Open (.fraw2)...\tCtrl+O','curve_open'),('Save (.fraw2)...\tCtrl+S','curve_save'),('',None),('Import (.fraw)...',None),('Export (.fraw)...',None),('',None),('Preferences...','menu:Preferences')],
'Preferences':[('Track Selection','track'),('Show Tangent Handles','handles'),('Snap to Frame','snap'),('Priority to Tangents','priority'),('Ripple','ripple'),('',None),('Transform Panel','panel_transform'),('Additional Curve Controls','panel_extra'),('',None),('Snap Retime Markers on Frame','retime_snap'),('Clear Retime Markers on Exit','retime_clear')],
'Edit':[('Undo','undo'),('Redo','redo'),('',None),('Cut\tCtrl+X','cut'),('Copy\tCtrl+C','copy'),('Paste\tCtrl+V','paste'),('Delete Keys','delete'),('',None),('Snap to Frames','snap'),('Move Keys to Nearest Frame','round_frames'),('Scale Keys Tool','scale_tool'),('Select / Move Tool','move_tool'),('Region Keys Tool','region_tool'),('Retime Keys Tool','retime_tool'),('Ripple','ripple')],
'View':[('Time Tools...','menu:Time'),('',None),('Frame All','frame_all'),('Frame Selection','frame_selected'),('Show / Hide Handles','handles'),('Store Curve Snapshot','snapshot'),('Show / Hide Snapshot','show_snapshot'),('Swap Buffer Curve','swap_buffer'),('Frame Playback Range','playback_range'),('Center Current Time','center_time')],
'Select':[('Select All Keys','select_all'),('Deselect All Keys','select_none'),('Invert Key Selection','invert'),('Priority to Tangents','priority')],
'Curves':[('Constant Interpolation','interp:CONSTANT'),('Linear Interpolation','interp:LINEAR'),('Spline Interpolation','interp:BEZIER'),('',None),('Automatic Slopes','handle:AUTO_CLAMPED'),('Aligned Slopes','handle:ALIGNED'),('Linear Slopes','handle:VECTOR'),('Free Slopes','handle:FREE'),('Smooth Selected Keys','smooth'),('Clean Redundant Linear Keys','clean'),('Resample Every Frame','resample'),('Convert Samples to Keys','samples_to_keys'),('Flip Values','flip_value'),('Reverse Time','flip_time'),('',None),('Constant Extrapolation','extrap:CONSTANT'),('Linear Extrapolation','extrap:LINEAR'),('Cycle','cycle:REPEAT'),('Cycle with Offset','cycle:REPEAT_OFFSET'),('',None),('Mute Curve','mute'),('Lock Curve','lock')],
'Keys':[('Lock in X (Time)','lock_time'),('Lock in Y (Value)','lock_value'),('Unlock All Keys','unlock_keys'),('',None),('Add Key Tool','add_tool'),('Delete Key Tool','remove_tool'),('Edit Key Tool','edit_key_tool'),('Insert Key at Current Time','insert'),('Remove Selected Keys','delete'),('',None),('Previous Key','previous'),('Next Key','next'),('Zero Slope Orientation (Flat Key)','flatten'),('Zero Slope Length (Break Point)','zero_length'),('Spline Slope','handle:AUTO'),('Manual Slope','handle:FREE'),('Point at Neighboring Keys','handle:VECTOR'),('Break Slopes','handle:FREE'),('Unify Slopes','handle:ALIGNED')]
}
TOOLS=[('spline','interp:BEZIER','Spline interpolation'),('auto','handle:AUTO_CLAMPED','Automatic slopes'),('linear','interp:LINEAR','Linear interpolation'),('constant','interp:CONSTANT','Constant interpolation'),('free','handle:FREE','Free slopes'),('cut','delete','Delete selected keys'),('insert','insert','Insert key at current frame'),('flat','flatten','Flatten selected slopes'),('handles','handles','Show tangent handles'),('frame','frame_all','Frame all curves'),('selected','frame_selected','Frame selected keys'),('copy','copy','Copy selected keys'),('paste','paste','Paste keys at current frame'),('undo','undo','Undo curve edit'),('redo','redo','Redo curve edit')]

def remove_retime_marker(session,identifier):
    markers=sorted(session.retime_markers,key=lambda marker:marker['time'])
    index=next((i for i,marker in enumerate(markers) if marker['id']==identifier),None)
    if index is None:return
    first=markers[index-1]['id'] if index else None
    last=markers[index+1]['id'] if index+1<len(markers) else None
    join=(first,identifier) in session.retime_locks and (identifier,last) in session.retime_locks
    session.retime_locks={span for span in session.retime_locks if identifier not in span}
    if join:session.retime_locks.add((first,last))
    session.retime_markers=[marker for marker in session.retime_markers if marker['id']!=identifier]


def command(s,c,action):
    global CLIPBOARD
    if not action:return
    if action.startswith('time452:'):
        if not time_tools_452.animation(s,c.scene,action.split(':',1)[1]):s.hover='No eligible visible keys'
        return
    before=snapshot(s.channels);before.retime_state=[dict(marker) for marker in s.retime_markers]
    if action=='undo':
        if s.undo:
            saved=s.undo.pop();s.redo.append(before);restore(s.channels,saved)
            if hasattr(saved,'retime_state'):s.retime_markers=[dict(marker) for marker in saved.retime_state]
    elif action=='redo':
        if s.redo:
            saved=s.redo.pop();s.undo.append(before);restore(s.channels,saved)
            if hasattr(saved,'retime_state'):s.retime_markers=[dict(marker) for marker in saved.retime_state]
    elif action in {'curve_open','curve_save'}:
        bpy.ops.openxsi.fcurve_file('INVOKE_DEFAULT',session_id=str(c.window.as_pointer()),save=action=='curve_save');return
    elif action.startswith('editor:'):
        if s.hle:command(s,c,'hle')
        s.editor=action.split(':')[1];s.tool='SELECT';s.pivot=None;return
    elif action=='hle':
        s.editor='FCURVE'
        from fcurve_tools import HighLevelEdit
        if not s.hle:
            targets={i for i,j,k in s.selected()} or set(range(len(s.channels)))-s.hidden
            slaves=[fc for i,fc in enumerate(s.channels) if i in targets and not fc.lock]
            if not slaves:return
            s.hle_before=snapshot(s.source_channels);s.hle_state=(s.undo,s.redo,s.hidden,s.active)
            s.hle_modes={};s.hle=HighLevelEdit(slaves,s.input_mode);s.undo=[];s.redo=[];s.hidden=set();s.active=0;s.frame_all()
        else:
            s.hle.apply();s.hle.close();s.hle=None
            s.undo,s.redo,s.hidden,s.active=s.hle_state;s.commit(s.hle_before);s.frame_all();s.evaluate(c)
        return
    elif action=='hle_reference':
        if s.hle:s.hle.detached=not s.hle.detached
        else:command(s,c,'snapshot')
        return
    elif action=='ripple':s.ripple=not s.ripple;return
    elif action.startswith('input:'):
        mode=action.split(':')[1]
        if s.hle:
            from fcurve_tools import HighLevelEdit
            s.hle.apply();slaves=s.hle.slaves;s.hle_modes[s.hle.mode]=snapshot(s.hle.curves)
            s.hle.close();s.hle=HighLevelEdit(slaves,mode)
            saved=s.hle_modes.get(mode)
            if saved and len(saved)==len(s.hle.curves):
                restore(s.hle.curves,saved);restore(s.hle.references,saved)
            s.undo=[];s.redo=[];s.active=0;s.hidden.clear();s.frame_all()
        s.input_mode=mode;return
    elif action=='retime_tool':
        if s.hle:command(s,c,'hle')
        s.tool='SELECT' if s.tool=='RETIME' else 'RETIME'
        if s.retime_clear:s.retime_markers=[];s.retime_locks.clear()
        s.ripple=True;return
    elif action=='retime_remove':
        remove_retime_marker(s,s.retime_context);return
    elif action=='retime_span_lock':
        if s.retime_context in s.retime_locks:s.retime_locks.remove(s.retime_context)
        else:s.retime_locks.add(s.retime_context)
        return
    elif action=='retime_key':
        marker=next((m for m in s.retime_markers if m['id']==s.retime_context),None)
        if not marker:return
        from fcurve_tools import insert_preserving_shape
        targets={i for i,j,key in s.selected()} or set(range(len(s.channels)))-s.hidden
        for i in targets:
            if not s.channels[i].lock:insert_preserving_shape(s.channels[i],marker['time'])
    elif action in {'scale_tool','select_tool','move_tool','box_tool','pan_tool','curve_tool','region_tool','key_tool','add_tool','remove_tool','edit_key_tool'}:s.tool={'scale_tool':'SCALE','select_tool':'SELECT','key_tool':'KEYS','move_tool':'MOVE','box_tool':'BOX','pan_tool':'PAN','curve_tool':'CURVE','region_tool':'REGION','add_tool':'ADD','remove_tool':'REMOVE','edit_key_tool':'EDITKEY'}[action];s.pivot=None;return
    elif action=='snapshot':
        s.buffer_state=snapshot(s.channels);s.buffer_signature=tuple(fc.as_pointer() for fc in s.channels)
        s.buffer=[[(s.xmin+(s.xmax-s.xmin)*j/500,fc.evaluate(s.xmin+(s.xmax-s.xmin)*j/500)) for j in range(501)] for i,fc in enumerate(s.channels) if i not in s.hidden];s.show_buffer=True;return
    elif action=='swap_buffer':
        if s.buffer_state is None or s.buffer_signature!=tuple(fc.as_pointer() for fc in s.channels):return
        drawing=[[(s.xmin+(s.xmax-s.xmin)*j/500,fc.evaluate(s.xmin+(s.xmax-s.xmin)*j/500)) for j in range(501)] for i,fc in enumerate(s.channels) if i not in s.hidden]
        current=snapshot(s.channels);restore(s.channels,s.buffer_state);s.buffer_state=current
        s.buffer=drawing;s.show_buffer=True;s.commit(before);s.evaluate(c);return
    elif action=='show_snapshot':s.show_buffer=not s.show_buffer;return
    elif action in {'panel_transform','panel_extra','retime_snap','retime_clear'}:setattr(s,action,not getattr(s,action));return
    elif action in {'track','snap','priority'}:
        attr={'track':'tracking','snap':'snap','priority':'priority'}[action];setattr(s,attr,not getattr(s,attr));return
    elif action in {'mute','lock'}:
        if s.channels:
            fc=s.channels[min(s.active,len(s.channels)-1)];setattr(fc,action,not getattr(fc,action))
    elif action in {'smooth','clean','resample','samples_to_keys','flip_value','flip_time'}:
        from fcurve_tools import process_curve
        targets={i for i,j,k in s.selected()} or set(range(len(s.channels)))-s.hidden
        if s.hle and s.hle.mode=='RELATIVE' and action in {'flip_time','resample','clean','samples_to_keys'}:
            s.hover='Relative HLE locks key times';return
        if action=='flip_time':
            for i in targets:
                if i>=len(s.channels) or s.channels[i].lock:continue
                keys=list(s.channels[i].keyframe_points)
                if any(constraints.flags(s.channels[i],key) for key in keys):s.hover='Unlock constrained keys before reversing time';return
                selected=[j for j,k in enumerate(keys) if k.select_control_point] or list(range(len(keys)))
                if selected and (selected!=list(range(min(selected),max(selected)+1)) or any(keys[j].interpolation not in {'LINEAR','BEZIER'} for j in range(min(selected),max(selected)))):
                    s.hover='Reverse Time requires consecutive spline or linear keys';return
        for i in targets:
            if i<len(s.channels) and not s.channels[i].lock:process_curve(s.channels[i],action,c.scene.frame_start,c.scene.frame_end)
    elif action=='round_frames':
        if s.hle and s.hle.mode=='RELATIVE':return
        from fcurve_tools import move_key
        for i,j,k in s.selected():
            if not s.channels[i].lock:move_key(k,0,round(k.co.x))
    elif action.startswith('extrap:') or action.startswith('cycle:'):
        targets={i for i,j,k in s.selected()} or {s.active}
        for i in targets:
            if i>=len(s.channels) or s.channels[i].lock:continue
            fc=s.channels[i]
            for mod in list(fc.modifiers):
                if mod.type=='CYCLES':fc.modifiers.remove(mod)
            if action.startswith('extrap:'):fc.extrapolation=action.split(':')[1]
            else:
                mod=fc.modifiers.new('CYCLES');mod.mode_before=mod.mode_after=action.split(':')[1]
    elif action in {'save','save_as'}:
        getattr(bpy.ops.wm,'save_mainfile' if action=='save' else 'save_as_mainfile')('INVOKE_DEFAULT');return
    elif action=='playback_range':s.xmin=c.scene.frame_start;s.xmax=max(c.scene.frame_end,s.xmin+1);return
    elif action=='center_time':
        span=s.xmax-s.xmin;s.xmin=c.scene.frame_current-span/2;s.xmax=s.xmin+span;return
    elif action in {'frame_all','frame_selected'}:s.frame_all(action=='frame_selected');return
    elif action=='handles':s.handles=not s.handles;return
    elif action=='expand':s.collapsed=False;return
    elif action=='collapse':s.collapsed=True;return
    elif action=='show_all':s.hidden.clear();return
    elif action=='solo':s.hidden=set(range(len(s.channels)))-{s.active};return
    elif action in {'select_all','select_none','invert'}:
        for fc in s.channels:
            for k in fc.keyframe_points:k.select_control_point=(not k.select_control_point if action=='invert' else action=='select_all')
        return
    elif action in {'lock_time','lock_value','unlock_keys'}:
        for i,fc in enumerate(s.channels):
            if fc.lock:continue
            if action=='unlock_keys':constraints.write(fc,[])
            else:constraints.toggle(fc,[j for index,j,key in s.selected() if index==i],constraints.TIME if action=='lock_time' else constraints.VALUE)
    elif action=='cut':
        command(s,c,'copy');command(s,c,'delete');return
    elif action.startswith('menu:'):
        s.menu=(action.split(':',1)[1],max(2,min(180,c.region.width-224)),c.region.height-25);return
    elif action=='copy':
        CLIPBOARD=[(i,dict(co=tuple(k.co),interpolation=k.interpolation,left=tuple(k.handle_left),right=tuple(k.handle_right),lt=k.handle_left_type,rt=k.handle_right_type,constraints=constraints.flags(s.channels[i],k))) for i,j,k in s.selected()];return
    elif action=='paste' and CLIPBOARD:
        offset=c.scene.frame_current-min(item['co'][0] for i,item in CLIPBOARD)
        for i,item in CLIPBOARD:
            index=s.active if len({index for index,item in CLIPBOARD})==1 else i
            if index>=len(s.channels) or s.channels[index].lock:continue
            fc=s.channels[index];frame=item['co'][0]+offset
            k=fc.keyframe_points.insert(frame,item['co'][1]);k.interpolation=item['interpolation']
            k.handle_left_type=item['lt'];k.handle_right_type=item['rt']
            k.handle_left=(item['left'][0]+offset,item['left'][1]);k.handle_right=(item['right'][0]+offset,item['right'][1]);k.select_control_point=True
            constraints.write(fc,[(point.co.x,item.get('constraints',0) if point==k else constraints.flags(fc,point)) for point in fc.keyframe_points])
    elif action=='delete':
        for fc in s.channels:
            if fc.lock:continue
            for j in range(len(fc.keyframe_points)-1,-1,-1):
                if fc.keyframe_points[j].select_control_point:fc.keyframe_points.remove(fc.keyframe_points[j],fast=True)
    elif action=='insert' and s.channels:
        from fcurve_tools import insert_preserving_shape
        if s.hle and s.hle.mode=='RELATIVE':return
        targets={i for i,j,k in s.selected()} or {min(s.active,len(s.channels)-1)}
        for i in targets:
            fc=s.channels[i]
            if not fc.lock:insert_preserving_shape(fc,c.scene.frame_current+c.scene.frame_subframe).select_control_point=True
    elif action in {'previous','next'}:
        if not s.channels:return
        fc=s.channels[min(s.active,len(s.channels)-1)];points=list(fc.keyframe_points)
        selected=[k.co.x for k in points if k.select_control_point]
        frame=selected[-1] if selected else c.scene.frame_current+c.scene.frame_subframe
        options=[k for k in points if k.co.x<frame-1e-5] if action=='previous' else [k for k in points if k.co.x>frame+1e-5]
        if options:
            target=options[-1] if action=='previous' else options[0]
            for curve in s.channels:
                for key in curve.keyframe_points:key.select_control_point=False
            target.select_control_point=True
        return
    elif action.startswith('interp:') or action.startswith('handle:') or action in {'flatten','zero_length'}:
        for i,j,k in s.selected():
            if s.channels[i].lock:continue
            if action.startswith('interp:'):k.interpolation=action.split(':')[1]
            elif action.startswith('handle:'):k.handle_left_type=k.handle_right_type=action.split(':')[1]
            elif action=='zero_length':
                k.handle_left_type=k.handle_right_type='FREE';k.handle_left=k.co;k.handle_right=k.co
            else:
                k.handle_left_type=k.handle_right_type='FREE';k.handle_left.y=k.co.y;k.handle_right.y=k.co.y
    if action not in {'undo','redo'}:s.commit(before)
    s.evaluate(c)

def interactive_key(s,c,x,y,w,h,preserve=False,remove=False):
    if not s.channels or s.hle and s.hle.mode=='RELATIVE':return
    before=snapshot(s.channels)
    if remove:
        hit=s.key_hit(x,y,w,h)
        if hit:
            i,j=hit;fc=s.channels[i]
            if not fc.lock:fc.keyframe_points.remove(fc.keyframe_points[j]);s.active=i
    else:
        i=min(s.active,len(s.channels)-1);fc=s.channels[i]
        if fc.lock:return
        frame,value=s.value(x,y,w,h)
        if s.snap:frame=round(frame)
        if preserve:
            from fcurve_tools import insert_preserving_shape
            key=insert_preserving_shape(fc,frame)
        else:key=fc.keyframe_points.insert(frame,value)
        for curve in s.channels:
            for point in curve.keyframe_points:point.select_control_point=False
        key.select_control_point=True
    s.commit(before);s.evaluate(c)


def draw():
    c=bpy.context
    if not c.screen or not c.screen.get('openxsi_dedicated_fcurve'):return
    s=SESSIONS.get(c.window.as_pointer())
    if not s or c.area.type!='VIEW_3D':return
    import gpu,blf
    from gpu_extras.batch import batch_for_shader
    w,h=c.region.width,c.region.height
    if w<300 or h<140:return
    shader=gpu.shader.from_builtin('UNIFORM_COLOR')
    def rect(x,y,ww,hh,color):
        points=[(x,y),(x+ww,y),(x+ww,y+hh),(x,y),(x+ww,y+hh),(x,y+hh)]
        batch=batch_for_shader(shader,'TRIS',{'pos':points});shader.bind();shader.uniform_float('color',color);batch.draw(shader)
    def lines(points,color=INK):
        if not points:return
        batch=batch_for_shader(shader,'LINES',{'pos':points});shader.bind();shader.uniform_float('color',color);batch.draw(shader)
    def text(x,y,label,color=INK,size=11):blf.size(0,size);blf.position(0,x,y,0);blf.color(0,*color);blf.draw(0,label)
    def rounded(x,y,ww,hh,color,radius=4):
        points=[]
        for ox,oy,start in [(x+ww-radius,y+hh-radius,0),(x+radius,y+hh-radius,90),(x+radius,y+radius,180),(x+ww-radius,y+radius,270)]:
            for i in range(7):
                angle=math.radians(start+i*90/6);points.append((ox+radius*math.cos(angle),oy+radius*math.sin(angle)))
        center=(x+ww/2,y+hh/2);triangles=[]
        for first,second in zip(points,points[1:]+points[:1]):triangles.extend([center,first,second])
        batch=batch_for_shader(shader,'TRIS',{'pos':triangles});shader.bind();shader.uniform_float('color',color);batch.draw(shader)
    def field(x,y,ww,name,value):
        rounded(x,y,ww,18,(.22,.22,.22,1),5);rounded(x+1,y+1,ww-2,16,(.19,.19,.19,1),4)
        value_text=s.entry['text'] if s.entry and s.entry['field']==name else (f'{value:.1f}' if name.endswith('_length') else f'{value:.6g}') if value is not None else ''
        text(x+5,y+4,value_text,WHITE,10);s.hits.append((x,y,ww,18,'field:'+name,'Set '+name+' for selected keys'))
    def button(x,y,ww,hh,label,action,tip=''):
        pressed=(action=='hle' and s.hle or action=='ripple' and s.ripple or action=='hle_reference' and s.hle and s.hle.detached or {'select_tool':'SELECT','key_tool':'KEYS','curve_tool':'CURVE','box_tool':'BOX','move_tool':'MOVE','scale_tool':'SCALE','pan_tool':'PAN','region_tool':'REGION','add_tool':'ADD','remove_tool':'REMOVE','edit_key_tool':'EDITKEY','retime_tool':'RETIME'}.get(action)==s.tool)
        rounded(x,y,ww,hh,(.49,.49,.49,1),3);rounded(x+1,y+1,ww-2,hh-2,(.57,.57,.57,1) if pressed else (.72,.72,.72,1),2)
        lines([(x+1,y+hh-1),(x+ww-1,y+hh-1),(x+1,y+1),(x+1,y+hh-1)],(.88,.88,.88,1))
        if action!='hle_reference' or s.hle:s.hits.append((x,y,ww,hh,action,tip))
        if label:text(x+4,y+4,label)
    def retime_overlay():
        if s.tool!='RETIME' and not (s.supra and s.supra[1]=='RETIME'):return
        markers=sorted(s.retime_markers,key=lambda m:m['time']);mid=(b+t)/2
        if markers and s.ripple:
            first=s.point(markers[0]['time'],0,w,h)[0];last=s.point(markers[-1]['time'],0,w,h)[0]
            for start,end in [(l,min(r,first)),(max(l,last),r)]:
                for px in range(int(start),int(end),7):lines([(px,mid),(min(px+3,end),mid)],(.8,.7,.1,1))
        for first,second in zip(markers,markers[1:]):
            ax=s.point(first['time'],0,w,h)[0];bx=s.point(second['time'],0,w,h)[0]
            lines([(max(l,ax),mid),(min(r,bx),mid)],(.8,.7,.1,1))
            if (first['id'],second['id']) in s.retime_locks:
                px=(ax+bx)/2;rect(px-5,mid-4,10,8,INK);lines([(px-3,mid+4),(px-3,mid+9),(px-3,mid+9),(px+3,mid+9),(px+3,mid+9),(px+3,mid+4)])
        for marker in markers:
            px=s.point(marker['time'],0,w,h)[0]
            if not l<=px<=r:continue
            color=(1,.65,.05,1) if marker['selected'] else (1,1,.05,1)
            lines([(px,b),(px,t)],color);rect(px-2,b+(t-b)*.3,4,(t-b)*.4,color)
            text(px+4,t-15,f"{marker['time']:g}",INK,10)
            lines([(px-4,b+3),(px+4,b+11),(px-4,b+11),(px+4,b+3)],INK)
    def popup():
        if s.menu:
            items=MENUS[s.menu[0]]
            mx,my,ww,hh,capacity,offset=fcurve_popup.geometry(s,items,w,h)
            rect(mx,my-hh,ww,hh,(.25,.25,.25,1));rect(mx+1,my-hh+1,ww-2,hh-2,(.87,.87,.87,1))
            if offset:
                lines([(mx+ww-14,my-3),(mx+ww-10,my-1),(mx+ww-10,my-1),(mx+ww-6,my-3)])
            if offset+capacity<len(items):
                bottom=my-hh
                lines([(mx+ww-14,bottom+3),(mx+ww-10,bottom+1),(mx+ww-10,bottom+1),(mx+ww-6,bottom+3)])
            for index in range(offset,offset+capacity):
                label,action=items[index]
                yy=my-fcurve_popup.BORDER-(index-offset+1)*fcurve_popup.ROW_HEIGHT
                if not label:lines([(mx+4,yy+9),(mx+ww-4,yy+9)],(.55,.55,.55,1));continue
                enabled=fcurve_popup.enabled(s,action,CLIPBOARD)
                if enabled and s.menu_cursor==index:rect(mx+2,yy,ww-4,18,(.75,.75,.75,1))
                checked=(action and action.startswith('editor:') and action.split(':')[1]==s.editor) or (action and action.startswith('input:') and action.split(':')[1]==s.input_mode) or (action in {'panel_transform','panel_extra','retime_snap','retime_clear'} and getattr(s,action)) or (action=='track' and s.tracking and label=='Track Selection') or (label=='Lock Inspector' and not s.tracking) or (action=='handles' and s.handles) or (action=='snap' and s.snap) or (action=='priority' and s.priority) or (action=='ripple' and s.ripple) or (action=='retime_span_lock' and s.retime_context in s.retime_locks) or (action in {'lock_time','lock_value'} and bool(s.selected()) and all(constraints.flags(s.channels[i],key)&(1 if action=='lock_time' else 2) for i,j,key in s.selected()))
                if checked:lines([(mx+4,yy+9),(mx+7,yy+5),(mx+7,yy+5),(mx+12,yy+14)])
                caption,_,shortcut=label.partition('\t');text(mx+20,yy+4,caption,INK if enabled else (.5,.5,.5,1))
                if shortcut:text(mx+ww-8-len(shortcut)*6,yy+4,shortcut,INK if enabled else (.5,.5,.5,1))

    rect(0,0,w,h,GRAY);s.hits=[]
    l,b,r,t=s.bounds(w,h)
    # Reference order: Explorer / lock / recycle / Editor / menus / key navigation / fields / tangent vectors.
    x=4
    button(x,h-24,60,21,'Explorer','menu:Explorer');x+=64
    button(x,h-24,21,21,'','track','Lock inspector / track selection')
    lines([(x+6,h-11),(x+6,h-6),(x+6,h-6),(x+14,h-6),(x+14,h-6),(x+14,h-11)]);rect(x+4,h-20,12,10,INK);x+=23
    button(x,h-24,21,21,'','track','Recycle: track selected objects')
    arc=[(x+10+7*math.cos(j*.25),h-13+7*math.sin(j*.25)) for j in range(22)]
    lines([p for pair in zip(arc,arc[1:]) for p in pair]);lines([(x+16,h-12),(x+16,h-7),(x+16,h-7),(x+11,h-7)]);x+=25
    button(x,h-24,49,21,'Editor','menu:Editor');x+=54
    for menu,ww in [('File',30),('Edit',30),('View',36),('Select',43),('Curves',46),('Keys',34)]:
        text(x+3,h-17,menu);s.hits.append((x,h-23,ww,21,'menu:'+menu,menu+' menu'));x+=ww
    for label,action in [('','previous'),('','insert'),('','next')]:
        button(x,h-24,20,21,label,action,'Insert key' if action=='insert' else 'Navigate keys')
        if action in {'previous','next'}:
            sign=-1 if action=='previous' else 1;px=x+10
            lines([(px+sign*3,h-13),(px-sign*3,h-7),(px+sign*3,h-13),(px-sign*3,h-19),(px-sign*3,h-7),(px-sign*3,h-19)])
        if action=='insert':lines([(x+6,h-10),(x+12,h-16),(x+12,h-16),(x+15,h-13),(x+12,h-16),(x+12,h-20)]);rounded(x+3,h-11,7,7,INK,3);rounded(x+5,h-9,3,3,GRAY,1)
        x+=22
    selected=s.selected();active=selected[-1][2] if selected else None
    text(x+3,h-17,'Frame:');x+=42;field(x,h-22,95,'frame',active.co.x if active else None);x+=100
    text(x+3,h-17,'Value:');x+=42;field(x,h-22,95,'value',active.co.y if active else None);x+=100
    button(x,h-24,25,21,'','hle','High-level curve editing');text(x+4,h-12,'HL',size=9);text(x+10,h-21,'E',size=9);x+=28
    button(x,h-24,20,21,'C','hle_reference','Move HLE reference without changing slaves');x+=23
    label={'OFFSET':'Absolute Offset','RELATIVE':'Relative Offset','SCALE':'Absolute Scaling'}[s.input_mode]
    button(x,h-24,123,21,label,'menu:Input');x+=128
    from fcurve_tools import slope_value
    for side,kind in [('left','angle'),('left','length'),('right','angle'),('right','length')]:
        name=side+'_'+kind;values=[slope_value(k,side,kind) for i,j,k in selected]
        value=values[0] if values and all(abs(v-values[0])<1e-5 for v in values) else None
        # Angle and length glyphs are distinct, matching the reference controls.
        if kind=='angle':
            lines([(x,h-18),(x+13,h-6),(x,h-18),(x+13,h-18)],INK)
        else:
            lines([(x,h-18),(x+13,h-6)],INK);rect(x,h-19,3,3,(.42,.78,.39,1));rect(x+12,h-7,3,3,INK)
        field(x+17,h-22,38,name,None if value is None else round(value,2 if kind=='angle' else 1));x+=58
    toolbar_end=x
    x=4
    selection_tools=[('pointer','select_tool','Select tool (Y)'),('curve','curve_tool','Select curve tool (Space)'),('keypointer','key_tool','Select key tool (T)'),('box','region_tool','Region keys tool (Q)'),('retime','retime_tool','Retime keys using markers'),('scale','scale_tool','Scale keys tool (B)'),('previous','previous','Select previous key (comma)'),('next','next','Select next key (period)'),('edit','edit_key_tool','Edit key tool (Shift+E)'),('insert','add_tool','Add key tool (I)'),('cut','remove_tool','Delete key tool (D)')]
    top_selection=toolbar_end+len(selection_tools)*24<w-8
    for index,(glyph,action,tip) in enumerate(selection_tools+TOOLS):
        if index==0 and top_selection:x=toolbar_end
        if index==len(selection_tools) and top_selection:x=4
        row=h-24 if top_selection and index<len(selection_tools) else h-47
        button(x,row,23,21,'',action,tip)
        cx=x+3;cy=row+3
        if glyph in {'spline','auto','linear','constant','free','flat'}:
            points=[]
            for j in range(15):
                f=j/14;v=(f if glyph=='linear' else (0 if glyph=='flat' else (0 if f<.5 else 1) if glyph=='constant' else (3*f*f-2*f*f*f)))
                points.append((cx+j,cy+2+v*12))
            lines([p for pair in zip(points,points[1:]) for p in pair])
            rect(cx,cy+1,3,3,WHITE);rect(cx+13,cy+12,3,3,WHITE)
        else:
            if glyph in {'pointer','curve','keypointer','edit','box','pan','scale','snap','priority'}:
                if glyph=='box':lines([(cx+1,cy+1),(cx+15,cy+1),(cx+15,cy+1),(cx+15,cy+15),(cx+15,cy+15),(cx+1,cy+15),(cx+1,cy+15),(cx+1,cy+1)])
                elif glyph in {'pan','scale'}:
                    lines([(cx+1,cy+8),(cx+15,cy+8),(cx+8,cy+1),(cx+8,cy+15),(cx+1,cy+8),(cx+5,cy+11),(cx+1,cy+8),(cx+5,cy+5),(cx+15,cy+8),(cx+11,cy+11),(cx+15,cy+8),(cx+11,cy+5)])
                elif glyph=='snap':
                    lines([(cx+2,cy+14),(cx+2,cy+4),(cx+2,cy+4),(cx+13,cy+4),(cx+13,cy+4),(cx+13,cy+14)]);rect(cx+1,cy+11,4,4,INK);rect(cx+11,cy+11,4,4,INK)
                elif glyph=='priority':
                    lines([(cx+2,cy+3),(cx+14,cy+15)]);rect(cx+1,cy+2,4,4,WHITE);rect(cx+12,cy+13,4,4,INK);rect(cx+6,cy+7,4,4,INK)
                else:
                    lines([(cx+2,cy+1),(cx+2,cy+15),(cx+2,cy+15),(cx+13,cy+6),(cx+13,cy+6),(cx+7,cy+7),(cx+7,cy+7),(cx+2,cy+1)])
                    if glyph=='curve':lines([(cx+9,cy+1),(cx+13,cy+3),(cx+13,cy+3),(cx+16,cy+1)])
                    elif glyph=='keypointer':rect(cx+11,cy+1,4,4,WHITE)
                    elif glyph=='edit':lines([(cx+10,cy+1),(cx+15,cy+8)]);rect(cx+9,cy,3,3,INK)
            elif glyph=='retime':
                lines([(cx+3,cy+1),(cx+3,cy+15),(cx+13,cy+1),(cx+13,cy+15),(cx+3,cy+8),(cx+13,cy+8)]);rect(cx+1,cy+5,4,6,INK);rect(cx+11,cy+5,4,6,INK)
            elif glyph in {'previous','next'}:
                sign=-1 if glyph=='previous' else 1;px=cx+8
                lines([(px-sign*5,cy+2),(px-sign*5,cy+14),(px+sign*5,cy+8),(px-sign*3,cy+14),(px+sign*5,cy+8),(px-sign*3,cy+2)])
            elif glyph=='cut':lines([(cx+2,cy+2),(cx+14,cy+14),(cx+2,cy+14),(cx+14,cy+2)]);rect(cx,cy,3,3,WHITE);rect(cx,cy+13,3,3,WHITE)
            elif glyph=='insert':
                lines([(cx+8,cy+2),(cx+8,cy+14),(cx+2,cy+8),(cx+14,cy+8)]);rect(cx+6,cy+6,4,4,INK)
            elif glyph in {'frame','selected'}:
                lines([(cx+1,cy+5),(cx+1,cy+1),(cx+1,cy+1),(cx+5,cy+1),(cx+11,cy+1),(cx+15,cy+1),(cx+15,cy+1),(cx+15,cy+5),(cx+1,cy+11),(cx+1,cy+15),(cx+1,cy+15),(cx+5,cy+15),(cx+11,cy+15),(cx+15,cy+15),(cx+15,cy+15),(cx+15,cy+11)])
                if glyph=='selected':rect(cx+6,cy+6,4,4,WHITE)
            elif glyph in {'undo','redo'}:
                flip=-1 if glyph=='redo' else 1
                pts=[(cx+8+flip*(px-8),cy+py) for px,py in [(13,3),(15,7),(13,12),(7,14),(2,10),(2,15),(2,10),(7,10)]]
                lines([p for pair in zip(pts,pts[1:]) for p in pair])
            elif glyph in {'copy','paste'}:
                for ox,oy in [(0,3),(4,0)]:lines([(cx+2+ox,cy+2+oy),(cx+10+ox,cy+2+oy),(cx+10+ox,cy+2+oy),(cx+10+ox,cy+12+oy),(cx+10+ox,cy+12+oy),(cx+2+ox,cy+12+oy),(cx+2+ox,cy+12+oy),(cx+2+ox,cy+2+oy)])
            elif glyph=='handles':lines([(cx+1,cy+2),(cx+15,cy+14)]);rect(cx,cy+1,3,3,WHITE);rect(cx+13,cy+13,3,3,WHITE);rect(cx+6,cy+6,4,4,INK)

        x+=24
    for name,label in ([('sx','Sx'),('sy','Sy')] if s.panel_transform else []):
        text(x+3,h-41,label,size=10);x+=22;field(x,h-46,42,name,1);x+=46
    for label,action,tip in ([('S','snap','Snap time movement to whole frames'),('T','track','Track selected objects'),('M','mute','Mute active curve'),('L','lock','Lock active curve')] if s.panel_extra else []):
        button(x,h-47,22,21,'',action,tip)
        cx=x+3;cy=h-44
        if action=='lock':
            lines([(cx+3,cy+8),(cx+3,cy+13),(cx+3,cy+13),(cx+11,cy+13),(cx+11,cy+13),(cx+11,cy+8)])
            rect(cx+1,cy+1,12,8,INK);rect(cx+6,cy+3,2,4,GRAY)
        elif action=='mute':
            pts=[(cx+1,cy+7),(cx+5,cy+11),(cx+10,cy+11),(cx+15,cy+7),(cx+10,cy+3),(cx+5,cy+3),(cx+1,cy+7)]
            lines([p for pair in zip(pts,pts[1:]) for p in pair]);rect(cx+7,cy+5,3,4,INK)
        elif action=='snap':lines([(cx+2,cy+14),(cx+2,cy+3),(cx+2,cy+3),(cx+13,cy+3),(cx+13,cy+3),(cx+13,cy+14),(cx+2,cy+8),(cx+6,cy+8),(cx+9,cy+8),(cx+13,cy+8)])
        else:
            lines([(cx+2,cy+10),(cx+6,cy+14),(cx+6,cy+14),(cx+14,cy+10),(cx+14,cy+10),(cx+10,cy+10),(cx+14,cy+4),(cx+10,cy),(cx+10,cy),(cx+2,cy+4),(cx+2,cy+4),(cx+6,cy+4)])
        checked=(action=='track' and s.tracking) or (action=='snap' and s.snap) or (action in {'lock','mute'} and s.channels and getattr(s.channels[min(s.active,len(s.channels)-1)],action))
        if checked:rect(x+3,h-48,16,2,(.15,.15,.15,1))
        x+=23
    lines([(0,h-51),(w,h-51)],(.45,.45,.45,1))
    # Simple animation explorer: object -> animated parameters, without Action rows.
    lines([(211,0),(211,h-52)],(.43,.43,.43,1))
    row_y=t-15+s.channel_scroll;channel_index=0
    explorer_rows=[(bpy.data.objects.get(name),curves(bpy.data.objects.get(name))) for name in s.object_names] if not s.hle else [(s.obj,s.channels)]
    for obj,object_curves in explorer_rows:
        if not obj:continue
        if row_y>18:
            rect(7,row_y+1,8,8,INK);rect(8,row_y+2,6,6,GRAY);lines([(9,row_y+5),(13,row_y+5)])
            if s.collapsed:lines([(11,row_y+3),(11,row_y+7)])
            lines([(22,row_y),(18,row_y+9),(18,row_y+9),(28,row_y+12),(28,row_y+12),(31,row_y+3),(31,row_y+3),(22,row_y),(18,row_y+9),(31,row_y+3)]);text(35,row_y,obj.name)
            s.hits.append((2,row_y-6,205,20,'collapse' if not s.collapsed else 'expand','Expand/collapse objects'))
        root_y=row_y;row_y-=21
        for fc in object_curves:
            i=channel_index;channel_index+=1
            if s.collapsed:continue
            y=row_y;row_y-=19
            if y<18 or y>t-15:continue
            if i==s.active:rect(49,y-3,157,17,(.83,.83,.83,1))
            lines([(16,root_y-5),(16,y+4),(16,y+4),(32,y+4)],(.42,.42,.42,1))
            rounded(32,y-1,15,15,INK,4);rounded(33,y,13,13,GRAY,3);lines([(34,y+3),(37,y+10),(37,y+10),(41,y+11),(41,y+11),(45,y+4)]);text(50,y,(('HLE.'+s.hle.mode if s.hle else friendly(obj,fc))+(' [L]' if fc.lock else '')+(' [M]' if fc.mute else ''))[:24],(.42,.42,.42,1) if i in s.hidden else INK)
            s.hits.append((25,y-4,183,19,'channel:'+str(i),'Click selects curve; Shift toggles visibility'))
    if s.editor=='DOPE':
        # Each parameter gets a time-only key row aligned with the Explorer.
        for i,fc in enumerate(s.channels):
            y=s.channel_y(i,h)
            if y<b or y>t:continue
            rect(l,y-4,r-l,19,(.64,.64,.64,1) if i%2 else GRAY)
            if i in s.hidden:continue
            for key in fc.keyframe_points:
                px,py=s.key_point(i,key,w,h)
                if l<=px<=r:
                    points=[(px,py+4),(px+4,py),(px,py-4),(px,py+4),(px,py-4),(px-4,py)]
                    batch=batch_for_shader(shader,'TRIS',{'pos':points});shader.bind();shader.uniform_float('color',key_color(fc,key));batch.draw(shader)
        step=nice_step(s.xmax-s.xmin,r-l)
        for i in range(math.ceil(s.xmin/step),math.floor(s.xmax/step)+1):
            frame=i*step;px=s.point(frame,0,w,h)[0];lines([(px,b),(px,t)],(.53,.53,.53,1));text(px-8,12,f'{frame:g}',size=10)
        px=s.point(c.scene.frame_current,0,w,h)[0]
        if l<=px<=r:lines([(px,b),(px,t)],(1,.1,.1,1))
        lines([(l,b),(r,b),(l,b),(l,t)],INK)
        if s.drag and s.drag['kind']=='box':
            x0,y0=s.drag['start'];x1,y1=s.drag['end'];lines([(x0,y0),(x1,y0),(x1,y0),(x1,y1),(x1,y1),(x0,y1),(x0,y1),(x0,y0)],(.9,.1,.1,1))
        if s.hover:text(4,2,s.hover,size=10)
        retime_overlay();popup();return
    # Playback-range shading follows the timeline without changing any animation.
    start=s.point(c.scene.frame_start,0,w,h)[0];end=s.point(c.scene.frame_end,0,w,h)[0]
    if start>l:rect(l,b,max(0,min(start,r)-l),t-b,(.60,.60,.60,1))
    if end<r:rect(max(end,l),b,max(0,r-max(end,l)),t-b,(.60,.60,.60,1))
    # Axes and dotted grid in the graph, with frame ticks below.
    xs=nice_step(s.xmax-s.xmin,(r-l)*2);ys=nice_step(s.ymax-s.ymin,(t-b)*2)
    dots=[];axis=[]
    for value in [i*xs for i in range(math.ceil(s.xmin/xs),math.floor(s.xmax/xs)+1)]:
        px,_=s.point(value,0,w,h)
        for py in range(int(b),int(t),6):dots.extend([(px,py),(px,py+2)])
        axis.extend([(px,b),(px,b-7)]);text(px-9,12,f'{value:g}',size=10)
    for value in [i*ys for i in range(math.ceil(s.ymin/ys),math.floor(s.ymax/ys)+1)]:
        _,py=s.point(0,value,w,h)
        for px in range(int(l),int(r),6):dots.extend([(px,py),(px+2,py)])
        axis.extend([(l-7,py),(l,py)]);text(213,py-3,f'{value:g}',size=10)
    for i in range(math.ceil(s.xmin/(xs/5)),math.floor(s.xmax/(xs/5))+1):
        px,_=s.point(i*xs/5,0,w,h);axis.extend([(px,b),(px,b-3)])
    lines(dots,(.49,.49,.49,1));lines(axis)
    lines([(l,b),(r,b),(l,b),(l,t),(r,b),(r,t)],(.12,.12,.12,1))
    # Scissor drawing prevents curve/handle strokes leaking into explorer or toolbars.
    old_scissor=gpu.state.scissor_get();gpu.state.scissor_test_set(True)
    gpu.state.scissor_set(c.region.x+int(l),c.region.y+int(b),int(r-l),int(t-b))
    if s.drag and s.drag['kind']=='insert_preview' and s.channels:
        frame=s.value(*s.drag['end'],w,h)[0];fc=s.channels[min(s.active,len(s.channels)-1)]
        px,py=s.point(round(frame) if s.snap else frame,fc.evaluate(round(frame) if s.snap else frame),w,h)
        if l<=px<=r:
            lines([(px,b),(px,t)],(1,.1,.1,1));rect(px-3,py-3,6,6,WHITE)
    if s.hle:
        for slave in s.hle.slaves:
            points=[]
            for px in range(int(l),int(r)+1,2):
                frame=s.value(px,b,w,h)[0];points.append(s.point(frame,slave.evaluate(frame),w,h))
            batch=batch_for_shader(shader,'LINE_STRIP',{'pos':points});shader.bind();shader.uniform_float('color',(.66,.82,.85,1));batch.draw(shader)
    if s.show_buffer:
        for old in s.buffer:
            points=[s.point(*co,w,h) for co in old]
            batch=batch_for_shader(shader,'LINE_STRIP',{'pos':points});shader.bind();shader.uniform_float('color',(.22,.22,.22,1));batch.draw(shader)
    for i,fc in enumerate(s.channels):
        if i in s.hidden:continue
        pts=[]
        for px in range(int(l),int(r)+1,2):
            frame=s.value(px,b,w,h)[0];pts.append(s.point(frame,fc.evaluate(frame),w,h))
        if len(pts)>1:
            batch=batch_for_shader(shader,'LINE_STRIP',{'pos':pts});shader.bind();shader.uniform_float('color',(.36,.36,.36,1) if fc.mute else (.35,.8,.35,1) if s.hle else WHITE);batch.draw(shader)
        for k in fc.keyframe_points:
            px,py=s.point(*k.co,w,h)
            rect(px-2,py-2,4,4,key_color(fc,k,bool(s.hle)))
            if s.handles and k.select_control_point:
                lp=s.point(*k.handle_left,w,h);rp=s.point(*k.handle_right,w,h)
                lines([lp,(px,py),(px,py),rp],(.25,.25,.25,1))
                for hx,hy in [lp,rp]:rect(hx-2,hy-2,4,4,WHITE)
    if s.tool=='REGION' and s.region_bounds():
        a,bb,cc,d=s.region_bounds();rl,rb=s.point(a,cc,w,h);rr,rt=s.point(bb,d,w,h)
        lines([(rl,rb),(rr,rb),(rr,rb),(rr,rt),(rr,rt),(rl,rt),(rl,rt),(rl,rb)],(.2,.2,.2,1))
        for hx,hy in [(rl,rb),(rl,rt),(rr,rb),(rr,rt),((rl+rr)/2,rb),((rl+rr)/2,rt),(rl,(rb+rt)/2),(rr,(rb+rt)/2)]:rect(hx-3,hy-3,6,6,WHITE)
    if s.pivot:
        px,py=s.point(*s.pivot,w,h);lines([(px-7,py),(px+7,py),(px,py-7),(px,py+7)],(.7,.15,.15,1))
    px,_=s.point(c.scene.frame_current+c.scene.frame_subframe,0,w,h)
    lines([(px,b),(px,t)],(1,.12,.12,1))
    if s.drag and s.drag['kind'] in {'box','zoom_box'}:
        x0,y0=s.drag['start'];x1,y1=s.drag['end'];lines([(x0,y0),(x1,y0),(x1,y0),(x1,y1),(x1,y1),(x0,y1),(x0,y1),(x0,y0)])
    retime_overlay()
    gpu.state.scissor_set(*old_scissor);gpu.state.scissor_test_set(False)
    if l<=px<=r:text(px+3,t-12,str(c.scene.frame_current),(1,.1,.1,1),10)
    if active:
        ax,ay=s.point(*active.co,w,h)
        if b<=ay<=t:rect(212,ay-4,32,13,GRAY);text(213,ay-1,f'{active.co.y:.3g}',INK,9)
        if l<=ax<=r:text(ax+3,b+3,f'{active.co.x:.3g}',INK,9)
    if s.hover:text(4,2,s.hover,size=10)
    popup()

class OPENXSI_OT_fcurve_editor(bpy.types.Operator):
    bl_idname='openxsi.fcurve_editor';bl_label='OpenXSI Fcurve Editor'
    def invoke(self,c,event):
        self.window=c.window;self.pointer=c.window.as_pointer();self.area=c.area;self.region=c.region
        c.window_manager.modal_handler_add(self);return {'RUNNING_MODAL'}
    def cancel(self,c):
        session=SESSIONS.pop(getattr(self,'pointer',0),None)
        if session and session.hle:session.hle.close()
    def modal(self,c,event):
        s=SESSIONS.get(self.pointer)
        if not s or not self.window.screen.get('openxsi_dedicated_fcurve'):return {'FINISHED'}
        # Other windows retain ordinary input while this editor is open.
        if c.window!=self.window:return {'PASS_THROUGH'}
        if event.type=='WINDOW_ACTIVATE' and not c.screen.get('openxsi_native_handle'):
            bind_activated_window(c.window)
        x=event.mouse_x-self.region.x;y=event.mouse_y-self.region.y;w=self.region.width;h=self.region.height
        self.area.tag_redraw()
        if s.menu and event.type not in {'WINDOW_ACTIVATE','WINDOW_DEACTIVATE'}:
            action=fcurve_popup.input_event(s,MENUS[s.menu[0]],event,x,y,w,h,CLIPBOARD)
            if action:command(s,c,action)
            return {'RUNNING_MODAL'}
        if event.type in {'S','Z','C','X','M','SPACE'} and not event.ctrl and not s.entry:
            if event.value=='PRESS' and s.supra is None:
                s.supra=(event.type,s.tool);s.tool={'S':'NAVIGATE','Z':'PAN','C':'ZOOM','X':'NAV_X','M':'MOVE_ONE','SPACE':'CURVE'}[event.type]
            elif event.value=='RELEASE' and s.supra and s.supra[0]==event.type:s.tool=s.supra[1];s.supra=None
            return {'RUNNING_MODAL'}
        if event.type=='WINDOW_DEACTIVATE':
            if s.drag and 'before' in s.drag:restore(s.channels,s.drag['before']);s.evaluate(c)
            s.drag=None;s.entry=None;s.menu=None
            if s.supra:s.tool=s.supra[1];s.supra=None
            return {'RUNNING_MODAL'}
        if s.entry:
            if event.value=='PRESS':
                if event.type in {'RET','NUMPAD_ENTER'}:
                    try:
                        from fcurve_tools import numeric
                        before=snapshot(s.channels);expression=s.entry['text']
                        if not s.hle and s.entry['field'] in {'frame','value'} and expression[-1:] not in {'+','-','*','/'}:
                            if s.input_mode=='RELATIVE':expression+='+'
                            elif s.input_mode=='SCALE':expression+='*'
                        if s.hle and s.hle.mode=='RELATIVE' and s.entry['field'] in {'frame','sx'}:raise ValueError('Relative HLE time is locked')
                        numeric(s,s.entry['field'],expression);s.commit(before);s.evaluate(c)
                    except ValueError:pass
                    s.entry=None
                elif event.type=='ESC':s.entry=None
                elif event.type=='BACK_SPACE':s.entry['text']=s.entry['text'][:-1]
                elif event.ctrl and event.type=='A':s.entry['text']=''
                elif event.unicode in '0123456789.-+eE*/(): ' and event.unicode:s.entry['text']+=event.unicode
            return {'RUNNING_MODAL'}
        if event.type=='ESC' and event.value=='PRESS':
            if s.drag and 'before' in s.drag:restore(s.channels,s.drag['before']);s.evaluate(c)
            s.drag=None;s.menu=None
            if s.retime_clear:s.retime_markers=[];s.retime_locks.clear()
            s.tool='SELECT';s.pivot=None;s.supra=None;return {'RUNNING_MODAL'}
        if event.type in {'WHEELUPMOUSE','WHEELDOWNMOUSE'}:
            if x<211:s.channel_scroll+=19 if event.type=='WHEELUPMOUSE' else -19;s.channel_scroll=min(0,s.channel_scroll)
            else:
                base=.65 if event.ctrl and not event.shift else .97 if event.ctrl and event.shift else .94 if event.shift else .83
                factor=base if event.type=='WHEELUPMOUSE' else 1/base;fx,fy=s.value(x,y,w,h)
                s.xmin=fx+(s.xmin-fx)*factor;s.xmax=fx+(s.xmax-fx)*factor;s.ymin=fy+(s.ymin-fy)*factor;s.ymax=fy+(s.ymax-fy)*factor
            return {'RUNNING_MODAL'}
        if s.tool=='RETIME' and event.type in {'LEFTMOUSE','RIGHTMOUSE'} and event.value in {'PRESS','DOUBLE_CLICK'} and not s.menu:
            l,b,r,t=s.bounds(w,h)
            if l<=x<=r and b<=y<=t:
                markers=sorted(s.retime_markers,key=lambda m:m['time'])
                marker=next((m for m in markers if abs(s.point(m['time'],0,w,h)[0]-x)<7),None)
                if event.type=='RIGHTMOUSE':
                    if marker:s.retime_context=marker['id'];s.menu=('Retime Marker',max(2,min(x,w-224)),min(y,h-25))
                    else:
                        frame=s.value(x,y,w,h)[0];span=next(((a['id'],bb['id']) for a,bb in zip(markers,markers[1:]) if a['time']<frame<bb['time']),None)
                        s.retime_context=span;s.menu=('Retime Span',max(2,min(x,w-224)),min(y,h-25)) if span else ('Retime Marker',max(2,min(x,w-224)),min(y,h-25))
                    return {'RUNNING_MODAL'}
                if event.value=='DOUBLE_CLICK':
                    if marker:remove_retime_marker(s,marker['id']);s.drag=None
                    else:
                        if not event.shift:
                            for existing in markers:existing['selected']=False
                        s.retime_serial+=1;marker={'id':s.retime_serial,'time':round(s.value(x,y,w,h)[0]) if s.retime_snap else s.value(x,y,w,h)[0],'selected':True}
                        if any(abs(m['time']-marker['time'])<1e-5 for m in markers):s.drag=None;return {'RUNNING_MODAL'}
                        for a,bb in zip(markers,markers[1:]):
                            span=(a['id'],bb['id'])
                            if a['time']<marker['time']<bb['time'] and span in s.retime_locks:
                                s.retime_locks.remove(span);s.retime_locks.update({(a['id'],marker['id']),(marker['id'],bb['id'])})
                        s.retime_markers.append(marker)
                        s.drag={'kind':'retime','anchor_only':True,'marker':marker['id'],'start':(x,y),'markers':[dict(m) for m in s.retime_markers],'before':snapshot(s.channels)}
                    return {'RUNNING_MODAL'}
                if marker:
                    if y<b+15:remove_retime_marker(s,marker['id']);return {'RUNNING_MODAL'}
                    if event.ctrl:marker['selected']=not marker['selected']
                    elif event.shift:marker['selected']=True
                    elif not marker['selected']:
                        for m in markers:m['selected']=m==marker
                    if marker['selected']:
                        s.drag={'kind':'retime','anchor_only':not b+(t-b)*.3<y<b+(t-b)*.7,'marker':marker['id'],'start':(x,y),'markers':[dict(m) for m in s.retime_markers],'before':snapshot(s.channels),'targets':{i for i,j,key in s.selected()} or set(range(len(s.channels)))-s.hidden}
                return {'RUNNING_MODAL'}
        if event.type=='RIGHTMOUSE' and event.value=='PRESS' and y>h-52:
            s.menu=('Toolbar',max(2,min(x,w-224)),h-25);return {'RUNNING_MODAL'}
        if event.type in {'MIDDLEMOUSE','RIGHTMOUSE'}:
            if event.value=='RELEASE' and s.drag:
                if s.drag['kind']=='insert_preview':interactive_key(s,c,x,y,w,h,preserve=True)
                if 'before' in s.drag:s.commit(s.drag['before'])
                s.drag=None;return {'RUNNING_MODAL'}
            if event.value=='PRESS':
                if s.tool in {'ADD','EDITKEY'} and event.type=='MIDDLEMOUSE':
                    if s.tool=='ADD':s.drag={'kind':'insert_preview','start':(x,y),'end':(x,y)}
                    else:interactive_key(s,c,x,y,w,h)
                    return {'RUNNING_MODAL'}
                if s.tool=='EDITKEY' and event.type=='RIGHTMOUSE' and not event.alt:
                    interactive_key(s,c,x,y,w,h,remove=True);return {'RUNNING_MODAL'}
                if s.tool in {'NAVIGATE','NAV_X','ZOOM'}:
                    kind='pan' if s.tool=='ZOOM' and event.type=='MIDDLEMOUSE' else 'zoom_drag'
                    s.drag={'kind':kind,'start':(x,y),'ranges':(s.xmin,s.xmax,s.ymin,s.ymax)}
                    return {'RUNNING_MODAL'}
                if s.tool=='PAN':
                    s.drag={'kind':'zoom_hold','sign':-1 if event.type=='MIDDLEMOUSE' else 1};return {'RUNNING_MODAL'}
                if s.tool=='REGION' and s.editor!='DOPE' and event.type=='MIDDLEMOUSE':
                    side=s.region_hit(x,y,w,h)
                    if side and side!='MOVE':
                        s.drag={'kind':'region','handle':side,'centered':True,'bounds':s.region_bounds(),'start':(x,y),'before':snapshot(s.channels),'selected':[(i,j) for i,j,k in s.selected()]};return {'RUNNING_MODAL'}
                if s.tool in {'MOVE','KEYS','CURVE','MOVE_ONE','REGION'} and s.selected() and not event.alt:
                    s.drag={'kind':'keys','axis':1 if event.type=='MIDDLEMOUSE' else 0,'start':(x,y),'before':snapshot(s.channels),'selected':[(i,j) for i,j,k in s.selected()]}
                    return {'RUNNING_MODAL'}
                if event.type=='MIDDLEMOUSE':s.drag={'kind':'pan','start':(x,y),'ranges':(s.xmin,s.xmax,s.ymin,s.ymax)};return {'RUNNING_MODAL'}
        if event.type=='MOUSEMOVE':
            s.hover=next((tip for xx,yy,ww,hh,action,tip in reversed(s.hits) if xx<=x<xx+ww and yy<=y<yy+hh),'')
            if s.drag:
                d=s.drag
                if d['kind']=='insert_preview':d['end']=(x,y);return {'RUNNING_MODAL'}
                if d['kind']=='zoom_hold':return {'RUNNING_MODAL'}
                dx=x-d['start'][0];dy=y-d['start'][1]
                if d['kind']=='pan':
                    a,b,cc,dd=d['ranges'];l,bot,r,t=s.bounds(w,h);fx=dx/(r-l)*(b-a);fy=dy/(t-bot)*(dd-cc)
                    s.xmin=a-fx;s.xmax=b-fx;s.ymin=cc-fy;s.ymax=dd-fy
                elif d['kind']=='zoom_drag':
                    a,bb,cc,dd=d['ranges'];factor=math.exp(max(-5,min(5,dx/180)))
                    if s.tool=='NAV_X' or (event.shift and abs(dx)>=abs(dy)):fy=1
                    else:fy=factor
                    fx=1 if event.shift and abs(dy)>abs(dx) else factor
                    mx=(a+bb)/2;my=(cc+dd)/2;s.xmin=mx+(a-mx)*fx;s.xmax=mx+(bb-mx)*fx;s.ymin=my+(cc-my)*fy;s.ymax=my+(dd-my)*fy
                elif d['kind']=='retime':
                    from fcurve_tools import retime_markers
                    old=sorted(d['markers'],key=lambda m:m['time']);moving={m['id'] for m in old if m['selected']}
                    changed=True
                    while changed:
                        changed=False
                        for a,bb in s.retime_locks:
                            if a in moving or bb in moving:
                                prior=len(moving);moving.update((a,bb));changed|=len(moving)!=prior
                    delta=s.value(x,y,w,h)[0]-s.value(*d['start'],w,h)[0]
                    marker=next(m for m in old if m['id']==d['marker'])
                    if s.retime_snap and not event.shift:delta=round(marker['time']+delta)-marker['time']
                    for a,bb in zip(old,old[1:]):
                        if a['id'] in moving and bb['id'] not in moving:delta=min(delta,bb['time']-a['time']-.01)
                        if a['id'] not in moving and bb['id'] in moving:delta=max(delta,a['time']-bb['time']+.01)
                    new=[m['time']+(delta if m['id'] in moving else 0) for m in old]
                    restore(s.channels,d['before'])
                    valid=d['anchor_only'] or retime_markers(s.channels,d['before'],[m['time'] for m in old],new,d.get('targets',set()),s.ripple)
                    positions={m['id']:value for m,value in zip(old,new if valid else [marker['time'] for marker in old])}
                    for m in s.retime_markers:m['time']=positions[m['id']]
                    if not valid:s.hover='Retime markers cannot cross locked keys or other markers'
                    s.evaluate(c)
                elif d['kind']=='scrub':
                    frame=s.value(x,y,w,h)[0];c.scene.frame_set(round(frame))
                elif d['kind'] in {'box','zoom_box'}:d['end']=(x,y)
                else:
                    l,b,r,t=s.bounds(w,h);dt=dx/(r-l)*(s.xmax-s.xmin);dv=dy/(t-b)*(s.ymax-s.ymin)
                    if s.editor=='DOPE' or d.get('axis')==0 or event.ctrl and d['kind']=='keys':dv=0
                    if d.get('axis')==1:dt=0
                    if d['kind']=='keys':
                        if s.snap or event.alt:dt=round(dt)
                        if event.shift:dv=round(dv/s.snap_value)*s.snap_value
                    if d['kind']=='keys':
                        restore(s.channels,d['before'])
                        from fcurve_tools import region_transform
                        if s.hle and s.hle.mode=='RELATIVE':dt=0
                        region_transform(s.channels,d['before'],d['selected'],axis=0,delta=dt,ripple=s.ripple)
                        region_transform(s.channels,d['before'],d['selected'],axis=1,delta=dv)
                    elif d['kind']=='region':
                        from fcurve_tools import region_transform
                        restore(s.channels,d['before']);a,bb,cc,dd=d['bounds'];side=d['handle']
                        time_locked=bool(s.hle and s.hle.mode=='RELATIVE')
                        if time_locked:dt=0
                        if side=='MOVE':
                            region_transform(s.channels,d['before'],d['selected'],axis=0,delta=dt,ripple=s.ripple)
                            region_transform(s.channels,d['before'],d['selected'],axis=1,delta=dv)
                        else:
                            if ('L' in side or 'R' in side) and not time_locked:
                                pivot=(a+bb)/2 if d.get('centered') else bb if 'L' in side else a;edge=a if 'L' in side else bb
                                if event.alt:
                                    candidates=[old['co'][0] for keys in d['before'] for old in keys]
                                    if candidates:dt=min(candidates,key=lambda value:abs(value-edge-dt))-edge
                                scale=max(.001,(edge+dt-pivot)/(edge-pivot)) if abs(edge-pivot)>1e-8 else 1
                                region_transform(s.channels,d['before'],d['selected'],axis=0,scale=scale,pivot=pivot,ripple=s.ripple)
                            if 'B' in side or 'T' in side:
                                pivot=(cc+dd)/2 if d.get('centered') else dd if 'B' in side else cc;edge=cc if 'B' in side else dd
                                scale=max(.001,(edge+dv-pivot)/(edge-pivot)) if abs(edge-pivot)>1e-8 else 1
                                region_transform(s.channels,d['before'],d['selected'],axis=1,scale=scale,pivot=pivot)
                    elif d['kind']=='scale':
                        restore(s.channels,d['before'])
                        axis=0 if abs(dx)>=abs(dy) else 1;factor=max(.001,1+(dx if axis==0 else dy)/150)
                        if axis==0 and s.hle and s.hle.mode=='RELATIVE':factor=1
                        for i,j in d['selected']:
                            if s.channels[i].lock:continue
                            k=s.channels[i].keyframe_points[j];old=d['before'][i][j]
                            for attr,source in [('co','co'),('handle_left','left'),('handle_right','right')]:
                                vec=list(old[source]);vec[axis]=s.pivot[axis]+(vec[axis]-s.pivot[axis])*factor;setattr(k,attr,vec)
                    elif d['kind']=='handle':
                        restore(s.channels,d['before']);hi,hj,side=d['handle']
                        for i,j in d['selected']:
                            if s.channels[i].lock:continue
                            k=s.channels[i].keyframe_points[j];old=d['before'][i][j];origin=old['left' if side=='handle_left' else 'right'];base=old['co']
                            vx=origin[0]-base[0];vy=origin[1]-base[1];nx=vx+dt;ny=vy+dv
                            if event.shift:
                                length=math.hypot(vx,vy);new=math.hypot(nx,ny)
                                if new:nx*=length/new;ny*=length/new
                            elif event.ctrl:
                                norm=vx*vx+vy*vy;factor=(nx*vx+ny*vy)/norm if norm else 1;nx=vx*factor;ny=vy*factor
                            mode='ALIGNED' if old['lt']!='FREE' and old['rt']!='FREE' else 'FREE'
                            k.handle_left_type=k.handle_right_type=mode;setattr(k,side,(base[0]+nx,base[1]+ny))
                    s.evaluate(c)
            return {'RUNNING_MODAL'}
        if event.type=='RIGHTMOUSE' and event.value=='PRESS':
            s.menu=('Keys',max(2,min(x,w-224)),max(200,min(y,h-25)));return {'RUNNING_MODAL'}
        if event.type=='LEFTMOUSE':
            if event.value=='RELEASE':
                if s.drag:
                    d=s.drag
                    if d['kind']=='zoom_box':
                        x0,y0=d['start'];x1,y1=d['end']
                        if abs(x1-x0)>5 and abs(y1-y0)>5:
                            a,cc=s.value(min(x0,x1),min(y0,y1),w,h);bb,dd=s.value(max(x0,x1),max(y0,y1),w,h);s.xmin=a;s.xmax=bb;s.ymin=cc;s.ymax=dd
                        else:s.frame_all()
                    elif d['kind']=='box':
                        x0,y0=d['start'];x1,y1=d['end']
                        for i,fc in enumerate(s.channels):
                            if i in s.hidden:continue
                            for k in fc.keyframe_points:
                                px,py=s.key_point(i,k,w,h)
                                if min(x0,x1)<=px<=max(x0,x1) and (s.tool=='REGION' or min(y0,y1)<=py<=max(y0,y1)):k.select_control_point=True
                    elif 'before' in d:s.commit(d['before'])
                s.drag=None;return {'RUNNING_MODAL'}
            if event.value=='PRESS':
                hit=next((a for xx,yy,ww,hh,a,tip in reversed(s.hits) if xx<=x<xx+ww and yy<=y<yy+hh),None)
                if hit:
                    if hit.startswith('menu:'):s.menu=(hit[5:],max(2,min(x,w-224)),h-25)
                    elif hit.startswith('field:'):s.entry={'field':hit[6:],'text':''}
                    elif hit.startswith('channel:'):
                        s.active=int(hit.split(':')[1])
                        if event.shift:
                            if s.active in s.hidden:s.hidden.remove(s.active)
                            else:s.hidden.add(s.active)
                            for k in s.channels[s.active].keyframe_points:k.select_control_point=s.active not in s.hidden
                        else:
                            s.hidden=set(range(len(s.channels)))-{s.active}
                            for i,fc in enumerate(s.channels):
                                for k in fc.keyframe_points:k.select_control_point=i==s.active
                    else:s.menu=None;command(s,c,hit)
                    return {'RUNNING_MODAL'}
                if s.menu:s.menu=None;return {'RUNNING_MODAL'}
                l,b,r,t=s.bounds(w,h)
                if x>=l and y<b:s.drag={'kind':'scrub','start':(x,y)};c.scene.frame_set(round(s.value(x,y,w,h)[0]));return {'RUNNING_MODAL'}
                if not (l<=x<=r and b<=y<=t):return {'RUNNING_MODAL'}
                if s.tool in {'ADD','REMOVE'}:
                    interactive_key(s,c,x,y,w,h,remove=s.tool=='REMOVE');return {'RUNNING_MODAL'}
                if s.tool in {'NAVIGATE','NAV_X'}:
                    s.drag={'kind':'pan','start':(x,y),'ranges':(s.xmin,s.xmax,s.ymin,s.ymax)};return {'RUNNING_MODAL'}
                if s.tool=='ZOOM':s.drag={'kind':'zoom_box','start':(x,y),'end':(x,y)};return {'RUNNING_MODAL'}
                if s.tool=='MOVE' and s.selected():
                    s.drag={'kind':'keys','start':(x,y),'before':snapshot(s.channels),'selected':[(i,j) for i,j,k in s.selected()]};return {'RUNNING_MODAL'}
                if s.tool=='REGION' and s.editor!='DOPE':
                    side=s.region_hit(x,y,w,h)
                    if side:s.drag={'kind':'region','handle':side,'bounds':s.region_bounds(),'start':(x,y),'before':snapshot(s.channels),'selected':[(i,j) for i,j,k in s.selected()]}
                    else:
                        if not event.shift:
                            for fc in s.channels:
                                for k in fc.keyframe_points:k.select_control_point=False
                        s.drag={'kind':'box','start':(x,y),'end':(x,y)}
                    return {'RUNNING_MODAL'}
                if s.tool=='PAN':s.drag={'kind':'pan','start':(x,y),'ranges':(s.xmin,s.xmax,s.ymin,s.ymax)};return {'RUNNING_MODAL'}
                if s.tool=='BOX' or s.tool=='REGION' and s.editor=='DOPE':s.drag={'kind':'box','start':(x,y),'end':(x,y)};return {'RUNNING_MODAL'}
                if s.tool=='SCALE':
                    if s.pivot is None:s.pivot=s.value(x,y,w,h)
                    else:s.drag={'kind':'scale','start':(x,y),'before':snapshot(s.channels),'selected':[(i,j) for i,j,k in s.selected()]}
                    return {'RUNNING_MODAL'}
                handle=s.handle_hit(x,y,w,h)
                if handle and (s.priority or not s.key_hit(x,y,w,h)):s.drag={'kind':'handle','handle':handle,'selected':[(i,j) for i,j,k in s.selected()],'start':(x,y),'before':snapshot(s.channels)};return {'RUNNING_MODAL'}
                hit=s.key_hit(x,y,w,h)
                if hit:
                    i,j=hit;k=s.channels[i].keyframe_points[j];s.active=i
                    if event.ctrl:k.select_control_point=not k.select_control_point
                    elif event.shift:k.select_control_point=True
                    elif not k.select_control_point:
                        for fc in s.channels:
                            for key in fc.keyframe_points:key.select_control_point=False
                        k.select_control_point=True
                    if k.select_control_point:s.drag={'kind':'keys','start':(x,y),'before':snapshot(s.channels),'selected':[hit] if s.tool=='MOVE_ONE' else [(i,j) for i,j,k in s.selected()]}
                else:
                    nearest=None;distance=6
                    frame,value=s.value(x,y,w,h)
                    for i,fc in enumerate(s.channels):
                        if i in s.hidden or s.editor=='DOPE':continue
                        px,py=s.point(frame,fc.evaluate(frame),w,h)
                        if abs(py-y)<distance:nearest=i;distance=abs(py-y)
                    if nearest is not None:
                        s.active=nearest
                        for i,fc in enumerate(s.channels):
                            for k in fc.keyframe_points:k.select_control_point=(i==nearest) or (event.shift and k.select_control_point)
                        if s.tool=='CURVE':s.drag={'kind':'keys','start':(x,y),'before':snapshot(s.channels),'selected':[(i,j) for i,j,k in s.selected()]}
                        return {'RUNNING_MODAL'}
                    if not event.shift:
                        for fc in s.channels:
                            for k in fc.keyframe_points:k.select_control_point=False
                    s.drag={'kind':'box','start':(x,y),'end':(x,y)}
                return {'RUNNING_MODAL'}
        if event.value=='PRESS':
            if s.tool=='RETIME' and event.type=='DEL':
                for marker in list(s.retime_markers):
                    if marker['selected']:remove_retime_marker(s,marker['id'])
                return {'RUNNING_MODAL'}
            if s.tool=='RETIME' and event.ctrl and event.type=='A':
                for marker in s.retime_markers:marker['selected']=not event.shift
                return {'RUNNING_MODAL'}
            if s.tool=='RETIME' and event.ctrl and event.type in {'X','C','V'}:return {'RUNNING_MODAL'}
            if s.tool=='RETIME' and event.ctrl and event.type in {'LEFT_ARROW','RIGHT_ARROW'}:
                delta=-1 if event.type=='LEFT_ARROW' else 1
                old=sorted(s.retime_markers,key=lambda m:m['time']);values=[m['time']+(delta if m['selected'] else 0) for m in old]
                if all(bb>a for a,bb in zip(values,values[1:])):
                    for marker,value in zip(old,values):marker['time']=value
                return {'RUNNING_MODAL'}
            action=None
            if event.ctrl:action={'Z':'redo' if event.shift else 'undo','Y':'redo','C':'copy','X':'cut','V':'paste','S':'curve_save','O':'curve_open','A':'select_none' if event.shift else 'select_all'}.get(event.type)
            elif event.alt and not event.shift:action={'LEFT_ARROW':'time452:PREVIOUS','RIGHT_ARROW':'time452:NEXT','HOME':'time452:FIRST','END':'time452:LAST'}.get(event.type)
            elif event.shift:action={'E':'edit_key_tool','A':'handle:AUTO_CLAMPED','ZERO':'flatten','B':'zero_length'}.get(event.type)
            else:action={'Q':'region_tool','Y':'select_tool','T':'key_tool','N':'curve_tool','B':'scale_tool','V':'move_tool','P':'priority','A':'frame_all','R':'playback_range','COMMA':'previous','PERIOD':'next','DEL':'delete','HOME':'frame_all','F':'frame_selected','I':'add_tool','D':'remove_tool','H':'handles','LEFT_ARROW':'previous','RIGHT_ARROW':'next'}.get(event.type)
            if action:command(s,c,action)
        return {'RUNNING_MODAL'}

class OPENXSI_OT_fcurve_file(bpy.types.Operator):
    bl_idname='openxsi.fcurve_file';bl_label='Fcurve File'
    filepath:bpy.props.StringProperty(subtype='FILE_PATH')
    filter_glob:bpy.props.StringProperty(default='*.fraw2',options={'HIDDEN'})
    session_id:bpy.props.StringProperty()
    save:bpy.props.BoolProperty(default=False)
    def invoke(self,c,event):
        self.filepath='Curve.fraw2';c.window_manager.fileselect_add(self);return {'RUNNING_MODAL'}
    def execute(self,c):
        from pathlib import Path
        from fcurve_tools import dumps,loads
        s=SESSIONS.get(int(self.session_id))
        if not s or not s.channels:return {'CANCELLED'}
        fps=c.scene.render.fps/c.scene.render.fps_base
        try:
            if self.save:
                items=[(i,fc) for i,fc in enumerate(s.channels) if i not in s.hidden]
                path=Path(self.filepath)
                if path.suffix.lower()!='.fraw2':path=path.with_suffix('.fraw2')
                text=dumps([fc for i,fc in items],[friendly(s.owner(i),fc) for i,fc in items],fps)
                path.write_text(text,encoding='utf-8')
            else:
                data=loads(Path(self.filepath).read_text(encoding='utf-8-sig'),fps)[0]
                fc=s.channels[s.active]
                if fc.lock:raise ValueError('The destination curve is locked')
                before=snapshot(s.channels);replacement=snapshot(s.channels);replacement[s.active]=data['keys']
                replacement.settings[s.active]['extrapolation']='LINEAR' if data['extrapolation']==2 else 'CONSTANT'
                replacement.settings[s.active]['cycles']=[('REPEAT_OFFSET','REPEAT_OFFSET')] if data['extrapolation']==4 else [('REPEAT','REPEAT')] if data['extrapolation']==3 else []
                restore(s.channels,replacement);s.commit(before);s.evaluate(c);s.frame_all()
        except (ValueError,OSError,IndexError,OverflowError) as error:
            self.report({'ERROR'},str(error));return {'CANCELLED'}
        return {'FINISHED'}

def bind_activated_window(window):
    # WINDOW_ACTIVATE is delivered to this specific canvas. Never infer a handle
    # from a title shared with another editor or persist handles across processes.
    import sys,os
    if sys.platform!='win32' or bpy.app.background:return
    import window_chrome,quit_guard
    cc,ww,user,dwm,callback=window_chrome._api();handle=user.GetForegroundWindow()
    pid=ww.DWORD();user.GetWindowThreadProcessId(handle,cc.byref(pid))
    name=cc.create_unicode_buffer(128);user.GetClassNameW(handle,name,128)
    if pid.value==os.getpid() and name.value.startswith('GHOST_WindowClass'):
        window.screen['openxsi_native_handle']=int(handle);quit_guard.watch_editor(handle)


def maintain():
    windows={window.as_pointer():window for window in bpy.context.window_manager.windows}
    for pointer,s in list(SESSIONS.items()):
        if pointer not in windows:
            if s.hle:s.hle.close()
            SESSIONS.pop(pointer,None);continue
        window=windows[pointer]
        handle=window.screen.get('openxsi_native_handle')
        if handle and not bpy.app.background:
            import sys,os
            if sys.platform=='win32':
                import window_chrome
                cc,ww,user,dwm,callback=window_chrome._api();pid=ww.DWORD();user.GetWindowThreadProcessId(handle,cc.byref(pid))
                if pid.value==os.getpid():
                    title=cc.create_unicode_buffer(512);user.GetWindowTextW(handle,title,512)
                    caption='Animation Editor - '+('Dopesheet' if s.editor=='DOPE' else 'Fcurve Editor')+' | OpenXSI'
                    if title.value!=caption:
                        user.SetWindowTextW.argtypes=[ww.HWND,ww.LPCWSTR];user.SetWindowTextW(handle,caption)
        if s.drag and s.drag['kind']=='zoom_hold':
            factor=.9 if s.drag['sign']<0 else 1/.9;mx=(s.xmin+s.xmax)/2;my=(s.ymin+s.ymax)/2
            s.xmin=mx+(s.xmin-mx)*factor;s.xmax=mx+(s.xmax-mx)*factor;s.ymin=my+(s.ymin-my)*factor;s.ymax=my+(s.ymax-my)*factor
        if s.tracking and not s.drag and not s.entry and not s.hle:
            active=window.view_layer.objects.active
            selected=[obj for obj in window.view_layer.objects if obj.select_get(view_layer=window.view_layer) and curves(obj)]
            selected.sort(key=lambda obj:(obj!=active,obj.name))
            names=[obj.name for obj in selected]
            if names!=s.object_names:
                s.buffer=[];s.buffer_state=None;s.buffer_signature=None
                s.object_names=names;s.object_name=names[0] if names else ''; s.hidden.clear();s.active=0;s.undo.clear();s.redo.clear();s.frame_all()
        remember(window,s)
        for area in window.screen.areas:area.tag_redraw()
    return .2


STATE_FIELDS=('editor','object_names','tracking','xmin','xmax','ymin','ymax','handles','snap','snap_value','ripple','input_mode','priority','channel_scroll','panel_transform','panel_extra','retime_snap','retime_clear')

def remember(window,session):
    # Store only serializable display state; F-curves remain native scene data.
    state={name:getattr(session,name) for name in STATE_FIELDS}
    encoded=json.dumps(state)
    if window.screen.get('openxsi_fcurve_state')!=encoded:window.screen['openxsi_fcurve_state']=encoded

def start_canvas(window,session):
    area=window.screen.areas[0];area.type='VIEW_3D';space=area.spaces.active
    space.show_region_header=False;space.show_region_toolbar=False;space.show_region_ui=False;space.show_gizmo=False
    space.overlay.show_overlays=False
    SESSIONS[window.as_pointer()]=session
    def begin():
        if window.as_pointer() not in {w.as_pointer() for w in bpy.context.window_manager.windows}:return None
        with bpy.context.temp_override(window=window,area=area,region=next(r for r in area.regions if r.type=='WINDOW')):bpy.ops.openxsi.fcurve_editor('INVOKE_DEFAULT')
        return None
    if not bpy.app.background:bpy.app.timers.register(begin,first_interval=.15)
    area.tag_redraw()

def configure(window,obj):
    window.screen['openxsi_animation_editor']=True;window.screen['openxsi_dedicated_fcurve']=True
    session=Session(obj);start_canvas(window,session);remember(window,session)

@persistent
def before_save(_):
    for window in bpy.context.window_manager.windows:
        session=SESSIONS.get(window.as_pointer())
        if not session:continue
        # Bake the current high-level result, never save orphan temporary masters.
        if session.hle:
            display={name:getattr(session,name) for name in STATE_FIELDS}
            with bpy.context.temp_override(window=window):command(session,bpy.context,'hle')
            for name,value in display.items():setattr(session,name,value)
        remember(window,session)

@persistent
def before_load(_):
    LOAD_HANDLES.clear()
    for window in bpy.context.window_manager.windows:
        if window.screen.get('openxsi_dedicated_fcurve'):
            LOAD_HANDLES[window.as_pointer()]=window.screen.get('openxsi_native_handle')
    for session in list(SESSIONS.values()):
        if session.hle:session.hle.close()
    SESSIONS.clear()

@persistent
def after_load(_):
    for window in bpy.context.window_manager.windows:
        if not window.screen.get('openxsi_dedicated_fcurve'):continue
        try:state=json.loads(window.screen.get('openxsi_fcurve_state','{}'))
        except (ValueError,TypeError):state={}
        names=[name for name in state.get('object_names',[]) if bpy.data.objects.get(name)]
        obj=bpy.data.objects.get(names[0]) if names else window.view_layer.objects.active
        if not obj:continue
        session=Session(obj)
        for name in STATE_FIELDS:
            if name in state:setattr(session,name,state[name])
        session.object_names=names or [obj.name];session.object_name=session.object_names[0]
        if session.xmax<=session.xmin or session.ymax<=session.ymin:session.frame_all()
        # Native window handles cannot be reused after a file load.
        if 'openxsi_native_handle' in window.screen:del window.screen['openxsi_native_handle']
        handle=LOAD_HANDLES.get(window.as_pointer())
        if handle:window.screen['openxsi_native_handle']=handle
        start_canvas(window,session)
    LOAD_HANDLES.clear()
    if not bpy.app.background and not bpy.app.timers.is_registered(maintain):bpy.app.timers.register(maintain,first_interval=.2)


def register():
    global DRAW
    for handlers,callback in [(bpy.app.handlers.save_pre,before_save),(bpy.app.handlers.load_pre,before_load),(bpy.app.handlers.load_post,after_load)]:
        if callback not in handlers:handlers.append(callback)
    bpy.utils.register_class(OPENXSI_OT_fcurve_editor);bpy.utils.register_class(OPENXSI_OT_fcurve_file)
    if not bpy.app.background:bpy.app.timers.register(maintain,first_interval=.2)
    DRAW=bpy.types.SpaceView3D.draw_handler_add(draw,(),'WINDOW','POST_PIXEL')

def unregister():
    global DRAW
    for handlers,callback in [(bpy.app.handlers.save_pre,before_save),(bpy.app.handlers.load_pre,before_load),(bpy.app.handlers.load_post,after_load)]:
        if callback in handlers:handlers.remove(callback)
    if DRAW:bpy.types.SpaceView3D.draw_handler_remove(DRAW,'WINDOW');DRAW=None
    if bpy.app.timers.is_registered(maintain):bpy.app.timers.unregister(maintain)
    for session in SESSIONS.values():
        if session.hle:session.hle.close()
    SESSIONS.clear();bpy.utils.unregister_class(OPENXSI_OT_fcurve_file);bpy.utils.unregister_class(OPENXSI_OT_fcurve_editor)
