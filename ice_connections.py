"""Supported Basic Emission connections and their evaluation effects."""

TOPOLOGY = {
    'tree': (('emitter','root',0,0), ('simulate','root',0,1), ('root','tree',0,0)),
    'emitter': (('rate','initialize',0,1), ('direction','initialize',0,2), ('initialize','emit',0,1)),
    'root': (('emit','step',0,1), ('step','geometry',0,1)),
}


def token(scope, edge):
    return scope + ':' + ':'.join(map(str, edge))


def execution(config):
    disabled = set(config.get('ice_disconnected', ()))
    tree, emitter, root = (tuple(token(scope,edge) not in disabled for edge in TOPOLOGY[scope])
                           for scope in ('tree','emitter','root'))
    return {
        'emit': tree[0] and emitter[0] and emitter[2] and root[0],
        'velocity': emitter[1],
        'simulate': tree[1],
        'publish': tree[2] and root[1],
    }
