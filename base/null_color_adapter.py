"""Reuse the reviewed color submenu for Null shadow RGB parameters."""
import primitive_canvas as ui
dimensions=ui.dimensions
snapshot=ui.snapshot
restore=ui.restore

class shader:
 @staticmethod
 def value(op,key):return [ui.values(op)[k] for k in 'RGB']+[1.]

def target(op):return None,op

def apply(op,key,color,remember=False):
 p=ui.values(op)
 for key,value in zip('RGB',color):p[key]=value
 ui.pp.rebuild(ui.object_for(op),p);op.future.clear()

def complete(op,cancel):
 if not cancel:__import__('model_operator_parameters').checkpoint(op)
