"""Eileen the Crow on a coin (bbport.ini cheat_eileen_coin=1): throwing a Shining Coin in Cathedral Ward
summons Eileen the Crow as an ally, the way the Beckoning Bell brings the game's own NPC allies (she
arrives beside you; there are no NPC summon signs in Bloodborne). Offline only.

Writes a layer (out/eileen_coin) from the game's own files:
- gameparam (on --source, the layer below, which edits the same archive):
  * SpEffect MARK (5, the leftover "test_cureitem") becomes a copy of 56 (as slowmo_params.py does with
    23: the engine ties 56's behaviour to its id, so the copy only exists), lasting MARK_TIME seconds.
  * Bullet 300 (the thrown Shining Coin, its only user) puts MARK on whoever throws it
    (spEffectIDForShooter).
  * NpcThinkParam THINK (6970, an unused test row) = Alfred's co-op AI (6153: co-op logic, never
    walks home) with Eileen's own battle goal (6160).
- map/MapStudio m24_01_00_00/01/11: a summonable Eileen, appended as the last part: a copy of Alfred's
  co-op part (c0000_0002, "pseudo-multi co-op NPC") named c0000_0090, entity EILEEN, think THINK,
  NpcParam 6153 (Alfred's co-op stats and team), CharaInitParam 6160 (Eileen's outfit and weapons).
- event m24_01_00_00: event EVENT_ID, started from event 0: disables EILEEN (unless she was summoned),
  waits until the player has MARK, clears it, summons EILEEN with the NPC-summon instruction the bell
  templates use (2003[51], no point: beside the player), waits, restarts.
"""
import argparse
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from quit_menu import unpack_dcx, pack_dcx, bnd4_files, rebuild_bnd4  # noqa: E402

GAME_PARAMS = Path('dvdroot_ps4') / 'param' / 'gameparam' / 'gameparam.parambnd.dcx'
MAPS = Path('dvdroot_ps4') / 'map' / 'MapStudio'
EVENTS = Path('dvdroot_ps4') / 'event'
AREA = 'm24_01_00_00'                                   # Cathedral Ward
MSBS = ('m24_01_00_00', 'm24_01_00_01', 'm24_01_00_11')  # its map variants

MARK, MARK_TEMPLATE, MARK_TIME = 5, 56, 1.0
SPEFFECT_SIZE, EFFECT_ENDURANCE = 0x210, 0x08
COIN_BULLET, SHOOTER_EFFECT = 300, 0x60
THINK, THINK_TEMPLATE, EILEEN_GOAL, BATTLE_GOAL, THINK_SIZE = 6970, 6153, 6160, 0x04, 148
NPC_PARAM, EILEEN_LOOK = 6153, 6160
TEMPLATE_PART, NEW_PART, NEW_NUMBER = 'c0000_0002', 'c0000_0090', 90
EILEEN = 2410960
EVENT_ID, SUMMON_FLAG = 12414980, 12414981
PLAYER = 10000
ENEMY_TYPE = 2


# ---- gameparam ----------------------------------------------------------------------------------
def bnd_name(bnd, entry):
    no, = struct.unpack_from('<I', bnd, entry + 0x20)
    end = no
    while bnd[end:end + 2] != b'\0\0':
        end += 2
    return bnd[no:end].decode('utf-16le').replace('\\', '/').split('/')[-1]


def rows(bnd, start):
    count, = struct.unpack_from('<H', bnd, start + 0x0A)
    out = {}
    for i in range(count):
        rid, data, _name = struct.unpack_from('<QQQ', bnd, start + 0x40 + i * 0x18)
        out[rid & 0xFFFFFFFF] = start + data
    return out


def build_params(raw):
    bnd = bytearray(unpack_dcx(raw))
    files = {bnd_name(bnd, e): o for e, o, _l, _id in bnd4_files(bnd)}
    effects = rows(bnd, files['SpEffectParam.param'])
    src, dst = effects[MARK_TEMPLATE], effects[MARK]
    bnd[dst:dst + SPEFFECT_SIZE] = bnd[src:src + SPEFFECT_SIZE]
    struct.pack_into('<f', bnd, dst + EFFECT_ENDURANCE, MARK_TIME)
    bullets = rows(bnd, files['Bullet.param'])
    o = bullets[COIN_BULLET]
    if struct.unpack_from('<i', bnd, o + SHOOTER_EFFECT)[0] not in (0, -1, MARK):
        raise ValueError(f'Bullet {COIN_BULLET} already puts an effect on its shooter')
    struct.pack_into('<i', bnd, o + SHOOTER_EFFECT, MARK)
    thinks = rows(bnd, files['NpcThinkParam.param'])
    src, dst = thinks[THINK_TEMPLATE], thinks[THINK]
    bnd[dst:dst + THINK_SIZE] = bnd[src:src + THINK_SIZE]
    struct.pack_into('<i', bnd, dst + BATTLE_GOAL, EILEEN_GOAL)
    return pack_dcx(raw, bytes(bnd))


# ---- map (MSB) ----------------------------------------------------------------------------------
def wstr(d, o):
    e = o
    while d[e:e + 2] != b'\0\0':
        e += 2
    return d[o:e].decode('utf-16le')


def msb_params(d):
    o, out = 0x10, {}
    while o:
        _ver, cnt, noff = struct.unpack_from('<IIQ', d, o)
        offs = struct.unpack_from(f'<{cnt}Q', d, o + 16)
        out[wstr(d, noff)] = (o, list(offs[:-1]))
        o = offs[-1]
    return out


def add_eileen(raw):
    d = unpack_dcx(raw)
    tables = msb_params(d)
    po, offs = tables['PARTS_PARAM_ST']
    if struct.unpack_from('<Q', d, po + 16 + 8 * len(offs))[0] != 0:
        raise ValueError('PARTS_PARAM_ST is not the last table')
    names, template, enemies = {}, None, 0
    for k, eo in enumerate(offs):
        name = wstr(d, eo + struct.unpack_from('<Q', d, eo + 8)[0])
        names[name] = eo
        if struct.unpack_from('<I', d, eo + 0x14)[0] == ENEMY_TYPE:
            enemies += 1
        if name == TEMPLATE_PART:
            end = offs[k + 1] if k + 1 < len(offs) else len(d)
            template = bytearray(d[eo:end])
    if template is None or NEW_PART in names:
        raise ValueError(f'{TEMPLATE_PART} missing or {NEW_PART} already there')
    for eo in offs:  # no other part may already have Eileen's entity id
        if struct.unpack_from('<I', d, eo + 0x14)[0] == ENEMY_TYPE:
            ent = struct.unpack_from('<Q', d, eo + 0xB0)[0]
            if struct.unpack_from('<i', d, eo + ent)[0] == EILEEN:
                raise ValueError(f'entity {EILEEN} is taken')
    if len(d) != offs[-1] + len(d[offs[-1]:]) or len(d) % 8:
        raise ValueError('unexpected end of the map file')
    t = template
    name_at = struct.unpack_from('<Q', t, 8)[0]
    if wstr(t, name_at) != TEMPLATE_PART:
        raise ValueError('template name')
    t[name_at:name_at + 2 * len(NEW_PART)] = NEW_PART.encode('utf-16le')
    struct.pack_into('<I', t, 0x10, NEW_NUMBER)
    struct.pack_into('<I', t, 0x18, enemies)
    ent, typ = struct.unpack_from('<QQ', t, 0xB0)
    struct.pack_into('<i', t, ent, EILEEN)
    think, npc = struct.unpack_from('<ii', t, typ + 8)
    if npc != 6153 or think not in (6152, 6153):     # Alfred's two co-op AIs (Cathedral Ward / ruins)
        raise ValueError(f'{TEMPLATE_PART} is not Alfred\'s co-op part')
    struct.pack_into('<ii', t, typ + 8, THINK, NPC_PARAM)
    struct.pack_into('<i', t, typ + 0x18, EILEEN_LOOK)
    # Rebuild the parts table: one more offset (8 bytes), so its name and entries move by 8.
    ver, cnt, noff = struct.unpack_from('<IIQ', d, po)
    head_end = po + 16 + 8 * cnt
    new_at = len(d) + 8
    head = struct.pack('<IIQ', ver, cnt + 1, noff + 8) + b''.join(struct.pack('<Q', o + 8) for o in offs)
    head += struct.pack('<QQ', new_at, 0)
    body = d[:po] + head + d[head_end:] + bytes(t)
    if len(d[:po] + head + d[head_end:]) != new_at:
        raise ValueError('parts table rebuild')
    return pack_dcx(raw, body)


# ---- events (EMEVD) -----------------------------------------------------------------------------
def evd_read(d):
    q = struct.unpack_from('<16Q', d, 0x10)
    ev_n, ev_o, _in_n, in_o, unk_n, _, ly_n, _, pa_n, pa_o, lf_n, lf_o, arg_len, arg_o, st_len, st_o = q
    if unk_n or ly_n:
        raise ValueError('events with layers are not supported')
    args = d[arg_o:arg_o + arg_len]
    events = []
    for i in range(ev_n):
        eid, ic, io, pc, po, rest, _pad = struct.unpack_from('<QQQQQII', d, ev_o + i * 0x30)
        ins = []
        for k in range(ic):
            bank, iid, alen, aoff, loff = struct.unpack_from('<IIQQQ', d, in_o + io + k * 0x20)
            if loff != 0xFFFFFFFF:
                raise ValueError('instruction layers are not supported')
            ins.append([bank, iid, bytes(args[aoff:aoff + alen]) if alen else b'', aoff if alen else None])
        params = [struct.unpack_from('<QQQQ', d, pa_o + po + k * 0x20) for k in range(pc)]
        events.append({'id': eid, 'ins': ins, 'params': params, 'rest': rest})
    return {'events': events, 'args': bytes(args), 'linked': d[lf_o:lf_o + lf_n * 8], 'lf_n': lf_n,
            'strings': d[st_o:st_o + st_len], 'head': d[:0x10]}


def evd_write(m):
    args, ins_blob, ev_blob, pa_blob = bytearray(m['args']), bytearray(), bytearray(), bytearray()
    for e in m['events']:
        io = len(ins_blob)
        for ins in e['ins']:
            bank, iid, a, aoff = ins
            if a and aoff is None:
                while len(args) % 4:
                    args.append(0)
                aoff = len(args)
                args += a
                ins[3] = aoff
            ins_blob += struct.pack('<IIQQQ', bank, iid, len(a), aoff if a else 0xFFFFFFFF, 0xFFFFFFFF)
        po = len(pa_blob)
        for p in e['params']:
            pa_blob += struct.pack('<QQQQ', *p)
        ev_blob += struct.pack('<QQQQQII', e['id'], len(e['ins']), io if e['ins'] else 0xFFFFFFFF,
                               len(e['params']), po if e['params'] else 0xFFFFFFFF, e['rest'], 0)
    while len(args) % 8:
        args.append(0)
    ev_o = 0x90
    in_o = ev_o + len(ev_blob)
    arg_o = in_o + len(ins_blob)
    pa_o = arg_o + len(args)
    lf_o = pa_o + len(pa_blob)
    st_o = lf_o + len(m['linked'])
    total = st_o + len(m['strings'])
    q = [len(m['events']), ev_o, len(ins_blob) // 0x20, in_o, 0, arg_o, 0, arg_o, len(pa_blob) // 0x20, pa_o,
         m['lf_n'], lf_o, len(args), arg_o, len(m['strings']), st_o]
    head = bytearray(m['head'])
    struct.pack_into('<I', head, 0xC, total)
    return bytes(head) + struct.pack('<16Q', *q) + ev_blob + ins_blob + bytes(args) + pa_blob + m['linked'] + m['strings']


def ins(bank, iid, fmt='', *values):
    return [bank, iid, struct.pack(fmt, *values) if fmt else b'', None]


def eileen_event():
    return [
        ins(1003, 1, '<BBBxI', 1, 1, 0, SUMMON_FLAG),       # skip 1 if she was summoned (flag on)
        ins(2004, 5, '<iB3x', EILEEN, 0),                   # disable her (she only exists when summoned)
        ins(4, 5, '<b3xiiB3x', 0, PLAYER, MARK, 1),         # wait: the player has MARK (threw a coin)
        ins(2004, 21, '<ii', PLAYER, MARK),                 # clear MARK
        ins(2004, 28, '<ii', EILEEN, 4095),                 # network update authority (as the bell templates)
        ins(2003, 51, '<iiiii', 0, EILEEN, 0, SUMMON_FLAG, 0),  # NPC summon: beside the player
        ins(1001, 0, '<f', 3.0),                            # wait 3 s (one summon per throw)
        ins(1000, 4, '<B3x', 1),                            # restart
    ]


def add_event(raw):
    m = evd_read(unpack_dcx(raw))
    ids = {e['id'] for e in m['events']}
    if EVENT_ID in ids or m['events'][0]['id'] != 0:
        raise ValueError(f'event {EVENT_ID} exists or event 0 is not first')
    m['events'][0]['ins'].append(ins(2000, 0, '<iII', 0, EVENT_ID, 0))   # InitializeEvent(0, id, 0)
    m['events'].append({'id': EVENT_ID, 'ins': eileen_event(), 'params': [], 'rest': 1})
    return pack_dcx(raw, evd_write(m))


def check_roundtrip(raw):
    d = unpack_dcx(raw)
    if evd_write(evd_read(d)) != d:
        raise ValueError('the event file does not rebuild unchanged')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('game', type=Path, help='game folder (with dvdroot_ps4)')
    p.add_argument('--out', type=Path, required=True, help='layer folder to write')
    p.add_argument('--source', type=Path, help='a layer whose gameparam to build on')
    a = p.parse_args()
    params_in = (a.source / GAME_PARAMS if a.source and (a.source / GAME_PARAMS).is_file()
                 else a.game / GAME_PARAMS)
    writes = {GAME_PARAMS: build_params(params_in.read_bytes())}
    for name in MSBS:
        rel = MAPS / f'{name}.msb.dcx'
        writes[rel] = add_eileen((a.game / rel).read_bytes())
    rel = EVENTS / f'{AREA}.emevd.dcx'
    raw = (a.game / rel).read_bytes()
    check_roundtrip(raw)
    writes[rel] = add_event(raw)
    for rel, data in writes.items():
        target = a.out / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    print(f'Eileen coin: Cathedral Ward ({len(MSBS)} map variants, event {EVENT_ID})')


if __name__ == '__main__':
    main()
