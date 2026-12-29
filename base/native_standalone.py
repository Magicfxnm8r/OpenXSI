"""Current Softimage worker launch policy; never modifies system licensing."""
import os,subprocess
from pathlib import Path
BIN=Path(r"C:\Program Files\Autodesk\Softimage 2015 SP2\Application\bin")
def environment():
 env=os.environ.copy()
 for key in ('ADLM_LICENSE_METHOD','SOFTIMAGE_LICENSE_METHOD','SILicMethod'):env[key]='Standalone'
 env['ADSKFLEX_LICENSE_FILE']=''
 return env
def launch_batch(script):
 return subprocess.Popen([str(BIN/'XSIBatch.exe'),'-standalone','-processing','-nofallback','-script',str(Path(script).resolve()),'-lang','Python','-continue'],env=environment(),cwd=str(BIN),creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
