"""Crow Talons (Blades of Mercy knife regen) (bbport.ini cheat_knife_regen, launcher "Cheats"): every 5th
landed Blade of Mercy melee hit gives +1 Throwing Knife, up to the knife's own carry limit (20).

Params (a layer, like ammo_regen.py): a new SpEffect KNIFE_EFFECT, a copy of the game's "+1 bullet to the
attacker after damage" effect 190008 asking for KNIFE_SIGNAL bullets instead of 1, goes into a free
spEffectId slot of the Blade of Mercy's melee attacks (the same choice of rows as ammo_regen.py: AtkParam_Pc
rows of its moveset that give beasthood on hit, minus the rows bullets use).

Code (patches.py): the game's "add bullets from a special effect" 0x14DB770 (rdi = the inventory, esi = how
many) gets a hook at its entry: a call asking for KNIFE_SIGNAL goes to a copy of that function with the
Quicksilver Bullet (goods 900, 0x40000384) replaced by the Throwing Knife (goods 1240, 0x400004D8), behind a
counter that lets only every KNIFE_EVERY-th call add one. Every other call runs the original as before (the
Reiterpallasch patch at 0x14DB781 is inside it and unaffected). The copy is relocated: rip-relative
operands and branches out of the function keep their targets.
"""
import argparse
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from quit_menu import unpack_dcx, pack_dcx, bnd4_files, rebuild_bnd4  # noqa: E402
import ammo_regen  # noqa: E402

KNIFE_EFFECT = 190100
KNIFE_SIGNAL = 77                 # addBulletNum of KNIFE_EFFECT: what tells the hook a knife is meant
KNIFE_EVERY = 5
BLADE_OF_MERCY = 4000000          # EquipParamWeapon (+0); its behaviorVariationId covers the upgrades

FN = 0x14DB770                    # add bullets from a special effect (push rbp; mov rbp, rsp; push r15)
FN_END = 0x14DB967                # past its ret and its stack-check failure call
FN_ENTRY_BYTES = bytes.fromhex('554889e54157')
FN_BACK = 0x14DB776
BULLET, KNIFE = 0x40000384, 0x400004D8
# With Crow Talons in Shop on (crow_talon.py: goods 1241 exists), the gains are Crow Talons instead.
CROW_TALON = 0x40000000 | 1241
CAVE, CAVE_END = 0x50D7900, 0x50D7DF0   # free eh_frame_hdr tail (charged_slowmo.py's FREE), below MW_CAVE
COUNTER = 0x56D3FFE               # u16, the last bytes of the data segment's last page


# ---- params ----------------------------------------------------------------------------------------
def read_param(p):
    strings, _s, _u, _v, count = struct.unpack_from('<IHHHH', p, 0)
    data_start, = struct.unpack_from('<Q', p, 0x30)
    table = [struct.unpack_from('<iIqq', p, 0x40 + i * 24) for i in range(count)]
    if data_start != 0x40 + count * 24:
        raise ValueError('unexpected param layout')
    size = table[1][2] - table[0][2]
    rows = [[rid, bytes(p[data:data + size]), name] for rid, _pad, data, name in table]
    return {'head': bytes(p[:0x40]), 'rows': rows, 'size': size, 'strings': strings,
            'gap': bytes(p[data_start + count * size:strings]), 'names': bytes(p[strings:])}


def write_param(m, new_rows=None):
    """As black_brooch.py: new rows {id: (data, name)} go after the last row with a smaller id."""
    rows = [(rid, data, ('old', name)) for rid, data, name in m['rows']]
    for rid, (data, name) in sorted((new_rows or {}).items()):
        if len(data) != m['size'] or rid in {r[0] for r in rows}:
            raise ValueError(f'row {rid}: wrong size or already there')
        at = max((i + 1 for i, r in enumerate(rows) if r[0] < rid), default=0)
        rows.insert(at, (rid, data, ('new', name)))
    count = len(rows)
    data_start = 0x40 + count * 24
    strings = data_start + count * m['size'] + len(m['gap'])
    names, table, body = bytearray(m['names']), bytearray(), bytearray()
    for i, (rid, data, (kind, value)) in enumerate(rows):
        if kind == 'old':
            name = value + strings - m['strings']
        else:
            name = strings + len(names)
            names += value.encode('utf-16le') + b'\0\0'
        table += struct.pack('<iIqq', rid, 0, data_start + i * m['size'], name)
        body += data
    head = bytearray(m['head'])
    struct.pack_into('<I', head, 0, strings)
    struct.pack_into('<H', head, 0x0A, count)
    struct.pack_into('<Q', head, 0x30, data_start)
    return bytes(head) + bytes(table) + bytes(body) + m['gap'] + bytes(names)


def build(game, source=None):
    base = (Path(source) / ammo_regen.GAME_PARAMS if source and (Path(source) / ammo_regen.GAME_PARAMS).is_file()
            else Path(game) / ammo_regen.GAME_PARAMS)
    raw = base.read_bytes()
    bnd = bytearray(unpack_dcx(raw))
    bn = ammo_regen.bnd_name
    files = {bn(bnd, e): o for e, o, _l, _id in bnd4_files(bnd)}
    ids = {bn(bnd, e): (o, n, fid) for e, o, n, fid in bnd4_files(bnd)}

    defs = unpack_dcx((Path(game) / ammo_regen.PARAMDEFS).read_bytes())
    pdef = lambda name: next(defs[o:o + l] for e, o, l, _id in bnd4_files(defs) if bn(defs, e) == name)
    fo = ammo_regen.field_offset
    bullet_atk = fo(pdef('BulletParam.paramdef'), 'atkId_Bullet')
    weapon_def, behavior_def = pdef('EquipParamWeapon.paramdef'), pdef('BehaviorParam.paramdef')
    var_at, type_at, ref_at = (fo(behavior_def, n) for n in ('variationId', 'refType', 'refId'))

    weapon = ammo_regen.rows(bnd, files['EquipParamWeapon.param']).get(BLADE_OF_MERCY)
    if weapon is None:
        raise ValueError(f'EquipParamWeapon {BLADE_OF_MERCY} (Blade of Mercy) is missing')
    variation, = struct.unpack_from('<i', bnd, weapon + fo(weapon_def, 'behaviorVariationId'))
    attacks = {struct.unpack_from('<i', bnd, o + ref_at)[0]
               for o in ammo_regen.rows(bnd, files['BehaviorParam_PC.param']).values()
               if struct.unpack_from('<i', bnd, o + var_at)[0] == variation and bnd[o + type_at] == ammo_regen.BEHAVIOR_ATTACK}
    if not attacks:
        raise ValueError('no Blade of Mercy attacks found')
    bullet_atks = {struct.unpack_from('<i', bnd, o + bullet_atk)[0]
                   for o in ammo_regen.rows(bnd, files['Bullet.param']).values()}

    changed = 0
    for rid, o in ammo_regen.rows(bnd, files['AtkParam_Pc.param']).items():
        slots = [struct.unpack_from('<i', bnd, o + a)[0] for a in ammo_regen.ATK_SPEFFECT]
        if rid not in attacks or slots[4] not in ammo_regen.BEAST_ON_HIT or rid in bullet_atks or KNIFE_EFFECT in slots:
            continue
        free = next((i for i in ammo_regen.SLOT_ORDER if slots[i] in (-1, 0)), None)
        if free is not None:
            struct.pack_into('<i', bnd, o + ammo_regen.ATK_SPEFFECT[free], KNIFE_EFFECT)
            changed += 1
    if not changed:
        raise ValueError('no Blade of Mercy melee attack had a free slot')

    o, n, fid = ids['SpEffectParam.param']
    m = read_param(bytes(bnd[o:o + n]))
    if write_param(m) != bytes(bnd[o:o + n]):
        raise ValueError('SpEffectParam does not rebuild unchanged')
    template = bytearray(next(r[1] for r in m['rows'] if r[0] == ammo_regen.BULLET_EFFECT))
    if template[ammo_regen.ADD_BULLET_NUM] != 1:
        raise ValueError(f'SpEffect {ammo_regen.BULLET_EFFECT} is not the +1 bullet effect')
    template[ammo_regen.ADD_BULLET_NUM] = KNIFE_SIGNAL
    template[ammo_regen.TARGET_FLAGS] |= 0x03
    new = write_param(m, {KNIFE_EFFECT: (bytes(template), 'Crow Talons: a knife every 5th hit')})
    out = rebuild_bnd4(bytes(bnd), {fid: new})
    return pack_dcx(raw, out), changed


# ---- code ------------------------------------------------------------------------------------------
# The copy's fixups, worked out once with a disassembler (the launcher's Python has none) for the function
# whose bytes hash to FN_SHA256: rel32 fields (rip-relative operands, calls and jumps out of it) that must
# keep their absolute targets, and the item code's immediates (0x40000384 and 0x40000385, and one 64-bit
# 0x40000384 << 4).
FN_SHA256 = '3c2a528a012da233e8aff6fb48f1447907996ecbaa6c429fd1df6fdf6e6d4efb'
REL32 = (0x1a, 0x3c, 0x47, 0x139, 0x148, 0x14f, 0x156, 0x162, 0x175, 0x183, 0x197, 0x1d5, 0x1f3)
ITEM_CODES = (0x29, 0x81, 0xa9, 0xb5, 0xfb, 0x107, 0x19e)
ITEM_CODES_X16 = (0x113,)
# The item's bucket in the inventory's hash table, folded in by the compiler: movsx rdx, word [rcx + disp32]
# with disp = 2 * (item code % 0x7E1) (the general lookup at 0x14D9F6B divides by 2017). Without it the copy
# looked in the bullets' bucket, found no knives and started a new knife stack on every gain.
BUCKET_AT = 0x53
HASH_SIZE = 0x7E1


def relocate(code, old_at, new_at, item=KNIFE):
    """The function moved from old_at to new_at, adding Throwing Knives instead of bullets."""
    out = bytearray(code)
    for at in REL32:
        disp, = struct.unpack_from('<i', code, at)
        struct.pack_into('<i', out, at, disp + old_at - new_at)
    if struct.unpack_from('<I', code, BUCKET_AT)[0] != 2 * (BULLET % HASH_SIZE):
        raise ValueError('Crow Talons: unexpected inventory bucket in the copy')
    struct.pack_into('<I', out, BUCKET_AT, 2 * (item % HASH_SIZE))
    for at in ITEM_CODES:
        value, = struct.unpack_from('<I', code, at)
        if value not in (BULLET, BULLET + 1):
            raise ValueError('Crow Talons: unexpected item code in the copy')
        struct.pack_into('<I', out, at, item + value - BULLET)
    for at in ITEM_CODES_X16:
        if struct.unpack_from('<Q', code, at)[0] != BULLET << 4:
            raise ValueError('Crow Talons: unexpected item code in the copy')
        struct.pack_into('<Q', out, at, item << 4)
    return bytes(out)


def code_writes(image_bytes, item=KNIFE):
    """item: the goods code given (KNIFE, or CROW_TALON when that item exists)."""
    import hashlib
    original = image_bytes(FN, FN_END)
    if hashlib.sha256(original).hexdigest() != FN_SHA256:
        raise ValueError(f'Crow Talons: the add-bullets function at {FN + 0x400000:#x} is not the one expected')

    def rel(opcode, at, target, tail=b''):
        size = len(opcode) + 4 + len(tail)
        return opcode + struct.pack('<i', target - (at + size)) + tail

    cave = bytearray()
    here = lambda: CAVE + len(cave)
    # The hook: a KNIFE_SIGNAL call is a knife; anything else runs the original.
    hook_at = here()
    cave += bytes.fromhex('83fe') + bytes([KNIFE_SIGNAL])        # cmp esi, KNIFE_SIGNAL
    je_at = len(cave); cave += bytes.fromhex('7400')              # je knife (fixed below)
    cave += FN_ENTRY_BYTES                                         # the original's first instructions
    cave += rel(b'\xe9', here(), FN_BACK)                           # jmp back into it
    knife_at = here()
    cave[je_at + 1] = knife_at - (CAVE + je_at + 2)
    cave += rel(b'\x66\xff\x05', here(), COUNTER)                  # inc word [counter]
    cave += rel(b'\x66\x83\x3d', here(), COUNTER, bytes([KNIFE_EVERY]))  # cmp word [counter], 5
    jb_at = len(cave); cave += bytes.fromhex('7200')               # jb: not yet
    cave += rel(b'\x66\xc7\x05', here(), COUNTER, b'\0\0')         # mov word [counter], 0
    cave += bytes.fromhex('be01000000')                             # mov esi, 1
    jmp_at = len(cave); cave += bytes.fromhex('eb00')               # jmp copy (fixed below)
    cave[jb_at + 1] = len(cave) - (jb_at + 2)
    cave += b'\xc3'                                                 # ret: no knife this time
    cave += b'\xcc' * (-len(cave) % 16)
    copy_at = here()
    cave[jmp_at + 1] = copy_at - (CAVE + jmp_at + 2)
    cave += relocate(original, FN, copy_at, item)
    if here() > CAVE_END:
        raise ValueError('Crow Talons: the code does not fit')

    hook = rel(b'\xe9', FN, hook_at) + b'\x90' * (len(FN_ENTRY_BYTES) - 5)
    return [(CAVE, bytes(cave)), (FN, hook)]


def check_original(image_bytes):
    if any(image_bytes(CAVE, CAVE_END)):
        raise ValueError(f'Crow Talons: the space at {CAVE + 0x400000:#x} is not free')
    if image_bytes(FN, FN + len(FN_ENTRY_BYTES)) != FN_ENTRY_BYTES:
        raise ValueError(f'Crow Talons: unexpected code at {FN + 0x400000:#x}')


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument('game', type=Path)
    p.add_argument('--out', type=Path, required=True, help='layer folder to write')
    p.add_argument('--source', type=Path, help='a layer whose gameparam to build on')
    a = p.parse_args()
    data, changed = build(a.game, a.source)
    target = a.out / ammo_regen.GAME_PARAMS
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)
    print(f'Crow Talons: {changed} Blade of Mercy melee attacks give a Throwing Knife (1 per {KNIFE_EVERY} hits)')


if __name__ == '__main__':
    main()
