"""Set 1 physical positions, extended keys have bit 8 set."""
ROWS = [list(range(2,14)),list(range(15,28)),list(range(30,41))+[28],
        [42]+list(range(44,54))+[54], [29,56,57,312,285,71]]
KEYS = {code:(r,c) for r,row in enumerate(ROWS) for c,code in enumerate(row)}
AUX = set(range(71,84)) | {328,331,333,336,284,309,55,69,74,78}

def resolve_slot(code, coarse=False):
    if code in AUX:
        code = 71
    if code == 43:
        code = 27
    if code not in KEYS:
        return
    row,col = KEYS[code]
    side = 'both' if code==57 else ('left' if col < [5,6,5,6,2][row] else 'right')
    if coarse:
        return side, {'left':33,'right':37,'both':57}[side]
    return side,code

def slot_center(slot, dual=False):
    r,c = KEYS[slot]
    x = ([.04,.13,.46,.79,.87,.96][c] if r==4 else (c+.5)/len(ROWS[r]))
    return (14+x*102 if dual else 20+x*140), 136+r*9

