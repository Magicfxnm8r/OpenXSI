"""Layout and input for the Animation Editor's canvas popup menus."""
ROW_HEIGHT = 18
BORDER = 3


def enabled(session, action, clipboard):
    return bool(action) and (
        (action != 'undo' or bool(session.undo))
        and (action != 'redo' or bool(session.redo))
        and (action != 'paste' or bool(clipboard))
    )


def geometry(session, items, width, height):
    _, x, y = session.menu
    capacity = max(1, min(len(items), (height-32)//ROW_HEIGHT))
    offset = min(session.menu_offset, len(items)-capacity)
    popup_width = min(max(1,width-4), max(175, max(
        len(label.partition('\t')[0])*6 + (65 if '\t' in label else 26)
        for label, _ in items
    )))
    popup_height = capacity*ROW_HEIGHT + 2*BORDER
    x = max(2, min(x, width-popup_width-2))
    y = max(popup_height+2, min(y, height-25))
    return x, y, popup_width, popup_height, capacity, offset


def input_event(session, items, event, x, y, width, height, clipboard):
    """Return a command to dispatch, or None for handled navigation."""
    left, top, popup_width, _, capacity, offset = geometry(session, items, width, height)
    row = int((top-BORDER-y)//ROW_HEIGHT)
    hovered = offset+row if left <= x < left+popup_width and 0 <= row < capacity else None
    kind = event.type
    if kind == 'MOUSEMOVE':
        session.menu_cursor = hovered
        return None
    if event.value not in {'PRESS','DOUBLE_CLICK'}:
        return None
    if kind in {'WHEELUPMOUSE','WHEELDOWNMOUSE'}:
        delta = -1 if kind == 'WHEELUPMOUSE' else 1
        session.menu_offset = max(0, min(len(items)-capacity, offset+delta))
        session.menu_cursor = None
    elif kind in {'UP_ARROW','DOWN_ARROW','HOME','END'}:
        options = [index for index, (_, action) in enumerate(items) if enabled(session, action, clipboard)]
        if options:
            current = session.menu_cursor
            if kind == 'HOME':
                selected = options[0]
            elif kind == 'END':
                selected = options[-1]
            elif kind == 'UP_ARROW':
                selected = next((i for i in reversed(options) if current is not None and i < current), options[-1])
            else:
                selected = next((i for i in options if current is not None and i > current), options[0])
            session.menu_cursor = selected
            session.menu_offset = max(0, min(selected, max(offset, selected-capacity+1)))
    elif kind in {'RET','NUMPAD_ENTER','SPACE','LEFTMOUSE'}:
        index = hovered if kind == 'LEFTMOUSE' else session.menu_cursor
        if index is None:
            if kind == 'LEFTMOUSE':
                session.menu = None
        elif enabled(session, items[index][1], clipboard):
            action = items[index][1]
            session.menu = None
            return action
    elif kind in {'ESC','RIGHTMOUSE'}:
        session.menu = None
    return None
