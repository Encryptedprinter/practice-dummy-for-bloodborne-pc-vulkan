"""Bloodborne map files (MSB, "MSBB"): read into tables of raw entries and write back, so entries can be
inserted with every index reference fixed up.

Layout (SoulsFormats MSBB, checked against the game's files by round-tripping every map):
- "MSB " header (0x10), then four tables: MODEL_PARAM_ST, EVENT_PARAM_ST, POINT_PARAM_ST, PARTS_PARAM_ST.
- Table header: int32 version, int32 count (entries + 1), int64 name offset, int64[count - 1] entry offsets,
  int64 next-table offset (0 for the last). All offsets are absolute; offsets INSIDE an entry are relative
  to the entry's start, so an entry's bytes can move as one block.
- Entries of one table are stored grouped by type; header +0x18 (parts) / +0x0C (models) / +0x10 (events)
  is the 0-based index within the type.

Cross-references are positions in a table (global, across all types), except ConnectCollision, whose
collision index counts collision parts only:
- part +0x1C model index; object/dummy-object type data +0x08 collision part; enemy/dummy-enemy type
  data +0x1C collision part (+0x28 int16[8] regions); connect-collision type data +0x00 collision (local).
- event entity data +0x00 part, +0x04 region; Treasure +0x08 part; ObjAct +0x04 part; Generator +0x50
  int32[32] parts (+0x30 regions); PlatoonInfo +0x10 int32[32] parts.
- model +0x18 = number of parts using the model.
"""
import struct

TABLES = ('MODEL_PARAM_ST', 'EVENT_PARAM_ST', 'POINT_PARAM_ST', 'PARTS_PARAM_ST')
PART_ENEMY, PART_COLLISION, PART_OBJECT = 2, 5, 1
PART_DUMMY_OBJECT, PART_DUMMY_ENEMY, PART_CONNECT = 9, 10, 11
EV_TREASURE, EV_GENERATOR, EV_OBJACT, EV_PLATOON = 4, 5, 7, 16


def wstr(d, o):
    e = o
    while d[e:e + 2] != b'\0\0':
        e += 2
    return d[o:e].decode('utf-16le')


class Msb:
    def __init__(self, d):
        d = bytes(d)
        if d[:4] != b'MSB ':
            raise ValueError('not an MSB')
        self.head = d[:0x10]
        self.tables = []   # [name, version, gap bytes (name string + padding), [entry bytes...]]
        o = 0x10
        while True:
            ver, cnt, noff = struct.unpack_from('<IIQ', d, o)
            offs = list(struct.unpack_from(f'<{cnt}Q', d, o + 16))
            nxt, offs = offs[-1], offs[:-1]
            head_end = o + 16 + 8 * cnt
            if noff != head_end:
                raise ValueError('table name is not right after the offset table')
            first = offs[0] if offs else (nxt or len(d))
            ends = offs[1:] + [nxt or len(d)]
            entries = [d[a:b] for a, b in zip(offs, ends)]
            self.tables.append([wstr(d, noff), ver, d[head_end:first], entries])
            if not nxt:
                break
            o = nxt
        if [t[0] for t in self.tables] != list(TABLES):
            raise ValueError(f'unexpected tables {[t[0] for t in self.tables]}')

    def table(self, name):
        return self.tables[TABLES.index(name)][3]

    def write(self):
        out = bytearray(self.head)
        for k, (name, ver, gap, entries) in enumerate(self.tables):
            cnt = len(entries) + 1
            start = len(out)
            head_end = start + 16 + 8 * cnt
            pos, offs = head_end + len(gap), []
            for e in entries:
                offs.append(pos)
                pos += len(e)
            nxt = pos if k + 1 < len(self.tables) else 0
            out += struct.pack('<IIQ', ver, cnt, head_end)
            out += b''.join(struct.pack('<Q', x) for x in offs) + struct.pack('<Q', nxt)
            out += gap
            for e in entries:
                out += e
        return bytes(out)


# ---- entry helpers ------------------------------------------------------------------------------
def part_name(e):
    return wstr(e, struct.unpack_from('<Q', e, 8)[0])


def part_type(e):
    return struct.unpack_from('<I', e, 0x14)[0]


def model_name(e):
    return wstr(e, struct.unpack_from('<Q', e, 0)[0])


def model_type(e):
    return struct.unpack_from('<I', e, 8)[0]


def event_type(e):
    return struct.unpack_from('<I', e, 0x0C)[0]


def part_refs(e):
    """(offset in entry, size, target) for each index field of a part; target 'model', 'part',
    'collision' (collision-local) or 'region'."""
    refs = [(0x1C, 4, 'model')]
    t = part_type(e)
    typ = struct.unpack_from('<Q', e, 0xB8)[0]
    if t in (PART_OBJECT, PART_DUMMY_OBJECT):
        refs.append((typ + 0x08, 4, 'part'))
    elif t in (PART_ENEMY, PART_DUMMY_ENEMY):
        refs.append((typ + 0x1C, 4, 'part'))
        refs += [(typ + 0x28 + 2 * i, 2, 'region') for i in range(8)]
    elif t == PART_CONNECT:
        refs.append((typ + 0x00, 4, 'collision'))
    return refs


def event_refs(e):
    ent, typ = struct.unpack_from('<QQ', e, 0x18)
    refs = [(ent + 0, 4, 'part'), (ent + 4, 4, 'region')]
    t = event_type(e)
    if t == EV_TREASURE:
        refs.append((typ + 0x08, 4, 'part'))
    elif t == EV_OBJACT:
        refs.append((typ + 0x04, 4, 'part'))
    elif t == EV_GENERATOR:
        refs += [(typ + 0x30 + 4 * i, 4, 'region') for i in range(8)]
        refs += [(typ + 0x50 + 4 * i, 4, 'part') for i in range(32)]
    elif t == EV_PLATOON:
        refs += [(typ + 0x10 + 4 * i, 4, 'part') for i in range(32)]
    return refs


def _get(e, off, size):
    return struct.unpack_from('<i' if size == 4 else '<h', e, off)[0]


def _set(e, off, size, v):
    struct.pack_into('<i' if size == 4 else '<h', e, off, v)


def check_refs(m):
    """Every index field must be -1 or inside its table; raises otherwise. Returns the count checked."""
    parts, events = m.table('PARTS_PARAM_ST'), m.table('EVENT_PARAM_ST')
    sizes = {'model': len(m.table('MODEL_PARAM_ST')), 'part': len(parts), 'region': len(m.table('POINT_PARAM_ST')),
             'collision': sum(part_type(p) == PART_COLLISION for p in parts)}
    n = 0
    for kind, entries, fn in (('part', parts, part_refs), ('event', events, event_refs)):
        for i, e in enumerate(entries):
            for off, size, target in fn(e):
                v = _get(e, off, size)
                if v != -1 and not 0 <= v < sizes[target]:
                    raise ValueError(f'{kind} {i}: {target} index {v} at +{off:#x} out of range')
                n += 1
    counts = {}
    for p in parts:
        k = _get(p, 0x1C, 4)
        counts[k] = counts.get(k, 0) + 1
    for i, mo in enumerate(m.table('MODEL_PARAM_ST')):
        if struct.unpack_from('<i', mo, 0x18)[0] != counts.get(i, 0):
            raise ValueError(f'model {model_name(mo)}: instance count {struct.unpack_from("<i", mo, 0x18)[0]}'
                             f' but {counts.get(i, 0)} parts use it')
    return n


def _shift(m, target, at):
    """Something was inserted at index `at` of `target`: move every reference >= at up by one."""
    for entries, fn in ((m.table('PARTS_PARAM_ST'), part_refs), (m.table('EVENT_PARAM_ST'), event_refs)):
        for i, e in enumerate(entries):
            b = bytearray(e)
            for off, size, t in fn(b):
                if t == target:
                    v = _get(b, off, size)
                    if v >= at:
                        _set(b, off, size, v + 1)
            entries[i] = bytes(b)


def insert_model(m, entry):
    """Insert a model entry at the end of its type's group; returns its global index."""
    models = m.table('MODEL_PARAM_ST')
    t = model_type(entry)
    group = [i for i, x in enumerate(models) if model_type(x) == t]
    at = group[-1] + 1 if group else next((i for i, x in enumerate(models) if model_type(x) > t), len(models))
    e = bytearray(entry)
    struct.pack_into('<i', e, 0x0C, len(group))
    struct.pack_into('<i', e, 0x18, 0)
    _shift(m, 'model', at)
    models.insert(at, bytes(e))
    return at


def insert_part(m, entry):
    """Insert a part at the end of its type's group, fixing every part reference; returns its index."""
    parts = m.table('PARTS_PARAM_ST')
    t = part_type(entry)
    order = []
    for x in parts:
        if not order or order[-1] != part_type(x):
            order.append(part_type(x))
    if t not in order:
        raise ValueError(f'no parts of type {t} to insert beside')
    group = [i for i, x in enumerate(parts) if part_type(x) == t]
    at = group[-1] + 1
    e = bytearray(entry)
    struct.pack_into('<i', e, 0x18, len(group))
    if t == PART_COLLISION:
        raise ValueError('inserting collisions would also shift connect-collision indices')
    _shift(m, 'part', at)
    for off, size, target in part_refs(e):   # the new part's own references use the old numbering
        if target == 'part' and _get(e, off, size) >= at:
            _set(e, off, size, _get(e, off, size) + 1)
    parts.insert(at, bytes(e))
    models = m.table('MODEL_PARAM_ST')
    k = _get(e, 0x1C, 4)
    mo = bytearray(models[k])
    struct.pack_into('<i', mo, 0x18, struct.unpack_from('<i', mo, 0x18)[0] + 1)
    models[k] = bytes(mo)
    return at
