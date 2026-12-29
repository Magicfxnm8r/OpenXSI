"""Independent Data Management preference; never edits project list contents."""
import json
MODES=[('ASK','Always Ask','Ask before adding an unlisted scene project'),('ADD','Always Add New Projects','Add an unlisted scene project automatically'),('NEVER','Never Add New Projects','Open scenes without automatically adding their project')]
def read(path):
 if not path.exists():return 'ADD'
 data=json.loads(path.read_text(encoding='utf-8'))
 if not isinstance(data,dict) or data.get('add_new_projects') not in {m[0] for m in MODES}:raise ValueError('Invalid Data Management preference file')
 return data['add_new_projects']
def write(path,mode):
 if mode not in {m[0] for m in MODES}:raise ValueError('Invalid add-project preference')
 __import__('project_store').atomic(path,json.dumps({'version':1,'add_new_projects':mode},indent=2))
def decision(known,mode):
 if mode not in {m[0] for m in MODES}:raise ValueError('Invalid add-project preference')
 return 'ACTIVATE' if known else {'ASK':'ASK','ADD':'ADD','NEVER':'IGNORE'}[mode]





