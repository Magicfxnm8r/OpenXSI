"""KP/L, PPG right-panel drawers and bottom-strip icon rendering."""
import bpy

def draw_strip_icons(reg,sc,scale,controls,hover_text,popup_open,marked_cnt):
    import xsi_layout as ui,footer_controls as footer
    rect,rounded,polygon=ui.gpu_shapes()
    srect=next((r for k,lbl,r,act in controls if k=='script'),None)
    if srect:
        sx1,sy1,sx2,sy2=srect;rounded(sx1+scale,sy1+scale,sx2-scale,sy2-scale,4*scale,(.67,.67,.67,1));mx=(sx1+sx2)/2;my=(sy1+sy2)/2
        rect(mx-6*scale,my-6*scale,mx+5*scale,my+7*scale,(.92,.88,.76,1));rounded(mx-7*scale,my+5*scale,mx+6*scale,my+8*scale,2*scale,(.62,.54,.38,1));rounded(mx-7*scale,my-8*scale,mx+6*scale,my-5*scale,2*scale,(.62,.54,.38,1))
        for dy in (-2,1,4):rect(mx-4*scale,my+dy*scale,mx+3*scale,my+(dy+1)*scale,(.28,.28,.28,1))
    drect=next((r for k,lbl,r,act in controls if k=='debug'),None)
    if drect:
        dx1,dy1,dx2,dy2=drect;rounded(dx1+scale,dy1+scale,dx2-scale,dy2-scale,4*scale,(.67,.67,.67,1));mx=(dx1+dx2)/2;my=(dy1+dy2)/2
        rounded(mx-5*scale,my-6*scale,mx+5*scale,my+4*scale,4*scale,(.28,.55,.24,1));rounded(mx-3*scale,my+3*scale,mx+3*scale,my+7*scale,2*scale,(.2,.2,.2,1));rect(mx-.6*scale,my-6*scale,mx+.6*scale,my+4*scale,(.15,.15,.15,1))
        for ly in (-3,0,3):rect(mx-8*scale,my+ly*scale,mx-5*scale,my+(ly+1)*scale,(.2,.2,.2,1));rect(mx+5*scale,my+ly*scale,mx+8*scale,my+(ly+1)*scale,(.2,.2,.2,1))
    mrect=next((r for k,lbl,r,act in controls if k=='marked'),None)
    if mrect:
        bx1,by1,bx2,by2=mrect;rounded(bx1+scale,by1+scale,bx2-scale,by2-scale,4*scale,(.67,.67,.67,1))
        ui.blf.size(ui.FONT,9*scale);ui.blf.color(ui.FONT,0,0,0,1);ui.blf.position(ui.FONT,bx1+4*scale,by2-11*scale,0);ui.blf.draw(ui.FONT,'Key Marked Parameters')
        rect(bx1+4*scale,by1+3*scale,bx2-4*scale,by1+19*scale,(.22,.22,.22,1));ui.blf.color(ui.FONT,.58,.85,.45,1);ui.blf.position(ui.FONT,bx1+8*scale,by1+6*scale,0);ui.blf.draw(ui.FONT,f'{marked_cnt} marked' if marked_cnt else 'None marked')
    if hover_text and footer.time.monotonic()>=footer.UNTIL and not footer.EDITING and not popup_open:
        rect(0,0,reg.width*.55,13*scale,(.68,.68,.68,1));ui.blf.size(ui.FONT,10*scale);ui.blf.color(ui.FONT,0,0,0,1);ui.blf.position(ui.FONT,7*scale,4*scale,0);ui.blf.draw(ui.FONT,hover_text)

def draw_kpl(layout,c,chs,ALL_CH):
    import right_panel as rp,right_tabs_ui as rui
    sc=c.scene;obj=c.active_object
    is_pose=bool(obj and obj.type=='ARMATURE' and c.mode=='POSE' and c.active_pose_bone)
    target=c.active_pose_bone if is_pose else obj
    kstate=rui.key_state_at_frame(c)
    rp.section(layout,'Keying Panel (KP/L)')
    r=layout.row(align=True);r.operator('openxsi.kpl_toggle',text='Mark All').channel='ALL';r.operator('openxsi.kpl_toggle',text='Clear').channel='NONE'
    ktag=' [Keyed]' if kstate=='KEYED' else (' [Anim]' if kstate=='ANIMATED' else '')
    layout.label(text=(f'Bone: {target.name}{ktag}' if is_pose else (f'Target: {obj.name}{ktag}' if obj else 'No active object')))
    for title,p,prop in (('Scaling','S','scale'),('Rotation','R','rotation_euler'),('Translation','T','location')):
        rp.section(layout,title)
        layout.operator('openxsi.kpl_toggle',text=f'Mark {title}',depress={p+'X',p+'Y',p+'Z'}.issubset(chs)).channel=p
        for i,a in enumerate(('X','Y','Z')):
            ch=p+a;sp=layout.row(align=True).split(factor=.55,align=True)
            sp.operator('openxsi.kpl_toggle',text=ch,depress=(ch in chs)).channel=ch
            if is_pose:
                rprop='rotation_quaternion' if (prop=='rotation_euler' and target.rotation_mode=='QUATERNION') else prop
                sp.prop(target,rprop,index=(i+1 if rprop=='rotation_quaternion' else i),text='')
            elif obj:sp.prop(obj,{'location':'openxsi_position','rotation_euler':'openxsi_rotation'}.get(prop,prop),index=i,text='')
            else:sp.label(text='--')
    rp.section(layout,'Key Actions')
    r=layout.row(align=True);r.operator('openxsi.key_marked',text='Key');r.operator('openxsi.remove_key_marked',text='Unkey')
    layout.prop(sc.tool_settings,'use_keyframe_insert_auto',text='Auto Key',toggle=True)

def draw_ppg(layout,c):
    import right_panel as rp
    obj=c.active_object;rp.section(layout,'Property Page (PPG)')
    if not obj:layout.label(text='No active object');return
    layout.prop(obj,'name',text='');layout.label(text=f'Type: {obj.type.title()}')
    rp.section(layout,'Kinematics / Local')
    col=layout.column(align=True);col.prop(obj,'openxsi_position',text='Pos');col.prop(obj,'openxsi_rotation',text='Rot');col.prop(obj,'scale',text='Scl')
    rp.section(layout,'Visibility')
    col=layout.column(align=True);col.prop(obj,'hide_viewport',text='Hide Viewport');col.prop(obj,'hide_render',text='Hide Render');col.prop(obj,'hide_select',text='Disable Select');col.prop(obj,'display_type',text='Display')
    if obj.modifiers:
        rp.section(layout,'Operator Stack')
        for mod in obj.modifiers[:4]:
            r=layout.box().row(align=True);r.prop(mod,'show_viewport',text='',icon='RESTRICT_VIEW_OFF' if mod.show_viewport else 'RESTRICT_VIEW_ON');r.label(text=mod.name)
    mat=getattr(obj,'active_material',None)
    if mat:
        rp.section(layout,'Material')
        layout.prop(mat,'name',text='')
        layout.prop(mat,'diffuse_color',text='Color')
        op=layout.operator('openxsi.shader_node_ppg',text='Open Material PPG...')
        op.material_name=mat.name
