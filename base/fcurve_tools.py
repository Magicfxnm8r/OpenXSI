"""Curve transformations and validated Softimage continuous FRAW2 interchange."""
import math

def move_key(key,axis,value):
    delta=value-key.co[axis]
    key.co[axis]=value;key.handle_left[axis]+=delta;key.handle_right[axis]+=delta

def slope_value(key,side,kind):
    handle=getattr(key,'handle_'+side);dx=handle.x-key.co.x;dy=handle.y-key.co.y
    if kind=='length':return math.hypot(dx,dy)
    if side=='left':dx=-dx;dy=-dy
    value=math.degrees(math.atan2(dy,dx)) if abs(dx)+abs(dy)>1e-12 else 0
    return 0.0 if abs(value)<1e-10 else value


def numeric(session,field,expression):
    selected=session.selected()
    if not selected:return
    suffix=expression[-1:] if expression[-1:] in {'+','-','*','/'} else ''
    raw=expression[:-1] if suffix else expression
    if field=='frame' and ':' in raw:
        import bpy
        pieces=raw.split(':')
        if len(pieces)!=4:raise ValueError('Use HH:MM:SS:FF')
        hh,mm,ss,ff=[float(x) for x in pieces];fps=bpy.context.scene.render.fps/bpy.context.scene.render.fps_base
        if min(hh,mm,ss,ff)<0 or mm>=60 or ss>=60 or ff>=fps:raise ValueError('Invalid time code')
        number=((hh*60+mm)*60+ss)*fps+ff
    else:
        import ast,operator
        operations={ast.Add:operator.add,ast.Sub:operator.sub,ast.Mult:operator.mul,ast.Div:operator.truediv}
        def calculate(node):
            if isinstance(node,ast.Constant) and type(node.value) in {int,float}:return float(node.value)
            if isinstance(node,ast.UnaryOp) and isinstance(node.op,(ast.UAdd,ast.USub)):return calculate(node.operand)*(1 if isinstance(node.op,ast.UAdd) else -1)
            if isinstance(node,ast.BinOp) and type(node.op) in operations:return operations[type(node.op)](calculate(node.left),calculate(node.right))
            raise ValueError('Only arithmetic expressions are supported')
        try:
            if len(raw)>128:raise ValueError('Expression too long')
            number=calculate(ast.parse(raw,mode='eval').body)
        except (SyntaxError,ZeroDivisionError,OverflowError,RecursionError) as error:raise ValueError('Invalid numeric expression') from error
    if not math.isfinite(number) or (suffix=='/' and number==0):raise ValueError('Invalid numeric value')
    if field in {'left_angle','left_length','right_angle','right_length'}:
        side,kind=field.split('_')
        for i,j,key in selected:
            if session.channels[i].lock:continue
            angle=slope_value(key,side,'angle');length=slope_value(key,side,'length')
            previous=angle if kind=='angle' else length
            value=previous+number if suffix=='+' else previous-number if suffix=='-' else previous*number if suffix=='*' else previous/number if suffix=='/' else number
            if kind=='angle':angle=max(-90,min(90,value))
            else:length=max(0,value)
            rad=math.radians(angle);sign=-1 if side=='left' else 1
            other='right' if side=='left' else 'left';other_length=slope_value(key,other,'length')
            linked=key.handle_left_type!='FREE' and key.handle_right_type!='FREE'
            key.handle_left_type=key.handle_right_type='ALIGNED' if linked else 'FREE'
            setattr(key,'handle_'+side,(key.co.x+sign*length*math.cos(rad),key.co.y+sign*length*math.sin(rad)))
            if linked:setattr(key,'handle_'+other,(key.co.x-sign*other_length*math.cos(rad),key.co.y-sign*other_length*math.sin(rad)))
        return
    if field in {'left_x','left_y','right_x','right_y'}:
        side='handle_left' if field.startswith('left') else 'handle_right';axis=0 if field.endswith('x') else 1
        if field=='left_x':number=-abs(number)
        for i,j,key in selected:
            if session.channels[i].lock:continue
            key.handle_left_type=key.handle_right_type='FREE'
            vec=getattr(key,side);vec[axis]=key.co[axis]+number
        return
    axis=0 if field in {'frame','sx'} else 1
    if field in {'sx','sy'}:suffix='*'
    pivot=min(key.co.x for i,j,key in selected) if axis==0 else 0
    active=selected[-1][2].co[axis]
    for i,j,key in selected:
        if session.channels[i].lock:continue
        if suffix in {'*','/'}:
            scale=number if suffix=='*' else 1/number
            for vec in [key.co,key.handle_left,key.handle_right]:vec[axis]=pivot+(vec[axis]-pivot)*scale
        else:
            delta=(number if suffix=='+' else -number) if suffix else number-active
            move_key(key,axis,key.co[axis]+delta)

def insert_preserving_shape(curve,frame):
    keys=list(curve.keyframe_points)
    existing=next((key for key in keys if abs(key.co.x-frame)<1e-5),None)
    if existing:return existing
    left=next((key for key in reversed(keys) if key.co.x<frame),None)
    right=next((key for key in keys if key.co.x>frame),None)
    value=curve.evaluate(frame)
    if not left or not right:
        endpoint=left or right
        saved=(tuple(endpoint.handle_left),tuple(endpoint.handle_right)) if endpoint else None
        linear=curve.extrapolation=='LINEAR'
        kind='LINEAR' if linear else 'CONSTANT'
        key=curve.keyframe_points.insert(frame,value);key.interpolation=kind
        if endpoint:
            # Locate the adjacent endpoint after native key-array reallocation.
            endpoint=max((k for k in curve.keyframe_points if k.co.x<frame),key=lambda k:k.co.x) if left else min((k for k in curve.keyframe_points if k.co.x>frame),key=lambda k:k.co.x)
            endpoint.handle_left_type=endpoint.handle_right_type='FREE';endpoint.handle_left=saved[0];endpoint.handle_right=saved[1]
            if left:endpoint.interpolation=kind
        curve.update();return key
    kind=left.interpolation
    if kind!='BEZIER':
        left_frame=left.co.x;right_frame=right.co.x
        old=[(k.co.x,tuple(k.handle_left),tuple(k.handle_right)) for k in (left,right)]
        value=left.co.y+(right.co.y-left.co.y)*(frame-left.co.x)/(right.co.x-left.co.x) if kind=='LINEAR' else left.co.y if kind=='CONSTANT' else value
        curve.keyframe_points.insert(frame,value)
        for old_frame,lh,rh in old:
            original=next(k for k in curve.keyframe_points if abs(k.co.x-old_frame)<1e-5)
            original.handle_left_type=original.handle_right_type='FREE';original.handle_left=lh;original.handle_right=rh
        key=next(k for k in curve.keyframe_points if abs(k.co.x-frame)<1e-5);key.interpolation=kind;curve.update();return key
    p0=tuple(left.co);p1=tuple(left.handle_right);p2=tuple(right.handle_left);p3=tuple(right.co)
    # Blender shortens overlapping handle X spans for evaluation.
    span=p3[0]-p0[0];total=abs(p1[0]-p0[0])+abs(p3[0]-p2[0])
    if total>span:
        factor=span/total;p1=tuple(p0[i]+(p1[i]-p0[i])*factor for i in range(2));p2=tuple(p3[i]+(p2[i]-p3[i])*factor for i in range(2))
    def mix(a,b,t):return tuple(a[i]+(b[i]-a[i])*t for i in range(2))
    lo,hi=0.,1.
    for _ in range(48):
        t=(lo+hi)/2;a=mix(p0,p1,t);b=mix(p1,p2,t);cc=mix(p2,p3,t);d=mix(a,b,t);e=mix(b,cc,t);point=mix(d,e,t)
        if point[0]<frame:lo=t
        else:hi=t
    left_frame=left.co.x;right_frame=right.co.x
    original=[(key.co.x,tuple(key.handle_left),tuple(key.handle_right),key.handle_left_type,key.handle_right_type) for key in keys]
    curve.keyframe_points.insert(frame,point[1],options={'FAST'})
    # Native insertion adjusts neighboring weights. Restore them after insertion,
    # then install the exact de Casteljau subdivision handles.
    for old_frame,lh,rh,lt,rt in original:
        old=next(key for key in curve.keyframe_points if abs(key.co.x-old_frame)<1e-5)
        old.handle_left_type=lt if old_frame not in {left_frame,right_frame} else 'FREE'
        old.handle_right_type=rt if old_frame not in {left_frame,right_frame} else 'FREE'
        old.handle_left=lh;old.handle_right=rh
        if old_frame==left_frame:old.handle_right=a
        if old_frame==right_frame:old.handle_left=cc
    key=next(key for key in curve.keyframe_points if abs(key.co.x-frame)<1e-5)
    key.interpolation='BEZIER';key.handle_left_type=key.handle_right_type='FREE'
    key.handle_left=d;key.handle_right=e;curve.update();return key



def dumps(curves,names,fps):
    result=[]
    from fcurve_constraints import flags
    for fc,name in zip(curves,names):
        if any(flags(fc,key) for key in fc.keyframe_points):raise ValueError('FRAW2 export of key-axis locks is not implemented')
        if fc.sampled_points:raise ValueError('Convert sampled curves to keys before FRAW2 export')
        cycle=next((m for m in fc.modifiers if m.type=='CYCLES'),None)
        extrap=4 if cycle and cycle.mode_after=='REPEAT_OFFSET' else 3 if cycle else 2 if fc.extrapolation=='LINEAR' else 1
        result.extend(['Start_FCurve',name.replace('\n',' '),f'{len(fc.keyframe_points)} 20 {extrap} 0 -1.79769e308 1.79769e308 3 0'])
        for k in fc.keyframe_points:
            constraints=260 if k.handle_left_type in {'AUTO','AUTO_CLAMPED'} and k.handle_right_type==k.handle_left_type else 4 if k.handle_left_type==k.handle_right_type=='ALIGNED' else 0
            kind={'CONSTANT':1,'LINEAR':2,'BEZIER':3}.get(k.interpolation)
            if kind is None:raise ValueError('FRAW2 export supports Constant, Linear and Spline keys only')
            values=[0,k.co.x/fps,k.co.y,(k.handle_right.x-k.co.x)/fps,k.handle_right.y-k.co.y,(k.handle_left.x-k.co.x)/fps,k.handle_left.y-k.co.y,constraints,kind]
            result.append(' '.join(f'{v:.12g}' for v in values))
        result.append('End_FCurve')
    return '\n'.join(result)+'\n'

def loads(text,fps):
    lines=[line.strip() for line in text.splitlines() if line.strip()];index=0;result=[]
    while index<len(lines):
        if lines[index]!='Start_FCurve':raise ValueError('Expected Start_FCurve')
        if index+2>=len(lines):raise ValueError('Incomplete FRAW2 header')
        name=lines[index+1];header=lines[index+2].split();index+=3
        if len(header)!=8:raise ValueError('Invalid FRAW2 curve header')
        count=int(header[0]);kind=int(header[1]);extrap=int(header[2])
        if kind!=20 or extrap not in {1,2,3,4} or count<0 or count>100000:raise ValueError('Only continuous standard FRAW2 curves are supported')
        keys=[];previous=-math.inf
        for row in range(count):
            if index>=len(lines):raise ValueError('Missing FRAW2 keys')
            values=[float(v) for v in lines[index].split()];index+=1
            if len(values)!=9 or values[0]!=0 or not all(math.isfinite(v) for v in values):raise ValueError('Discontinuous/raw FRAW2 keys are unsupported')
            _,time,value,rx,ry,lx,ly,constraints,segment=values
            if int(constraints)&(1|2|8|16|32):raise ValueError('FRAW2 key constraint locks are unsupported')
            if not all(math.isfinite(v) and abs(v)<1e30 for v in [time*fps,value,(time+rx)*fps,value+ry,(time+lx)*fps,value+ly]):raise ValueError('FRAW2 coordinates exceed supported bounds')
            if time<=previous:raise ValueError('Key times must increase')
            previous=time
            if int(segment) not in {0,1,2,3}:raise ValueError('Unsupported FRAW2 interpolation')
            mode={0:keys[-1]['interpolation'] if keys else 'BEZIER',1:'CONSTANT',2:'LINEAR',3:'BEZIER'}[int(segment)]
            # Preserve explicit imported tangent vectors rather than recomputing them.
            keys.append(dict(co=(time*fps,value),left=((time+lx)*fps,value+ly),right=((time+rx)*fps,value+ry),lt='ALIGNED' if int(constraints)&4 else 'FREE',rt='ALIGNED' if int(constraints)&4 else 'FREE',interpolation=mode,easing='AUTO',selected=True))
        if index>=len(lines) or lines[index]!='End_FCurve':raise ValueError('Expected End_FCurve')
        index+=1;result.append(dict(name=name,keys=keys,extrapolation=extrap))
    if not result:raise ValueError('No curves found')
    return result


def region_transform(curves,before,selected,axis=0,scale=1,pivot=0,delta=0,ripple=False):
    """Transform a selected region while preserving keys beyond its boundaries."""
    selected=set(selected)
    if not selected:return
    if axis==0:
        # Prevent region boundaries crossing stationary neighboring keys.
        lower=-math.inf;upper=math.inf
        for i,fc in enumerate(curves):
            if fc.lock:continue
            times=[saved['co'][0] for j,saved in enumerate(before[i]) if (i,j) in selected]
            if not times:continue
            lo,hi=min(times),max(times)
            left=[saved['co'][0] for j,saved in enumerate(before[i]) if (i,j) not in selected and saved['co'][0]<lo]
            right=[saved['co'][0] for j,saved in enumerate(before[i]) if (i,j) not in selected and saved['co'][0]>hi]
            if left:lower=max(lower,max(left)+.01-(pivot+(lo-pivot)*scale))
            if right and not ripple:upper=min(upper,min(right)-.01-(pivot+(hi-pivot)*scale))
        delta=min(upper,max(lower,delta))
    for i,fc in enumerate(curves):
        if fc.lock:continue
        times=[saved['co'][0] for j,saved in enumerate(before[i]) if (i,j) in selected]
        end=max(times) if times else math.inf
        shift=pivot+(end-pivot)*scale+delta-end if times else 0
        for j,key in enumerate(fc.keyframe_points):
            old=before[i][j]
            if (i,j) in selected:
                for attr,source in [('co','co'),('handle_left','left'),('handle_right','right')]:
                    getattr(key,attr)[axis]=pivot+(old[source][axis]-pivot)*scale+delta
            elif ripple and axis==0 and old['co'][0]>end:
                for attr,source in [('co','co'),('handle_left','left'),('handle_right','right')]:getattr(key,attr)[0]=old[source][0]+shift


def retime_markers(curves,before,old_markers,new_markers,targets,ripple=True):
    """Piecewise linear timewarp; values stay fixed and tangent times follow it."""
    if not old_markers or len(old_markers)!=len(new_markers):return False
    if any(b<=a for a,b in zip(new_markers,new_markers[1:])):return False
    mappings=[]
    for i,curve in enumerate(curves):
        if i not in targets or curve.lock:mappings.append(None);continue
        anchors=list(zip(old_markers,new_markers))
        # Locked keys are stationary anchors in this curve's timewarp.
        anchors.extend((old['co'][0],old['co'][0]) for old in before[i] if old.get('constraints',0)&1)
        if not ripple:
            left=[old['co'][0] for old in before[i] if old['co'][0]<old_markers[0]]
            right=[old['co'][0] for old in before[i] if old['co'][0]>old_markers[-1]]
            if left:anchors.append((max(left),max(left)))
            if right:anchors.append((min(right),min(right)))
        merged={}
        for a,b in anchors:
            if a in merged and abs(merged[a]-b)>1e-6:return False
            merged[a]=b
        anchors=sorted(merged.items())
        if any(d<=b for (a,b),(cc,d) in zip(anchors,anchors[1:])):return False
        mappings.append(anchors)
    for i,curve in enumerate(curves):
        anchors=mappings[i]
        if anchors is None:continue
        def warp(x):
            if x<=anchors[0][0]:return x+anchors[0][1]-anchors[0][0] if ripple else x
            if x>=anchors[-1][0]:return x+anchors[-1][1]-anchors[-1][0] if ripple else x
            for (a,b),(cc,d) in zip(anchors,anchors[1:]):
                if a<=x<=cc:return b+(x-a)*(d-b)/(cc-a)
            return x
        for key,old in zip(curve.keyframe_points,before[i]):
            for attr,source in [('co','co'),('handle_left','left'),('handle_right','right')]:getattr(key,attr).x=warp(old[source][0])
        from fcurve_constraints import write
        write(curve,[(key.co.x,old.get('constraints',0)) for key,old in zip(curve.keyframe_points,before[i])])
        curve.update()
    return True


def temporary_curves(name):
    import bpy
    action=bpy.data.actions.new(name)
    slot=action.slots.new(id_type='OBJECT',name=name)
    layer=action.layers.new('HLE');strip=layer.strips.new(type='KEYFRAME')
    return action,strip.channelbag(slot,ensure=True).fcurves

class HighLevelEdit:
    """Temporary sculpting curves applied to a frozen set of slave F-curves."""
    def __init__(self,slaves,mode='OFFSET'):
        from fcurve_editor import snapshot
        self.slaves=list(slaves);self.mode=mode;self.baseline=snapshot(self.slaves);self.detached=False
        self.action,collection=temporary_curves('OpenXSI HLE (temporary)')
        self.reference_action,refs=temporary_curves('OpenXSI HLE reference (temporary)')
        self.curves=[];self.references=[]
        all_times=[k.co.x for fc in slaves for k in fc.keyframe_points]
        lo,hi=(min(all_times),max(all_times)) if all_times else (1,100)
        sources=self.slaves if mode=='RELATIVE' else [None]
        for index,source in enumerate(sources):
            fc=collection.new(data_path='["hle_'+str(index)+'"]');ref=refs.new(data_path=fc.data_path)
            if source and source.keyframe_points:
                keys=list(source.keyframe_points);count=max(2,math.ceil(len(keys)/10))
                times=[keys[0].co.x+(keys[-1].co.x-keys[0].co.x)*j/(count-1) for j in range(count)]
                # Low-pass filtering followed by approximately 10:1 resampling.
                span=(keys[-1].co.x-keys[0].co.x)/max(len(keys)-1,1)*5
                points=[(t,sum(source.evaluate(t+span*k/4) for k in range(-4,5))/9) for t in times]
            else:points=[(lo,1 if mode=='SCALE' else 0),(hi,1 if mode=='SCALE' else 0)]
            for curve in [fc,ref]:
                for t,v in points:
                    key=curve.keyframe_points.insert(t,v);key.handle_left_type=key.handle_right_type='AUTO_CLAMPED';key.select_control_point=True
                curve.update()
            self.curves.append(fc);self.references.append(ref)
    def apply(self):
        from fcurve_editor import restore,snapshot
        if self.detached or any(len(fc.keyframe_points)!=len(keys) for fc,keys in zip(self.slaves,self.baseline)):
            restore(self.references,snapshot(self.curves));self.baseline=snapshot(self.slaves);return
        for i,slave in enumerate(self.slaves):
            if slave.lock:continue
            sculpt=self.curves[i if self.mode=='RELATIVE' else 0];reference=self.references[i if self.mode=='RELATIVE' else 0]
            for key,old in zip(slave.keyframe_points,self.baseline[i]):
                for attr,source in [('co','co'),('handle_left','left'),('handle_right','right')]:
                    time,value=old[source];current=sculpt.evaluate(time);initial=reference.evaluate(time)
                    if self.mode=='SCALE':new=value*(current/initial if abs(initial)>1e-6 else 1)
                    else:new=value+current-initial
                    getattr(key,attr)[1]=new
            slave.update()
        from fcurve_constraints import enforce
        enforce(self.slaves,self.baseline)
        for slave in self.slaves:slave.update()
    def close(self):
        import bpy
        for action in [self.action,self.reference_action]:
            if action.name in bpy.data.actions:bpy.data.actions.remove(action)


def process_curve(curve,action,start,end):
    """Data operations use a fixed source snapshot before changing curve keys."""
    if action=='samples_to_keys':
        if curve.sampled_points:curve.convert_to_keyframes(start=math.floor(curve.sampled_points[0].co.x),end=math.ceil(curve.sampled_points[-1].co.x)+1)
        return
    keys=list(curve.keyframe_points)
    if not keys:return
    selected=[j for j,k in enumerate(keys) if k.select_control_point] or list(range(len(keys)))
    if action=='smooth':
        values=[k.co.y for k in keys]
        for j in selected:
            if 0<j<len(keys)-1:move_key(keys[j],1,(values[j-1]+2*values[j]+values[j+1])/4)
    elif action=='clean':
        # Only remove exactly redundant linear keys, preserving interpolated shape.
        for j in range(len(keys)-2,0,-1):
            if j not in selected:continue
            left=curve.keyframe_points[j-1];key=curve.keyframe_points[j];right=curve.keyframe_points[j+1]
            if left.interpolation==key.interpolation=='LINEAR' and right.co.x>left.co.x:
                value=left.co.y+(right.co.y-left.co.y)*(key.co.x-left.co.x)/(right.co.x-left.co.x)
                if abs(value-key.co.y)<1e-6:curve.keyframe_points.remove(key,fast=True)
    elif action=='resample':
        lo=math.ceil(keys[min(selected)].co.x);hi=math.floor(keys[max(selected)].co.x)
        if hi-lo>100000:raise ValueError('Resample range exceeds 100000 frames')
        samples=[(frame,curve.evaluate(frame)) for frame in range(lo,hi+1)]
        for j in range(len(curve.keyframe_points)-1,-1,-1):
            if lo<=curve.keyframe_points[j].co.x<=hi:curve.keyframe_points.remove(curve.keyframe_points[j],fast=True)
        for frame,value in samples:
            key=curve.keyframe_points.insert(frame,value,options={'FAST'});key.interpolation='LINEAR';key.select_control_point=True
    elif action=='flip_value':
        for j in selected:
            for vec in [keys[j].co,keys[j].handle_left,keys[j].handle_right]:vec.y=-vec.y
    elif action=='flip_time':
        from fcurve_editor import snapshot
        old=snapshot([curve])[0];center=(old[min(selected)]['co'][0]+old[max(selected)]['co'][0])/2
        for j in selected:
            key=keys[j];saved=old[j];key.co.x=2*center-saved['co'][0]
            key.handle_left_type=saved['rt'];key.handle_right_type=saved['lt']
            key.handle_left=(2*center-saved['right'][0],saved['right'][1]);key.handle_right=(2*center-saved['left'][0],saved['left'][1])
            # Segment interpolation belongs to its left key. Reverse that ownership.
            if j>min(selected):key.interpolation=old[j-1]['interpolation']
            if saved['lt']=='AUTO' or saved['lt']=='AUTO_CLAMPED':key.handle_right_type='FREE'
            if saved['rt']=='AUTO' or saved['rt']=='AUTO_CLAMPED':key.handle_left_type='FREE'
    curve.update()
