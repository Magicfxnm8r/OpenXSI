"""Capture pass settings from the already-open Softimage scene (Python 2)."""
import json
import os
import traceback

def value(v):
 if v is None or isinstance(v,(bool,int,long,float,basestring)):return v
 try:return [float(v.Red),float(v.Green),float(v.Blue)]
 except Exception:return str(v)
def params(owner, app=None):
 result={}
 key=None
 for p in owner.Parameters:
  pname=str(p.ScriptName)
  try:result[pname]=value(p.Value)
  except Exception:pass
  if app is not None and pname in ('repeats','min','max'):
   if key is None:
    try:key=str(owner.FullName)
    except Exception:key=''
   if key:
    for comp in ('x','y','z'):
     try:result[pname+'.'+comp]=app.GetValue(key+'.'+pname+'.'+comp)
     except Exception:pass
 return result
def graph(owner,nodes,app=None):
 key=str(owner.FullName)
 if key in nodes:return key
 row={'name':str(owner.Name),'parameters':params(owner,app),'links':{}};nodes[key]=row
 try:row['progid']=str(owner.ProgID)
 except Exception:row['type']=str(owner.Type)
 for p in owner.Parameters:
  try:
   source=p.Source
   if source is not None:
    target=source.Parent if str(source.FullName).endswith('.out') else source
    if hasattr(target,'Parameters'):row['links'][str(p.ScriptName)]=graph(target,nodes,app)
  except Exception:pass
 return key
def write_passes(Application, source, receipt):
 result={'passed':False,'passes':[],'object_properties':{},'source':source,'version':str(Application.Version())}
 try:
  try:result['current']=str(Application.GetValue('Passes.current'))
  except Exception:pass
  try:result['scene_options']=params(Application.GetValue('Passes.RenderOptions'))
  except Exception:pass
  try:
   for obj in Application.ActiveSceneRoot.FindChildren():
    oprops={}
    for prop in obj.Properties:
     pname=str(prop.Name)
     if 'matte' in pname.lower() or 'redshift' in pname.lower():
      try:oprops[pname]={'type':str(prop.Type),'parameters':params(prop)}
      except Exception:pass
    if oprops:
     result['object_properties'][str(obj.Name)]=oprops
  except Exception:pass
  for p in Application.ActiveProject.ActiveScene.Passes:
   Application.SetCurrentPass(p.FullName)
   row={'name':str(p.Name),'parameters':params(p),'properties':{},'partitions':[],'visibility':{},'nodes':{},'shader_roots':[],'shader_stacks':{},'framebuffers':[],'errors':[]}
   for prop in p.Properties:
    try:row['properties'][str(prop.Name)]={'type':str(prop.Type),'parameters':params(prop)}
    except Exception:pass
   graph(p,row['nodes'])
   for stackname in ['EnvironmentShaderStack','OutputShaderStack','VolumeShaderStack','LensShaderStack']:
    roots=[]
    try:
     stack=p.Parameters(stackname)
     for index in range(int(stack.Count)):
      item=stack.Item2(index);source=item.Source
      if source is not None:
       target=source.Parent if str(source.FullName).endswith('.out') else source
       roots.append(graph(target,row['nodes']))
     row['shader_stacks'][stackname]=roots
    except Exception as e:row['errors'].append(stackname+': '+str(e))
   try:
    for buffer in p.Framebuffers:row['framebuffers'].append({'name':str(buffer.Name),'parameters':params(buffer)})
   except Exception as e:row['errors'].append('Framebuffers: '+str(e))
   try:
    for shader in p.GetAllShaders():row['shader_roots'].append(graph(shader,row['nodes']))
   except Exception as e:row['errors'].append('GetAllShaders: '+str(e))
   for part in p.Partitions:
    entry={'name':str(part.Name),'type':str(part.Type),'members':[str(o.Name) for o in part.Members],'properties':{}}
    for prop in part.Properties:
     try:
      ptype=str(prop.Type)
      entry['properties'][str(prop.Name)]={'type':ptype,'parameters':params(prop)}
      if ptype.lower()=='material':
       entry['material']=str(prop.Name)
       try:
        mnodes={};mroot=graph(prop,mnodes,Application)
        entry['material_graph']={'name':str(prop.Name),'root':mroot,'nodes':mnodes,'objects':[]}
       except Exception:pass
     except Exception:pass
    row['partitions'].append(entry)
   for obj in Application.ActiveSceneRoot.FindChildren():
    try:row['visibility'][str(obj.Name)]={'viewport':bool(Application.GetValue(str(obj.FullName)+'.visibility.viewvis')),'render':bool(Application.GetValue(str(obj.FullName)+'.visibility.rendvis')),'parent':str(obj.Parent.Name)}
    except Exception:pass
   result['passes'].append(row)
  result['passed']=bool(result['passes'])
 except Exception:
  result['error']=traceback.format_exc()
 finally:
  if result.get('current'):
   try:Application.SetCurrentPass(result['current'])
   except Exception:pass
 with open(receipt+'.partial','w') as stream:
  json.dump(result,stream,indent=2)
 os.rename(receipt+'.partial',receipt)
