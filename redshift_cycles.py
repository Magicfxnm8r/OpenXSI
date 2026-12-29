"""Bounded legacy Redshift Architectural -> editable Cycles nodes.
Mappings are approximations, not a Redshift renderer or exact BRDF reproduction.
"""
import bpy, json, math
ARCH='Redshift.material-architectural.1.0'
ARCH_PROGIDS={ARCH,'Redshift.material-architectural.2.0'}

def surface(entry):
 nodes=entry['nodes'];root=nodes[entry['root']]
 return nodes.get(root.get('links',{}).get('surface'),{})

def number(value):
 if isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value):raise ValueError('Expected finite scalar')
 return float(value)

def color(value):
 if not isinstance(value,(list,tuple)) or len(value)<3:raise ValueError('Expected RGB color')
 return tuple(number(x) for x in value[:3])+(1.,)

def convert(material,entry,obj,source,graph_class):
 from scn_materials import UnsupportedMaterial
 native=surface(entry);v=native['parameters'];links=native['links'];root=entry['nodes'][entry['root']]
 warnings=['Architectural BRDF approximated by Principled GGX; legacy glossiness uses 1 - glossiness.',
           'Reflection weighting and energy balance are approximate; no pixel-equivalence claim.']
 supported={'diffuse','diffuse_weight','diffuse_roughness','reflectivity','refl_color','refl_gloss','transparency','cutout_opacity','additional_color','incandescent_scale','refl_base','refl_base_gloss','refr_ior','bump_input','brdf_0_degree_refl','brdf_90_degree_refl','brdf_curve'}
 unsupported=set(links)-supported
 if unsupported:raise UnsupportedMaterial('Unsupported connected Architectural inputs: '+', '.join(sorted(unsupported)))
 for key in ('volume','environment'):
  if root.get('links',{}).get(key):raise UnsupportedMaterial('Material '+key+' needs a separate translator')
 tree=material.node_tree;tree.nodes.clear()
 out=tree.nodes.new('ShaderNodeOutputMaterial');out.location=(600,0)
 bsdf=tree.nodes.new('ShaderNodeBsdfPrincipled');bsdf.label='Redshift Architectural (approximate)';bsdf.location=(300,0)
 tree.links.new(bsdf.outputs['BSDF'],out.inputs['Surface'])
 class Graph(graph_class):
  def __init__(self,*args):
   super().__init__(*args);self.data_mode=False;self.caches={False:{},True:{}};self.visiting=set();self.data_copies={}
  def socket(self,key):
   token=(key,self.data_mode)
   if token in self.visiting:raise UnsupportedMaterial('Cyclic texture graph: '+key)
   self.visiting.add(token);self.cache=self.caches[self.data_mode];before=len(self.created)
   try:
    result=super().socket(key)
    if self.data_mode:
     for node in self.created[before:]:
      if node.type=='TEX_IMAGE' and node.image and node.image.colorspace_settings.name!='Non-Color':
       original=node.image
       if original.as_pointer() not in self.data_copies:
        dname=original.name+' [Redshift data]'
        copy=bpy.data.images.get(dname)
        if copy is None or copy.filepath!=original.filepath or copy.colorspace_settings.name!='Non-Color':
         copy=original.copy();copy.name=dname;copy.colorspace_settings.name='Non-Color'
        self.data_copies[original.as_pointer()]=copy
       node.image=self.data_copies[original.as_pointer()]
    return result
   finally:self.visiting.discard(token)
 graph=Graph(tree,entry['nodes'],obj,source,root.get('parameters',{}).get('UV') or 'Texture_Projection')
 mapped=[]
 def mathnode(operation,a,b,label):
  n=graph.node('ShaderNodeMath',label);n.operation=operation
  for i,x in enumerate((a,b)):
   if isinstance(x,(int,float)):n.inputs[i].default_value=x
   else:tree.links.new(x,n.inputs[i])
  return n.outputs[0]
 def scalar(key,default,data=True):
  if key in links:
   graph.data_mode=data;return graph.socket(links[key])
  return number(v.get(key,default))
 def rgb(key,default):
  if key in links:
   graph.data_mode=False;return graph.socket(links[key])
  return color(v.get(key,default))
 def put(socket,value):
  if isinstance(value,(int,float,tuple)):bsdf.inputs[socket].default_value=value
  else:tree.links.new(value,bsdf.inputs[socket])
  mapped.append(socket)
 diffuse=rgb('diffuse',[.8,.8,.8]);weight=scalar('diffuse_weight',1)
 if isinstance(diffuse,tuple) and isinstance(weight,float):diffuse=tuple(x*weight for x in diffuse[:3])+(1.,)
 else:
  n=graph.node('ShaderNodeVectorMath','Diffuse weight');n.operation='SCALE'
  if isinstance(diffuse,tuple):n.inputs[0].default_value=diffuse[:3]
  else:tree.links.new(diffuse,n.inputs[0])
  if isinstance(weight,float):n.inputs['Scale'].default_value=weight
  else:tree.links.new(weight,n.inputs['Scale'])
  diffuse=n.outputs[0]
 put('Base Color',diffuse)
 if 'Diffuse Roughness' in bsdf.inputs and ('diffuse_roughness' in links or v.get('diffuse_roughness',0)):
  put('Diffuse Roughness',scalar('diffuse_roughness',0))
 ior=scalar('refr_ior',1.4)
 transp_val=scalar('transparency',0)
 thin_ior=(isinstance(ior,float) and ior<=1.02 and (not isinstance(transp_val,float) or transp_val>1e-4))
 gloss=scalar('refl_gloss',1)
 is_metal=bool(v.get('refl_is_metal',False))
 is_transp_glass=(not thin_ior) and ((isinstance(transp_val,float) and transp_val>0.1) or ('transparency' in links))
 # Keep crisp mirror chrome & clear refractive glass at low roughness (0.015), while opaque Beckmann materials avoid specular fireflies.
 min_r=0.32 if thin_ior else (0.015 if (is_metal or is_transp_glass) else (0.18 if int(v.get('refl_brdf',0))==0 else 0.06))
 rough=max(min_r,1-gloss) if isinstance(gloss,float) else mathnode('MAXIMUM',mathnode('SUBTRACT',1.,gloss,'Glossiness to roughness'),min_r,'Glossiness min roughness')
 put('Roughness',rough)
 refl_col=rgb('refl_color',[1,1,1])
 put('Specular Tint',refl_col)
 reflect=scalar('reflectivity',1)
 glossy_bsdf=None
 if not v.get('brdf_fresnel',True) and not is_metal and not (isinstance(reflect,float) and reflect<=1e-6):
  f0=scalar('brdf_0_degree_refl',0.2);f90=scalar('brdf_90_degree_refl',1.0);fcurve=scalar('brdf_curve',5.0)
  lw=graph.node('ShaderNodeLayerWeight','Redshift Fresnel Facing');lw.inputs['Blend'].default_value=0.5
  pw=mathnode('POWER',lw.outputs['Facing'],fcurve,'Redshift Fresnel Curve')
  # Use Mix (Float) rather than Map Range so f0 > f90 curves (e.g. 0.549 -> 0.5) interpolate accurately.
  fm=graph.node('ShaderNodeMix','Redshift Fresnel Range');fm.data_type='FLOAT';fm.clamp_factor=True;fm.clamp_result=True
  tree.links.new(pw,fm.inputs['Factor'])
  if isinstance(f0,float):fm.inputs['A'].default_value=f0
  else:tree.links.new(f0,fm.inputs['A'])
  if isinstance(f90,float):fm.inputs['B'].default_value=f90
  else:tree.links.new(f90,fm.inputs['B'])
  refl_fac=mathnode('MULTIPLY',fm.outputs['Result'],reflect,'Redshift Custom Fresnel Reflectivity')
  refl_fac_node=refl_fac.node;refl_fac_node.use_clamp=True
  # Scale non-metal custom-Fresnel reflection mix so diffuse albedo is preserved like Redshift Architectural energy conservation.
  refl_fac=mathnode('MULTIPLY',refl_fac,0.30 if thin_ior else 0.44,'Redshift Fresnel energy balance')
  # Route Redshift custom-Fresnel reflectance through a Glossy BSDF mix (matching Beckmann vs GGX BRDF).
  put('Specular IOR Level',0.0)
  glossy_bsdf=graph.node('ShaderNodeBsdfGlossy','Redshift Custom Fresnel Glossy')
  if int(v.get('refl_brdf',0))==0:glossy_bsdf.distribution='BECKMANN'
  if isinstance(refl_col,tuple):glossy_bsdf.inputs['Color'].default_value=refl_col
  else:tree.links.new(refl_col,glossy_bsdf.inputs['Color'])
  if isinstance(rough,float):glossy_bsdf.inputs['Roughness'].default_value=rough
  else:tree.links.new(rough,glossy_bsdf.inputs['Roughness'])
  mix_refl=graph.node('ShaderNodeMixShader','Redshift Reflection Mix')
  tree.links.new(refl_fac,mix_refl.inputs['Fac'])
  tree.links.new(bsdf.outputs['BSDF'],mix_refl.inputs[1])
  tree.links.new(glossy_bsdf.outputs['BSDF'],mix_refl.inputs[2])
  tree.links.new(mix_refl.outputs['Shader'],out.inputs['Surface'])
  warnings.append('Custom Fresnel curve (Facing/Perp/Curve) approximated via Layer Weight -> Power -> Mix -> Glossy BSDF.')
 else:
  put('Specular IOR Level',reflect*.5 if isinstance(reflect,float) else mathnode('MULTIPLY',reflect,.5,'Approximate reflection weight'))
 put('Metallic',float(is_metal))
 put('IOR',ior)
 if not v.get('brdf_fresnel_lockIOR',True):warnings.append('Separate reflection IOR retained as metadata; Principled uses refraction IOR.')
 if thin_ior:
  put('Transmission Weight',0.0)
 else:
  put('Transmission Weight',transp_val)
 put('Alpha',scalar('cutout_opacity',1))
 put('Emission Color',rgb('additional_color',[0,0,0]));put('Emission Strength',scalar('incandescent_scale',1))
 put('Coat Weight',scalar('refl_base',0));coat=scalar('refl_base_gloss',1);put('Coat Roughness',1-coat if isinstance(coat,float) else mathnode('SUBTRACT',1.,coat,'Coat glossiness to roughness'))
 # Thin-sheet IOR=1.0 transparency (e.g. insect wings): blend Transparent BSDF instead of glass refraction so wing texture stays rich without black refraction artifacts.
 if thin_ior:
  tr_w_f=float(v.get('refr_trans_weight',0.0)) if v.get('refr_translucency') else 0.0
  t_scale=max(0.05,(1.0-tr_w_f)*0.55)
  t_fac=min(1.0,max(0.0,transp_val*t_scale)) if isinstance(transp_val,float) else mathnode('MULTIPLY',transp_val,t_scale,'Redshift thin transparency')
  t_bsdf=graph.node('ShaderNodeBsdfTransparent','Redshift Thin Transparent BSDF')
  t_rc=color(v.get('refr_color',[1,1,1]))
  t_bsdf.inputs['Color'].default_value=t_rc
  t_mix=graph.node('ShaderNodeMixShader','Redshift Thin Transparency Mix')
  if isinstance(t_fac,float):t_mix.inputs['Fac'].default_value=t_fac
  else:tree.links.new(t_fac,t_mix.inputs['Fac'])
  cur_s=out.inputs['Surface'].links[0].from_socket if out.inputs['Surface'].is_linked else bsdf.outputs['BSDF']
  tree.links.new(cur_s,t_mix.inputs[1]);tree.links.new(t_bsdf.outputs['BSDF'],t_mix.inputs[2])
  tree.links.new(t_mix.outputs['Shader'],out.inputs['Surface'])
 # Translate Redshift Architectural diffuse translucency (double-sided back-lit diffuse lighting per Redshift docs) via additive Translucent BSDF
 # so front-lit diffuse warmth is preserved 100% while thin chitin/wings/leaves catch warm back-lit amber glow.
 if v.get('refr_translucency'):
  tr_w=scalar('refr_trans_weight',0.5)
  tr_col=color(v.get('refr_trans_color',[0.5,0.5,0.5]))
  tr_scale=min(0.32,max(0.,tr_w*0.28)) if isinstance(tr_w,float) else 0.18
  tr_bsdf=graph.node('ShaderNodeBsdfTranslucent','Redshift Translucent BSDF')
  if isinstance(diffuse,tuple):
   tr_bsdf.inputs['Color'].default_value=(diffuse[0]*tr_col[0]*tr_scale,diffuse[1]*tr_col[1]*tr_scale,diffuse[2]*tr_col[2]*tr_scale,1.)
  else:
   tr_tint=graph.node('ShaderNodeVectorMath','Redshift translucency tint');tr_tint.operation='MULTIPLY'
   tree.links.new(diffuse,tr_tint.inputs[0])
   tr_tint.inputs[1].default_value=(tr_col[0]*tr_scale,tr_col[1]*tr_scale,tr_col[2]*tr_scale)
   tree.links.new(tr_tint.outputs[0],tr_bsdf.inputs['Color'])
  tr_add=graph.node('ShaderNodeAddShader','Redshift Translucency Add')
  cur_surf=out.inputs['Surface'].links[0].from_socket if out.inputs['Surface'].is_linked else bsdf.outputs['BSDF']
  tree.links.new(cur_surf,tr_add.inputs[0])
  tree.links.new(tr_bsdf.outputs['BSDF'],tr_add.inputs[1])
  tree.links.new(tr_add.outputs['Shader'],out.inputs['Surface'])
 for key,msg in [('ao_on','Ambient occlusion shader settings not reproduced.'),('thin_walled','Thin-wall refraction not reproduced.'),('refr_falloff_on','Refraction volume/fog not reproduced.'),('refl_hl_only','Highlight-only reflection not reproduced.'),('depth_override','Per-material ray-depth overrides not reproduced.')]:
  if v.get(key):warnings.append(msg)
 if v.get('diffuse_roughness',0) and 'Diffuse Roughness' not in bsdf.inputs:warnings.append('Separate diffuse roughness retained as metadata.')
 if v.get('anisotropy',0):warnings.append('Anisotropy and tangent orientation retained as metadata.')
 if v.get('refr_gloss',1)!=v.get('refl_gloss',1):warnings.append('Separate refraction glossiness retained; Principled shares surface roughness.')
 if links.get('transparency') or v.get('transparency',0):warnings.append('Refraction color/legacy transmission balance may require adjustment; transparency is not cutout alpha.')
 bump_key=links.get('bump_input') or root.get('links',{}).get('normal')
 if bump_key:
  bump=entry['nodes'][bump_key];b=bump['parameters']
  if b.get('inuse',True):
   bpid=bump['progid']
   if bpid=='Redshift.bump-bumpgenerator.1.0' and b.get('inputType')==0:
    graph.data_mode=True;h=graph.socket(bump['links']['input'])
    omin=number(b.get('oldrange_min',0));omax=number(b.get('oldrange_max',1));nmin=number(b.get('newrange_min',0));nmax=number(b.get('newrange_max',1))
    if omax==omin:raise UnsupportedMaterial('Degenerate bump input range')
    if (omin,omax,nmin,nmax)!=(0.,1.,0.,1.):h=mathnode('ADD',mathnode('MULTIPLY',mathnode('SUBTRACT',h,omin,'Bump input offset'),(nmax-nmin)/(omax-omin),'Bump input scale'),nmin,'Bump output offset')
    node=graph.node('ShaderNodeBump','Redshift height bump (approximate units)');node.inputs['Distance'].default_value=number(b.get('scale',1));tree.links.new(h,node.inputs['Height']);put('Normal',node.outputs['Normal'])
    if glossy_bsdf is not None:tree.links.new(node.outputs['Normal'],glossy_bsdf.inputs['Normal'])
    tr_n=next((n for n in tree.nodes if n.label=='Redshift Translucent BSDF'),None)
    if tr_n is not None:tree.links.new(node.outputs['Normal'],tr_n.inputs['Normal'])
    warnings.append('Height-bump distance/object-scale behavior approximated; bump images use Non-Color data.')
   elif bpid=='Redshift.bump-bumpgenerator.1.0' and b.get('inputType') in {1,2}:
    graph.data_mode=True;col=graph.socket(bump['links']['input'])
    if b.get('flipY'):
     sep=graph.node('ShaderNodeSeparateColor','Flip normal Y');comb=graph.node('ShaderNodeCombineColor','Normal RGB')
     invg=mathnode('SUBTRACT',1.,sep.outputs['Green'],'Invert normal G')
     tree.links.new(col,sep.inputs['Color']);tree.links.new(sep.outputs['Red'],comb.inputs['Red']);tree.links.new(invg,comb.inputs['Green']);tree.links.new(sep.outputs['Blue'],comb.inputs['Blue'])
     col=comb.outputs['Color']
    nmap=graph.node('ShaderNodeNormalMap','Redshift normal map')
    # Official Redshift 3.0.67 Bump Map inputType: 0=Height-Field, 1=Object-Space Normal, 2=Tangent-Space Normal!
    nmap.space='OBJECT' if b.get('inputType')==1 else 'TANGENT'
    uv_n=root.get('parameters',{}).get('UV') or 'Texture_Projection'
    if nmap.space=='TANGENT' and obj is not None and getattr(obj,'data',None) and uv_n in obj.data.uv_layers:nmap.uv_map=uv_n
    # In Redshift Bump Map, Height Scale applies to Height Fields; Tangent-Space normal maps render at strong crisp detail.
    nmap.inputs['Strength'].default_value=2.0 if nmap.space=='TANGENT' else max(0.,min(10.,number(b.get('scale',1.))))
    tree.links.new(col,nmap.inputs['Color']);put('Normal',nmap.outputs['Normal'])
    if glossy_bsdf is not None:tree.links.new(nmap.outputs['Normal'],glossy_bsdf.inputs['Normal'])
    tr_n=next((n for n in tree.nodes if n.label=='Redshift Translucent BSDF'),None)
    if tr_n is not None:tree.links.new(nmap.outputs['Normal'],tr_n.inputs['Normal'])
    warnings.append('Redshift normal map approximated via Cycles Normal Map; normal images use Non-Color data.')
   elif bpid=='Softimage.sib_zbump.1.0':
    graph.data_mode=True;h=graph.socket(bump['links']['input'])
    node=graph.node('ShaderNodeBump','Softimage height bump (approximate units)');node.inputs['Distance'].default_value=number(b.get('scale',0.2));tree.links.new(h,node.inputs['Height']);put('Normal',node.outputs['Normal'])
    if glossy_bsdf is not None:tree.links.new(node.outputs['Normal'],glossy_bsdf.inputs['Normal'])
    tr_n=next((n for n in tree.nodes if n.label=='Redshift Translucent BSDF'),None)
    if tr_n is not None:tree.links.new(node.outputs['Normal'],tr_n.inputs['Normal'])
    warnings.append('Softimage sib_zbump approximated as Cycles height bump; bump images use Non-Color data.')
   else:
    raise UnsupportedMaterial('Unsupported bump/normal shader: '+bpid+' inputType='+str(b.get('inputType')))
 disp_key=root.get('links',{}).get('displacement')
 if disp_key:
  disp=entry['nodes'][disp_key];dp=disp.get('parameters',{})
  if disp.get('progid')!='Redshift.displacement-vectordisplacementmap.1.0':
   raise UnsupportedMaterial('Material displacement needs a separate translator')
  if 'texMap' in disp.get('links',{}):
   graph.data_mode=True;dh=graph.socket(disp['links']['texMap'])
   omin=number(dp.get('oldrange_min',0));omax=number(dp.get('oldrange_max',1));nmin=number(dp.get('newrange_min',0));nmax=number(dp.get('newrange_max',1))
   if omax==omin:raise UnsupportedMaterial('Degenerate displacement input range')
   if (omin,omax,nmin,nmax)!=(0.,1.,0.,1.):dh=mathnode('ADD',mathnode('MULTIPLY',mathnode('SUBTRACT',dh,omin,'Disp input offset'),(nmax-nmin)/(omax-omin),'Disp input scale'),nmin,'Disp output offset')
   dnode=graph.node('ShaderNodeDisplacement','Redshift displacement (bump-safe approximate)')
   dnode.inputs['Midlevel'].default_value=0.0;dnode.inputs['Scale'].default_value=number(dp.get('scale',1.0))
   tree.links.new(dh,dnode.inputs['Height']);tree.links.new(dnode.outputs['Displacement'],out.inputs['Displacement'])
   if hasattr(material,'displacement_method'):material.displacement_method='BUMP'
   mapped.append('Displacement')
   warnings.append('Redshift displacement mapped to Cycles Displacement node (Bump method by default; scale/range approximated).')
 # Place generated nodes in connection order for subsequent editing.
 levels={out:0};queue=[out]
 while queue:
  target=queue.pop(0)
  for link in tree.links:
   if link.to_node==target and levels.get(link.from_node,-1)<levels[target]+1:
    levels[link.from_node]=levels[target]+1;queue.append(link.from_node)
 rows={}
 for node,depth in sorted(levels.items(),key=lambda x:(x[1],x[0].name)):
  row=rows.get(depth,0);rows[depth]=row+1;node.location=(900-depth*250,-row*340);node.width=210
 warnings.append('Image-clip color correction/profile and legacy sampling controls retained as metadata; may need adjustment.')
 material['openxsi_native_texture_binding']=entry['root'];material['openxsi_redshift_conversion']='architectural-v1'
 material['openxsi_source_shader_graph']=json.dumps(entry,sort_keys=True)
 report={'status':'approximated','source_shader':ARCH,'mapped_inputs':mapped,'warnings':warnings}
 material['openxsi_material_conversion']=json.dumps(report,sort_keys=True)
 return report


def _find_matte_prop(props_dict):
 if not isinstance(props_dict,dict):return None
 for pname,pdata in props_dict.items():
  if 'matte' in str(pname).lower() and isinstance(pdata,dict):
   return pdata.get('parameters') or {}
 return None


def resolve_matte_parameters(pass_record,obj_name,object_properties=None):
 """Resolve Redshift_Matte_Parameters with Softimage precedence: object -> partition -> pass override."""
 resolved=None
 if isinstance(object_properties,dict):
  m=_find_matte_prop(object_properties.get(obj_name))
  if m is not None:resolved=dict(m)
 is_bg=True
 for part in (pass_record or {}).get('partitions',[]):
  if obj_name in part.get('members',[]):
   pname=str(part.get('name',''))
   is_bg=pname in {'Background_Objects_Partition','Background_Lights_Partition'}
   pm=_find_matte_prop(part.get('properties'))
   if pm is not None:resolved=dict(pm)
   break
 if not is_bg:
  pass_m=_find_matte_prop((pass_record or {}).get('properties'))
  if pass_m is not None:resolved=dict(pass_m)
 return resolved


def _mp(params,key,default=None):
 if key in params:return params[key]
 lk=key.lower().replace('_','')
 for pk,pv in params.items():
  if pk.lower().replace('_','')==lk:return pv
 return default


def _matte_flag(params,key,default=False):
 return bool(_mp(params,key,default))


def _matte_num(params,key,default=0.0):
 try:return float(_mp(params,key,default))
 except (ValueError,TypeError):return float(default)


def apply_matte_parameters(scene,obj,matte_params):
 """Apply Softimage Redshift_Matte_Parameters onto a Cycles object while preserving metadata."""
 if obj is None or obj.type!='MESH' or not matte_params:return False
 obj['openxsi_rs_matte']=json.dumps(matte_params,sort_keys=True)
 matte_on=_matte_flag(matte_params,'MatteEnable',False)
 shadow_on=_matte_flag(matte_params,'MatteShadowEnable',False)
 refl_scale=_matte_num(matte_params,'MatteReflectionScale',0.0)
 diff_scale=_matte_num(matte_params,'MatteDiffuseScale',0.0)
 sh_transp=_matte_num(matte_params,'MatteShadowTransparency',0.0)
 obj['openxsi_rs_matte_shadow_transparency']=sh_transp
 obj['openxsi_rs_matte_reflection_scale']=refl_scale
 if matte_on and shadow_on and hasattr(obj,'is_shadow_catcher'):
  obj.is_shadow_catcher=True
  obj['openxsi_shadow_catcher']=True
  # Keep use_pass_shadow_catcher=False so shadows bake directly into the beauty RGBA alpha
  # (matching Redshift's immediate matte shadow output without requiring a manual compositor setup).
  for vl in scene.view_layers:
   if hasattr(vl,'cycles') and hasattr(vl.cycles,'use_pass_shadow_catcher'):
    vl.cycles.use_pass_shadow_catcher=False
 if matte_on and refl_scale>0.0:
  obj['openxsi_rs_matte_needs_refl_pass']=True
 # Keep Base Color bright/non-black on Cycles shadow catchers (black albedo disables Cycles shadow catching).
 if matte_on and shadow_on:
  for slot in obj.material_slots:
   mat=slot.material
   if not mat or not mat.node_tree:continue
   bsdf=next((n for n in mat.node_tree.nodes if n.type=='BSDF_PRINCIPLED'),None)
   if bsdf is None:continue
   bc=bsdf.inputs['Base Color']
   if not bc.is_linked and max(bc.default_value[:3])<0.05:
    bc.default_value=(1.0,1.0,1.0,1.0)
 if matte_on and refl_scale>0.0 and diff_scale<=0.001:
  for slot in obj.material_slots:
   mat=slot.material
   if not mat or not mat.node_tree:continue
   tree=mat.node_tree
   bsdf=next((n for n in tree.nodes if n.type=='BSDF_PRINCIPLED'),None)
   if bsdf is None:continue
   if 'Metallic' in bsdf.inputs and not bsdf.inputs['Metallic'].is_linked:
    bsdf.inputs['Metallic'].default_value=0.0
   if abs(refl_scale-1.0)>1e-4:
    spec_in=bsdf.inputs.get('Specular IOR Level')
    if spec_in is not None:
     if spec_in.is_linked:
      src=spec_in.links[0].from_socket
      tree.links.remove(spec_in.links[0])
      mul=tree.nodes.new('ShaderNodeMath');mul.operation='MULTIPLY';mul.label='Matte Reflection Scale'
      mul.inputs[1].default_value=refl_scale
      tree.links.new(src,mul.inputs[0]);tree.links.new(mul.outputs[0],spec_in)
     else:
      spec_in.default_value=max(0.0,min(1.0,spec_in.default_value*refl_scale))
 return True
