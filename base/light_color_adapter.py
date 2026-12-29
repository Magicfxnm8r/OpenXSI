"""Shared color submenu writes actual retained light RGB channels."""
import primitive_canvas as ui
dimensions=ui.dimensions;snapshot=ui.snapshot;restore=ui.restore
class shader:
 @staticmethod
 def value(op,key):return [ui.values(op)['color'+k] for k in 'RGB']+[1.]
def target(op):return None,op
def apply(op,key,color,remember=False):
 p=ui.values(op)
 for k,v in zip('RGB',color):p['color'+k]=v
 __import__('light_parameters').rebuild(ui.object_for(op),p);op.future.clear()
def complete(op,cancel):
 if not cancel:__import__('model_operator_parameters').checkpoint(op)
