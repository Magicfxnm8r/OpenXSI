"""Softimage Python 2 script. Run only in a disposable XSIBatch process.

Job path is supplied through OPENXSI_NATIVE_JOB. Does not save .scn/.emdl files.
"""
import os,json,traceback
job=json.load(open(os.environ['OPENXSI_NATIVE_JOB']))
result={'passed':False,'native_version':str(Application.Version()),'objects':[]}
try:
    Application.NewScene(None,False)
    model=Application.ImportModel(job['source'],Application.ActiveSceneRoot,False)
    for obj in Application.ActiveSceneRoot.FindChildren('', '', '', True):
        if str(obj.Type)!='polymsh':continue
        geo=obj.ActivePrimitive.Geometry
        points=[]
        transform=obj.Kinematics.Global.Transform
        for point in geo.Points:
            p=XSIMath.MapObjectPositionToWorldSpace(transform,point.Position)
            points.append([p.X,p.Y,p.Z])
        faces=[[int(p.Index) for p in polygon.Points] for polygon in geo.Polygons]
        result['objects'].append({'name':str(obj.Name),'vertices':points,'faces':faces})
    if not result['objects']:raise ValueError('The native model contains no polygon geometry; rig/curve conversion is not implemented')
    result['passed']=True
except Exception as error:result['error']=str(error);result['traceback']=traceback.format_exc()
temporary=job['output']+'.partial'
with open(temporary,'w') as export_stream:json.dump(result,export_stream)
if os.path.exists(job['output']):os.remove(job['output'])
os.rename(temporary,job['output'])
