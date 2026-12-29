# Runs inside the Softimage 2015 SP2 batch worker (Python 2).
import os,sys
sys.path.insert(0,os.environ['OPENXSI_SCN_MODULES'])

Application.OpenScene(os.environ['OPENXSI_SCN_SOURCE'], False)
# The installed exporter remembers these options across sessions.
Application.FBXExportSelection(False)
Application.FBXExportCameras(True)
Application.FBXExport(os.environ['OPENXSI_SCN_FBX'])

import scn_metadata_worker
scn_metadata_worker.Application = Application
scn_metadata_worker.write_metadata()
