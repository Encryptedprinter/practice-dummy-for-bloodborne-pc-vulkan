"""Practice Dummy (bbport.ini cheat_practice_dummy, launcher "Cheats"): a Yharnam Huntsman (chr c2630, "crowd A
(large)", with the pitchfork (until 2026-11-24 torch and axe); the user's choice on 2026-11-24 after the Mensis models c1180, c2540, c1190 were tried as
a "Skeletal Puppet") stands in the small ring of white flowers in the Hunter's Dream. It never moves or notices
you (AI think 1, the one the Dream's messengers use) and has an enormous HP pool, so it can be hit for testing.

The Dream's map (map/mapstudio/m21_00_00_00.msb.dcx) gets:
- a model entry for MODEL, inserted at the end of the character models (before the player's c0000), unless
  the map already lists it (the Dream lists c2630 with no part using it: then that entry is used);
- an enemy part PART, inserted at the end of the enemy group (parts are stored grouped by type), copied
  from the messenger c9020_0012 (same ground collision), moved to the flower ring.
Every model reference (part +0x1C) and part reference after the insertion points moves up by one:
objects and dummy objects (type data +0x8: collision), enemies and dummy enemies (type data +0x1C: collision),
events (base data +0: part; treasure type data +0x8; object action type data +0x4). Each reference is
checked to name the same model or part afterwards.
- a sphere region HOME_REGION (entity HOME) at the dummy's spot, appended after the last region (regions are
  not grouped, so no index moves).
gameparam: NpcParam DUMMY_NPC, a copy of a Mensis puppet's row with huge HP, no echoes, no drop.
event m21_00_00_00: event HOME_EVENT, started from event 0: whenever the dummy is outside HOME (knocked
back by a hit), waits HOME_DELAY seconds and short-warps it back onto HOME (facing YAW), then restarts.
"""
import argparse
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import quit_menu  # noqa: E402
from knife_regen import read_param, write_param  # noqa: E402
from ammo_regen import bnd_name  # noqa: E402
import eileen_coin  # noqa: E402  (event file reader/writer)

MAP = Path('dvdroot_ps4') / 'map' / 'mapstudio' / 'm21_00_00_00.msb.dcx'
GAME_PARAMS = Path('dvdroot_ps4') / 'param' / 'gameparam' / 'gameparam.parambnd.dcx'

MODEL, MODEL_TEMPLATE = 'c2630', 'c9050'          # a new model entry would copy the last character model's
PART_NUMBER = 990
PART, PART_TEMPLATE = f'{MODEL}_{PART_NUMBER:04d}', 'c9020_0012'  # same-length names: replaced in place
POSITION = (-8.12, -6.20, -25.66)                 # the flower ring (player_probe snapshots, 2026-11-23)
YAW = -158.5                                      # degrees: he faces the gap in the ring (models face -Z: facing = YAW + 180)
ENTITY = 2100990
THINK = 1                                         # no AI: stands still, never aggroes
PUPPET_NPC, DUMMY_NPC = 263470, 263990             # Central Yharnam huntsman with the pitchfork (長物両手（鋤）, clothing 1;
#                                                    HP 150, 48 echoes; the torch & axe one was 263400); new row
PUPPET_HP, PUPPET_SOULS = 150, 48
NPC_HP, NPC_SOULS, NPC_LOT = 0x20, 0x28, 0x2C
# Hits land (damage as normal) but it doesn't react (user, 2026-11-24): NpcParam weight (u32 kg), superArmorDurability
# (s16 poise: 0 in the huntsman's row, so every hit made it flinch) and knockbackRate (u8, % of knockback cut).
NPC_WEIGHT, NPC_POISE, NPC_KNOCKBACK_CUT = 0x18, 0x118, 0x11E
DUMMY_WEIGHT, DUMMY_POISE, DUMMY_KNOCKBACK_CUT = 9999, 32767, 100
DUMMY_HP = 999_999
EVENTS = Path('dvdroot_ps4') / 'event' / 'm21_00_00_00.emevd.dcx'
HOME, HOME_REGION, HOME_RADIUS = 2102990, 'Practice Dummy home', 0.6   # sphere around the dummy's feet
HOME_EVENT, HOME_DELAY = 12104990, 1.5            # seconds: lets a stagger finish before the warp back
SPHERE, AREA_TARGET, OUTSIDE = 2, 1, 0

# Talking to the dummy (2026-11-24, the user's design): its talk script TALK_ID is a copy of a messenger's
# (t210000: the Talk prompt, the menu, the clean-up) whose menu group is replaced: "Visceral Testing" asks
# "Do you want to enable parry frames on the dummy?"; Yes sets PARRY_FLAG, No clears it. While PARRY_FLAG is
# on, event PARRY_EVENT puts SpEffect 50 (the gun-parry window an enemy's attack animation keeps on it, 0.03 s)
# on the dummy every frame, so a gunshot or a Crow Talon (SpEffect 51; 50 + 51 = 52, the parry) staggers it.
COMPANION_TEST = False      # companion_hound.py (a friendly dog in Central Yharnam): PINNED by the user 2026-11-24
TALKING = False             # PINNED by the user (2026-11-24): no talk script for now; True brings it all back
# SILENT (user, 2026-12-15: "make sure it doesn't silence the regular Yharnam Huntsman"): the Huntsman's voice (idle
# muttering 2630065xx in anim 0, shouts and grunts) is played by sound events in its TimeAct, which every Huntsman shares.
# So the dummy gets ITS OWN animation file: chr/c2633.anibnd.dcx = c2630's with every character-sound event (type 128/129,
# sound type 1) given sound id -1, and its internal names/ids c2630 -> c2633 (same length: nothing moves). Its NpcParam row
# borrows it through normalChangeAnimChrId (s16 at +354; the game's own Huntsman rows set 2630 there, c4025 borrows
# c4022's the same way). Model, textures, sound banks and every other Huntsman stay stock: no c2630 file is written.
SILENT = True
SILENT_CHR, ANIM_CHR_AT = 2633, 354              # c2633: free in chr/ and sound/ (checked 2026-12-15)
CHAR_SOUND = 1                                   # TAE sound type 1 = the character's own sounds (8 = footsteps, kept)
ALWAYS_PARRYABLE = True     # the parry window on the dummy all the time (else only while PARRY_FLAG is on)
TALK_ID, TALK_TEMPLATE, MENU_GROUP = 210990, 't210000.esd', 2147483641
TALK_ARCHIVE = Path('dvdroot_ps4') / 'script' / 'talk' / 'm21_00_00_00.talkesdbnd.dcx'
MSG = Path('dvdroot_ps4') / 'msg'
TALK_FMG = 30                                        # menu.msgbnd: talk menu and dialog texts
PARRY_FLAG, PARRY_EVENT, PARRY_WINDOW = 12104991, 12104993, 50
OPTION, LEAVE = 1, 2                                 # the talk list's results
OPTION_TEXT, LEAVE_TEXT = 15000176, 15000005         # 15000005: the game's own "Leave"
QUESTION_TEXT, ON_TEXT, OFF_TEXT = 10010885, 10010886, 10010887   # empty in every language (the 'japanese'
# folder's leftover Dark Souls texts fill 10010795-97)
TEXTS = {OPTION_TEXT: 'Visceral Testing',
         QUESTION_TEXT: 'Do you want to enable parry frames on the dummy?',
         ON_TEXT: 'Parry frames enabled.',
         OFF_TEXT: 'Parry frames disabled.'}

# A TEST LINEUP (2026-11-24): other Mensis models stood beside the dummy, so the user can say in one visit
# which is the real Skeletal Puppet. Each: (model, its Mensis NpcParam row, the new row, entity, x/z offset from
# the dummy). Same no-AI think and huge HP; no home warp. Empty the list once the puppet is found.
# Last used with c2550 (crawler large), c2180 (silverbeast kin), c2560 (Winter Lantern), c2400 (Giant Lost
# Child); the user then chose a plain Yharnam Huntsman instead, so it is empty.
LINEUP = []

ENEMY, DUMMY_ENEMY, OBJECT, DUMMY_OBJECT = 2, 10, 1, 9
TREASURE, OBJ_ACT = 4, 7


# ---- the map file as tables of entries ------------------------------------------------------------------------
def wstr(d, o):
    e = o
    while d[e:e + 2] != b'\0\0':
        e += 2
    return d[o:e].decode('utf-16le')


def read_msb(d):
    """{'head': bytes, 'tables': [{'ver', 'name_blob', 'entries': [bytearray]}]}; entries are self-relative."""
    tables, o = [], 0x10
    while o:
        ver, cnt, noff = struct.unpack_from('<IIQ', d, o)
        offs = list(struct.unpack_from(f'<{cnt}Q', d, o + 16))
        entries_at, nxt = offs[:-1], offs[-1]
        head_end = o + 16 + 8 * cnt
        if noff != head_end:
            raise ValueError('unexpected table layout')
        first = entries_at[0] if entries_at else (nxt or len(d))
        stop = nxt or len(d)
        bounds = entries_at + [stop]
        tables.append({'ver': ver, 'name_blob': bytes(d[head_end:first]),
                       'entries': [bytearray(d[bounds[i]:bounds[i + 1]]) for i in range(len(entries_at))]})
        o = nxt
    return {'head': bytes(d[:0x10]), 'tables': tables}


def write_msb(m):
    out = bytearray(m['head'])
    for k, t in enumerate(m['tables']):
        cnt = len(t['entries']) + 1
        at = len(out)
        head_end = at + 16 + 8 * cnt
        pos = head_end + len(t['name_blob'])
        offs = []
        for e in t['entries']:
            offs.append(pos)
            pos += len(e)
        nxt = pos if k + 1 < len(m['tables']) else 0
        out += struct.pack('<IIQ', t['ver'], cnt, head_end) + b''.join(struct.pack('<Q', x) for x in offs + [nxt])
        out += t['name_blob']
        for e in t['entries']:
            out += e
    return bytes(out)


def table(m, name):
    return next(t for t in m['tables'] if wstr(t['name_blob'], 0) == name)


def q(e, o):
    return struct.unpack_from('<Q', e, o)[0]


def i32(e, o):
    return struct.unpack_from('<i', e, o)[0]


def part_name(e):
    return wstr(e, q(e, 8))


def model_name(e):
    return wstr(e, q(e, 0))


def part_refs(parts, events):
    """(entry, offset) of every part-index field."""
    out = []
    for e in parts:
        ty = i32(e, 0x14)
        if ty in (OBJECT, DUMMY_OBJECT):
            out.append((e, q(e, 0xB8) + 0x8))
        elif ty in (ENEMY, DUMMY_ENEMY):
            out.append((e, q(e, 0xB8) + 0x1C))
    for e in events:
        ty = i32(e, 0x0C)
        out.append((e, q(e, 0x18)))
        if ty == TREASURE:
            out.append((e, q(e, 0x20) + 0x8))
        elif ty == OBJ_ACT:
            out.append((e, q(e, 0x20) + 0x4))
    return out


def snapshot(m):
    """{(id of the entry, offset): the name the reference points to} for every part and model reference."""
    models = table(m, 'MODEL_PARAM_ST')['entries']
    parts = table(m, 'PARTS_PARAM_ST')['entries']
    events = table(m, 'EVENT_PARAM_ST')['entries']
    pn, mn = [part_name(e) for e in parts], [model_name(e) for e in models]
    refs = {}
    for e, o in part_refs(parts, events):
        v = i32(e, o)
        refs[(id(e), o)] = pn[v] if 0 <= v < len(pn) else v
    for e in parts:
        v = i32(e, 0x1C)
        refs[(id(e), 'model')] = mn[v] if v >= 0 else v
    return refs


def add_dummy(raw):
    d = quit_menu.unpack_dcx(raw)
    m = read_msb(d)
    if write_msb(m) != d:
        raise ValueError('the map file does not rebuild unchanged')
    before = snapshot(m)
    models = table(m, 'MODEL_PARAM_ST')['entries']
    parts = table(m, 'PARTS_PARAM_ST')['entries']
    events = table(m, 'EVENT_PARAM_ST')['entries']
    mnames, pnames = [model_name(e) for e in models], [part_name(e) for e in parts]
    if PART in pnames:
        raise ValueError('the dummy is already in the map')

    if MODEL in mnames:                 # the map already lists the model: use it, one more part on it
        m_at, new_model = mnames.index(MODEL), None
        if i32(models[m_at], 0x08) != ENEMY:
            raise ValueError(f'{MODEL} is not a character model here')
        struct.pack_into('<i', models[m_at], 0x18, i32(models[m_at], 0x18) + 1)
    else:                               # model: after the last character (type 2) model
        chr_models = [k for k, e in enumerate(models) if i32(e, 0x08) == ENEMY]
        m_at = chr_models[-1] + 1
        if chr_models != list(range(chr_models[0], m_at)) or mnames[m_at - 1] != MODEL_TEMPLATE:
            raise ValueError('character models are not where expected')
        new_model = bytearray(models[m_at - 1])
        blob = bytes(new_model).replace(MODEL_TEMPLATE.encode('utf-16le'), MODEL.encode('utf-16le'))
        if blob.count(MODEL.encode('utf-16le')) != 3:      # name, folder and file of its source path
            raise ValueError('model template strings')
        new_model = bytearray(blob)
        struct.pack_into('<i', new_model, 0x0C, len(chr_models))   # index among character models
        struct.pack_into('<i', new_model, 0x18, 1)                 # one part uses it

    # part: after the last enemy
    enemies = [k for k, e in enumerate(parts) if i32(e, 0x14) == ENEMY]
    p_at = enemies[-1] + 1
    if enemies != list(range(enemies[0], p_at)):
        raise ValueError('enemies are not stored together')
    for e in parts:
        if q(e, 0xB0) and i32(e, q(e, 0xB0)) == ENTITY:
            raise ValueError(f'entity {ENTITY} is taken')
    new_part = bytearray(parts[pnames.index(PART_TEMPLATE)])
    na = q(new_part, 8)
    new_part[na:na + 2 * len(PART)] = PART.encode('utf-16le')
    struct.pack_into('<i', new_part, 0x10, PART_NUMBER)          # instance number (the name's suffix)
    struct.pack_into('<i', new_part, 0x18, len(enemies))         # index among enemies
    struct.pack_into('<i', new_part, 0x1C, m_at)                 # its model (its index once inserted)
    struct.pack_into('<3f', new_part, 0x28, *POSITION)
    struct.pack_into('<3f', new_part, 0x34, 0.0, YAW, 0.0)
    struct.pack_into('<i', new_part, q(new_part, 0xB0), ENTITY)
    typ = q(new_part, 0xB8)
    struct.pack_into('<ii', new_part, typ + 0x8, THINK, DUMMY_NPC)
    if TALKING:
        struct.pack_into('<i', new_part, typ + 0x10, TALK_ID)  # its talk script

    # shift references, then insert
    for e, o in part_refs(parts, events):
        if i32(e, o) >= p_at:
            struct.pack_into('<i', e, o, i32(e, o) + 1)
    if new_model is not None:
        for e in parts:
            if i32(e, 0x1C) >= m_at:
                struct.pack_into('<i', e, 0x1C, i32(e, 0x1C) + 1)
    if i32(new_part, typ + 0x1C) >= p_at:                     # its own collision reference moves too
        struct.pack_into('<i', new_part, typ + 0x1C, i32(new_part, typ + 0x1C) + 1)
    parts.insert(p_at, new_part)
    if new_model is not None:
        models.insert(m_at, new_model)

    after = snapshot(m)
    changed = [k for k in before if after.get(k) != before[k]]
    if changed:
        raise ValueError(f'{len(changed)} references changed, e.g. {before[changed[0]]} -> {after.get(changed[0])}')
    mine = {k: v for k, v in after.items() if k[0] == id(new_part)}
    if len(after) != len(before) + 2 or mine.get((id(new_part), 'model')) != MODEL:
        raise ValueError(f'the new part references {mine}')
    collision = mine[(id(new_part), typ + 0x1C)]
    if not str(collision).startswith('h'):
        raise ValueError(f'the dummy would stand on {collision}, not a collision')
    regions = table(m, 'POINT_PARAM_ST')['entries']
    region = home_region(len(regions))
    for e in regions:
        if i32(e, q(e, 0x48)) == HOME:
            raise ValueError(f'region entity {HOME} is taken')
    regions.append(region)
    out = write_msb(m)
    model_bytes = len(new_model) + 8 if new_model is not None else 0
    if len(out) != len(d) + len(new_part) + model_bytes + len(region) + 16:
        raise ValueError('unexpected size')
    return quit_menu.pack_dcx(raw, out), collision


def add_lineup(raw):
    """The LINEUP models beside the dummy (msbb inserts and fixes every reference, then checks them all)."""
    import msbb
    if not LINEUP:
        return raw
    m = msbb.Msb(quit_menu.unpack_dcx(raw))
    models, parts = m.table('MODEL_PARAM_ST'), m.table('PARTS_PARAM_ST')
    template_model = next(e for e in models if msbb.model_name(e) == MODEL_TEMPLATE)
    for model, _src, npc, entity, (dx, dz) in LINEUP:
        blob = template_model.replace(MODEL_TEMPLATE.encode('utf-16le'), model.encode('utf-16le'))
        if blob.count(model.encode('utf-16le')) != 3:
            raise ValueError('model template strings')
        k = msbb.insert_model(m, blob)
        part = bytearray(next(e for e in parts if msbb.part_name(e) == PART))
        na = q(part, 8)
        part[na:na + 2 * len(PART)] = (model + '_0000').encode('utf-16le')
        struct.pack_into('<i', part, 0x1C, k)
        struct.pack_into('<3f', part, 0x28, POSITION[0] + dx, POSITION[1], POSITION[2] + dz)
        struct.pack_into('<i', part, q(part, 0xB0), entity)
        struct.pack_into('<ii', part, q(part, 0xB8) + 0x8, THINK, npc)
        msbb.insert_part(m, bytes(part))
        parts = m.table('PARTS_PARAM_ST')
    msbb.check_refs(m)
    return quit_menu.pack_dcx(raw, m.write())


def home_region(index):
    """A sphere region (MSBB layout: 0x50 header; name; two int16 zeros at 4-byte steps; shape data at an 8-byte
    boundary; entity id; padded to 8), like the Dream's own sphere region "wind source"."""
    name = HOME_REGION.encode('utf-16le') + bytes(2)
    a_at = 0x50 + len(name) + (-(0x50 + len(name)) % 4)
    b_at = a_at + 4
    shape_at = b_at + 4 + (-(b_at + 4) % 8)
    ent_at = shape_at + 4
    size = ent_at + 4 + (-(ent_at + 4) % 8)
    e = bytearray(size)
    struct.pack_into('<QiiI3f3fi', e, 0, 0x50, 0, index, SPHERE, *POSITION, 0.0, YAW, 0.0, 0)
    struct.pack_into('<QQQQ', e, 0x30, a_at, b_at, shape_at, ent_at)
    e[0x50:0x50 + len(name)] = name
    struct.pack_into('<f', e, shape_at, HOME_RADIUS)
    struct.pack_into('<i', e, ent_at, HOME)
    return bytes(e)


def home_event():
    ins = eileen_coin.ins
    return [
        ins(3, 2, '<bB2xii', 0, OUTSIDE, ENTITY, HOME),       # wait: the dummy is outside its home sphere
        ins(1001, 0, '<f', HOME_DELAY),                        # let the hit reaction play out
        ins(2004, 41, '<iB3xii', ENTITY, AREA_TARGET, HOME, -1),  # short warp back onto the region (its facing)
        ins(1000, 4, '<B3x', 1),                               # restart
    ]


def add_event(raw):
    eileen_coin.check_roundtrip(raw)
    m = eileen_coin.evd_read(quit_menu.unpack_dcx(raw))
    if HOME_EVENT in {e['id'] for e in m['events']} or m['events'][0]['id'] != 0:
        raise ValueError(f'event {HOME_EVENT} exists or event 0 is not first')
    m['events'][0]['ins'].append(eileen_coin.ins(2000, 0, '<iII', 0, HOME_EVENT, 0))   # InitializeEvent(0, id, 0)
    m['events'].append({'id': HOME_EVENT, 'ins': home_event(), 'params': [], 'rest': 1})
    if PARRY_EVENT in {e['id'] for e in m['events']}:
        raise ValueError(f'event {PARRY_EVENT} exists')
    ins = eileen_coin.ins
    m['events'][0]['ins'].append(ins(2000, 0, '<iII', 1, PARRY_EVENT, 0))
    m['events'].append({'id': PARRY_EVENT, 'params': [], 'rest': 1, 'ins': [
        *([] if ALWAYS_PARRYABLE else [ins(3, 0, '<bBBxi', 0, 1, 0, PARRY_FLAG)]),   # wait: parry frames on
        ins(2004, 8, '<iiB3x', ENTITY, PARRY_WINDOW, 0),     # the gun-parry window on the dummy
        ins(1001, 1, '<i', 1),                               # one frame
        ins(1000, 4, '<B3x', 1),                             # restart
    ]})
    return quit_menu.pack_dcx(raw, eileen_coin.evd_write(m))


# ---- the talk script, its archive entry and its texts ------------------------------------------------------
def talk_script(template):
    """The messenger's script with its menu group replaced by Visceral Testing."""
    import esd
    s = esd.read(template)
    group = next(g for gid, g in s.groups if gid == MENU_GROUP)
    by_id = {st.id: st for st in group}
    menu_shown = by_id[2]                       # c1_41: the list; its first condition reads the choice
    if not any((c.bank, c.id) == (1, 41) for c in menu_shown.entry) or 'f23()' not in esd.disassemble(menu_shown.conditions[0].evaluator):
        raise ValueError('the template talk script is not the expected messenger script')
    read_choice = menu_shown.conditions[0].evaluator
    end = by_id[23]                             # ends the conversation (c7_-1(0))

    def cmd(bank, cid, *args):
        return esd.Command(bank, cid, [esd.int_arg(a) for a in args])

    def call_equals(function, value):
        return esd.push_int(function) + bytes([0x84, 0xA6]) + esd.push_int(value) + b'\x95\xa1'

    def reg0_is(value):
        return b'\xaf' + esd.push_int(value) + b'\x95\xa1'

    always = b'\x41\xa1'                         # push 1, end
    start, clear, fill, show, ask, yes, no = (esd.State(i) for i in range(7))
    end.id = 7
    start.conditions = [esd.Condition(clear, always)]
    clear.entry = [esd.Command(1, 20, [])]
    clear.conditions = [esd.Condition(fill, always)]
    fill.entry = [cmd(1, 19, OPTION, OPTION_TEXT, -1), cmd(1, 19, LEAVE, LEAVE_TEXT, -1)]
    fill.conditions = [esd.Condition(show, always)]
    show.entry = [esd.Command(1, 41, [])]
    show.conditions = [esd.Condition(end, read_choice), esd.Condition(end, reg0_is(LEAVE)),
                       esd.Condition(ask, reg0_is(OPTION))]
    # Yes/No, as the Rebirth question: f22 is the button pressed, f21 whether the dialog is still open.
    ask.entry = [cmd(1, 17, 2, QUESTION_TEXT, 3, 4, 2)]
    ask.conditions = [esd.Condition(yes, call_equals(22, 1)), esd.Condition(no, call_equals(21, 0))]
    yes.entry = [cmd(1, 11, PARRY_FLAG, 1), cmd(1, 17, 1, ON_TEXT, 1, 0, 1)]
    yes.conditions = [esd.Condition(clear, call_equals(21, 0))]
    no.entry = [cmd(1, 11, PARRY_FLAG, 0), cmd(1, 17, 1, OFF_TEXT, 1, 0, 1)]
    no.conditions = [esd.Condition(clear, call_equals(21, 0))]
    group[:] = [start, clear, fill, show, ask, yes, no, end]
    return esd.write(s)


def bnd4_entries(data):
    """[(file id, name, body)] of a BND4 (0x24-byte entries, UTF-16 names, no hash table)."""
    if data[0x32] != 0 or struct.unpack_from('<Q', data, 0x38)[0] != 0:
        raise ValueError('BND4 with a hash table')
    out = []
    for entry, offset, length, file_id in quit_menu.bnd4_files(data):
        name = wstr(data, struct.unpack_from('<I', data, entry + 0x20)[0])
        out.append((file_id, name, bytes(data[offset:offset + length])))
    return out


def bnd4_write(template, entries):
    """A BND4 laid out as the game's: header, entries, names, then the files at 16-byte steps."""
    n = len(entries)
    out = bytearray(template[:0x40])
    struct.pack_into('<I', out, 0x0C, n)
    names_at = 0x40 + n * 0x24
    names, name_offs = bytearray(), []
    for _id, name, _body in entries:
        name_offs.append(names_at + len(names))
        names += name.encode('utf-16le') + b'\0\0'
    names_end = names_at + len(names)
    struct.pack_into('<Q', out, 0x28, names_end)
    table = bytearray()
    body_blob, pos = bytearray(), names_end
    offs = []
    for _id, _name, body in entries:
        pos += -pos % 16
        offs.append(pos)
        pos += len(body)
    for (file_id, _name, body), off, noff in zip(entries, offs, name_offs):
        table += struct.pack('<IiQQIII', 0x40, -1, len(body), len(body), off, file_id, noff)
    out += table + names
    for (_id, _n, body), off in zip(entries, offs):
        out += b'\0' * (off - len(out))
        out += body
    return bytes(out)


def talk_archive(raw):
    bnd = quit_menu.unpack_dcx(raw)
    entries = bnd4_entries(bnd)
    if bnd4_write(bnd, entries) != bnd:
        raise ValueError('the talk archive does not rebuild unchanged')
    if any(name.endswith(f't{TALK_ID}.esd') for _i, name, _b in entries):
        raise ValueError(f'talk script {TALK_ID} exists')
    tid, tname, tbody = next(e for e in entries if e[1].endswith('\\' + TALK_TEMPLATE))
    entries.append((max(e[0] for e in entries) + 1, tname.replace(TALK_TEMPLATE, f't{TALK_ID}.esd'), talk_script(tbody)))
    return quit_menu.pack_dcx(raw, bnd4_write(bnd, entries))


def menu_texts(raw):
    bnd = quit_menu.unpack_dcx(raw)
    files = {fid: bnd[o:o + n] for _e, o, n, fid in quit_menu.bnd4_files(bnd)}
    strings = quit_menu.read_fmg(files[TALK_FMG])
    taken = [k for k in TEXTS if strings.get(k)]
    if taken:
        raise ValueError(f'menu text ids {taken} are taken')
    strings.update(TEXTS)
    return quit_menu.pack_dcx(raw, quit_menu.rebuild_bnd4(bnd, {TALK_FMG: quit_menu.write_fmg(files[TALK_FMG], strings)}))


def silent_anibnd(raw):
    """c2630.anibnd.dcx (raw DCX) -> c<SILENT_CHR>.anibnd.dcx: every character-sound event muted, names/ids renamed."""
    import tae
    old, new = f'c{MODEL[1:]}', f'c{SILENT_CHR}'
    bnd = bytearray(quit_menu.unpack_dcx(raw))
    files = quit_menu.bnd4_files(bnd)
    start = min(o for _e, o, _l, _f in files)
    head = bytes(bnd[:start])                                   # entry table + UTF-16 names (full paths)
    bnd[:start] = head.replace(old.encode('utf-16le'), new.encode('utf-16le'))
    replace, muted, left = {}, 0, 0
    for e, o, l, fid in files:
        name = bnd_name(bnd, e)
        d = bytes(bnd[o:o + l])
        if name.lower().endswith('.tae'):
            t = bytearray(d.replace(old.encode('utf-16le'), new.encode('utf-16le')))
            for at in (0x50, 0x90, 0x94):
                if struct.unpack_from('<i', t, at)[0] != 200000 + int(MODEL[1:]):
                    raise ValueError(f'{name}: unexpected TimeAct id')
                struct.pack_into('<i', t, at, 200000 + SILENT_CHR)
            for a in tae.read(bytes(t))['anims']:
                for ev in a['events']:
                    if ev['type'] in (128, 129):
                        typ, sid = struct.unpack_from('<ii', t, ev['params_at'])
                        if typ == CHAR_SOUND and sid != -1:
                            struct.pack_into('<i', t, ev['params_at'] + 4, -1)
                            muted += 1
            left = sum(1 for a in tae.read(bytes(t))['anims'] for ev in a['events'] if ev['type'] in (128, 129)
                       and struct.unpack_from('<ii', t, ev['params_at'])[0] == CHAR_SOUND
                       and struct.unpack_from('<ii', t, ev['params_at'])[1] != -1)
            replace[fid] = bytes(t)
        elif name.lower().endswith('.hkx') and old.encode() in d:
            replace[fid] = d.replace(old.encode(), new.encode())
    if not muted or left:
        raise ValueError(f'silent dummy: {muted} sound events muted, {left} left')
    out = quit_menu.rebuild_bnd4(bytes(bnd), replace)
    if old.encode('utf-16le') in out[:start] or any(old.encode() in out[o:o + l] for _e, o, l, _f in quit_menu.bnd4_files(out)):
        raise ValueError(f'silent dummy: {old} left inside the copy')
    return quit_menu.pack_dcx(raw, out), muted


def build_params(raw):
    bnd = quit_menu.unpack_dcx(raw)
    files = {bnd_name(bnd, e): (o, n, fid) for e, o, n, fid in quit_menu.bnd4_files(bnd)}
    o, n, fid = files['NpcParam.param']
    p = read_param(bnd[o:o + n])
    if write_param(p) != bnd[o:o + n]:
        raise ValueError('NpcParam does not rebuild unchanged')
    rows = {r[0]: r[1] for r in p['rows']}
    row = bytearray(rows[PUPPET_NPC])
    if struct.unpack_from('<i', row, NPC_HP)[0] != PUPPET_HP or struct.unpack_from('<i', row, NPC_SOULS)[0] != PUPPET_SOULS:
        raise ValueError(f'NpcParam {PUPPET_NPC} is not the expected row')
    struct.pack_into('<i', row, NPC_HP, DUMMY_HP)
    struct.pack_into('<i', row, NPC_SOULS, 0)
    struct.pack_into('<i', row, NPC_LOT, -1)
    struct.pack_into('<I', row, NPC_WEIGHT, DUMMY_WEIGHT)
    struct.pack_into('<h', row, NPC_POISE, DUMMY_POISE)
    row[NPC_KNOCKBACK_CUT] = DUMMY_KNOCKBACK_CUT
    if SILENT:
        struct.pack_into('<h', row, ANIM_CHR_AT, SILENT_CHR)
    new_rows = {DUMMY_NPC: (bytes(row), 'Practice Dummy')}
    if COMPANION_TEST:
        import companion_hound
        new_rows[companion_hound.HOUND_NPC] = (companion_hound.hound_row(rows), 'Companion Hound')
        new_rows[companion_hound.LEADER_NPC] = (companion_hound.leader_row(rows), 'Companion Hound leader')
    for model, src, npc, _entity, _offset in LINEUP:
        r = bytearray(rows[src])
        struct.pack_into('<i', r, NPC_HP, DUMMY_HP)
        struct.pack_into('<i', r, NPC_SOULS, 0)
        struct.pack_into('<i', r, NPC_LOT, -1)
        new_rows[npc] = (bytes(r), f'Practice Dummy lineup {model}')
    new = write_param(p, new_rows)
    replace = {fid: new}
    if COMPANION_TEST:                  # the Companion Hound's own AI settings
        import companion_hound
        to, tn, tfid = files['NpcThinkParam.param']
        tp = read_param(bnd[to:to + tn])
        if write_param(tp) != bnd[to:to + tn]:
            raise ValueError('NpcThinkParam does not rebuild unchanged')
        trows = {r[0]: r[1] for r in tp['rows']}
        replace[tfid] = write_param(tp, {companion_hound.HOUND_THINK: (companion_hound.think_row(trows), 'Companion Hound')})
    return quit_menu.pack_dcx(raw, quit_menu.rebuild_bnd4(bnd, replace))


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('game', type=Path, help='game folder (with dvdroot_ps4)')
    ap.add_argument('--out', type=Path, required=True, help='layer folder to write')
    ap.add_argument('--source', type=Path, help='a layer whose gameparam to build on')
    a = ap.parse_args()
    msb, collision = add_dummy((a.game / MAP).read_bytes())
    msb = add_lineup(msb)
    if COMPANION_TEST:                  # the Companion Hound test rides along (its own maps, Central Yharnam)
        import companion_hound
        companion_hound.write_maps(a.game, a.out)
        companion_hound.write_events(a.game, a.out)   # stage 2: following
    target = a.out / MAP
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(msb)
    target = a.out / EVENTS
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(add_event((a.game / EVENTS).read_bytes()))
    # The talk archive and menu texts: on top of the layers that edit them before this one (Rebirth's, Quit
    # to Desktop's), found beside this layer in the output folder; else the game's.
    layers = a.out.resolve().parent
    if TALKING:
        talk_in = next((p for p in (layers / 'rebirth' / TALK_ARCHIVE, a.game / TALK_ARCHIVE) if p.is_file()))
        target = a.out / TALK_ARCHIVE
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(talk_archive(talk_in.read_bytes()))
    languages = 0
    for folder in (sorted(p for p in (a.game / MSG).iterdir() if p.is_dir()) if TALKING else []):
        rel = MSG / folder.name / 'menu.msgbnd.dcx'
        src = next((p for p in (layers / 'rebirth' / rel, layers / 'quit_text' / rel, a.game / rel) if p.is_file()), None)
        if src:
            target = a.out / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(menu_texts(src.read_bytes()))
            languages += 1
    if SILENT:
        anibnd, muted = silent_anibnd((a.game / 'dvdroot_ps4' / 'chr' / f'{MODEL}.anibnd.dcx').read_bytes())
        target = a.out / 'dvdroot_ps4' / 'chr' / f'c{SILENT_CHR}.anibnd.dcx'
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(anibnd)
        # The animation chr id also picks the behaviour script action/script/c<id>.hks: without it loading the
        # Hunter's Dream crashed (hksL_loadbuffer buff NULL, 2026-12-15). c2630.hks names no chr id: a plain copy.
        hks = a.out / 'dvdroot_ps4' / 'action' / 'script' / f'c{SILENT_CHR}.hks'
        hks.parent.mkdir(parents=True, exist_ok=True)
        hks.write_bytes((a.game / 'dvdroot_ps4' / 'action' / 'script' / f'{MODEL}.hks').read_bytes())
        print(f'Practice Dummy: silent (its own c{SILENT_CHR}.anibnd + .hks, {muted} voice/body sound events muted; '
              f'every other Huntsman unchanged)')
    params_in = (a.source / GAME_PARAMS if a.source and (a.source / GAME_PARAMS).is_file()
                 else a.game / GAME_PARAMS)
    target = a.out / GAME_PARAMS
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(build_params(params_in.read_bytes()))
    print(f'Practice Dummy: {PART} (NpcParam {DUMMY_NPC}, {DUMMY_HP} HP, no AI) in the Hunter\'s Dream '
          f'at {POSITION}, standing on {collision}')


if __name__ == '__main__':
    main()
