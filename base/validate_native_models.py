"""Run in Softimage's Python 2 XSIBatch, using OPENXSI_NATIVE_VALIDATION_JOBS.

Each job exports a separate disposable scene. No original model is modified.
"""
import os,json
validation_jobs=json.load(open(os.environ['OPENXSI_NATIVE_VALIDATION_JOBS']))
export_script=os.environ['OPENXSI_NATIVE_EXPORT_SCRIPT']
for validation_job in validation_jobs:
    os.environ['OPENXSI_NATIVE_JOB']=validation_job
    execfile(export_script,globals())
