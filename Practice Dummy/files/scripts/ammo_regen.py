"""Ammo regen on third melee-hit, per weapon (launcher "Cheats"): Reiterpallasch (bbport.ini
cheat_ammo_regen, --weapon reiterpallasch) and Rifle Spear (cheat_ammo_regen_rifle_spear, --weapon
rifle_spear). run.py passes one --weapon per toggle that is on.

Writes a layer (dvdroot_ps4/param/gameparam/gameparam.parambnd.dcx) in which every landed melee
hit gives +1 Quicksilver Bullet; patches.py's AMMO_REGEN patch (scripts/ammo_regen.xml) then lets
only every 3rd gain through.

How: the Reiterpallasch's melee attacks (AtkParam_Pc rows that already give beasthood on hit with
6650/6651 in spEffectId4, minus the rows bullets use, and only those the Reiterpallasch's moveset uses:
BehaviorParam_PC attack rows of its behaviorVariationId, shared by its upgrades and its Uncanny and Lost
versions) get SpEffect 190008 in a free spEffectId slot. Other weapons give no bullets. 190008 is
the game's own unused "+1 bullet, to the attacker after damage" effect (like the Oedon chain's
111000); it only gets the hostile/friendly target flags (byte 0x167 |= 3) every working hit
effect has.

--source: a layer whose gameparam to build on (the field of view layer edits the same archive).
"""
import argparse
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from quit_menu import unpack_dcx, pack_dcx, bnd4_files  # noqa: E402

GAME_PARAMS = Path('dvdroot_ps4') / 'param' / 'gameparam' / 'gameparam.parambnd.dcx'
PARAMDEFS = Path('dvdroot_ps4') / 'paramdef' / 'paramdef.paramdefbnd.dcx'
BULLET_EFFECT = 190008
ADD_BULLET_NUM = 0x1BC
TARGET_FLAGS = 0x167  # bit 0 effectTargetOpposeTarget, bit 1 effectTargetFriendlyTarget
BEAST_ON_HIT = (6650, 6651)
ATK_SPEFFECT = (0x18, 0x1C, 0x20, 0x24, 0x28)  # AtkParam spEffectId0..4
SLOT_ORDER = (1, 2, 3, 0)  # slot 4 holds the beasthood effect
# EquipParamWeapon ids (+0, normal); each one's behaviorVariationId covers its upgrades, Uncanny and Lost.
WEAPONS = {'reiterpallasch': (10100000, 'Reiterpallasch'), 'rifle_spear': (10000000, 'Rifle Spear')}
BEHAVIOR_ATTACK = 0  # BehaviorParam refType: refId is an AtkParam row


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


def field_offset(paramdef, wanted):
    """Byte offset of a plain field in a PARAMDEF (0xD0-byte fields from 0x38)."""
    sizes = {'s8': 1, 'u8': 1, 's16': 2, 'u16': 2, 's32': 4, 'u32': 4, 'f32': 4}
    count, size = struct.unpack_from('<HH', paramdef, 0x08)
    off, bits = 0, None
    for i in range(count):
        f = paramdef[0x38 + i * size:0x38 + (i + 1) * size]
        typ = f[0x70:0x90].split(b'\0')[0].decode('latin-1')
        name = f[0x90:0xB0].split(b'\0')[0].decode('latin-1')
        width, = struct.unpack_from('<I', f, 0x64)
        if ':' in name:
            nbits = int(name.split(':')[1])
            if bits is None or bits[0] + nbits > sizes.get(typ, 1) * 8 or bits[1] != typ:
                bits = [0, typ]
                off += sizes.get(typ, 1)
            bits[0] += nbits
            continue
        bits = None
        if name == wanted:
            return off
        off += width
    raise KeyError(wanted)


def build(game, source=None, weapons=('reiterpallasch',)):
    base = Path(source) / GAME_PARAMS if source and (Path(source) / GAME_PARAMS).is_file() else Path(game) / GAME_PARAMS
    raw = base.read_bytes()
    bnd = bytearray(unpack_dcx(raw))
    files = {bnd_name(bnd, e): o for e, o, _l, _id in bnd4_files(bnd)}

    defs = unpack_dcx((Path(game) / PARAMDEFS).read_bytes())
    bullet_def = next(defs[o:o + l] for e, o, l, _id in bnd4_files(defs) if bnd_name(defs, e) == 'BulletParam.paramdef')
    bullet_atk = field_offset(bullet_def, 'atkId_Bullet')
    weapon_def = next(defs[o:o + l] for e, o, l, _id in bnd4_files(defs) if bnd_name(defs, e) == 'EquipParamWeapon.paramdef')
    behavior_def = next(defs[o:o + l] for e, o, l, _id in bnd4_files(defs) if bnd_name(defs, e) == 'BehaviorParam.paramdef')

    # Each chosen weapon's attacks: the AtkParam rows its behavior variation refers to.
    var_at, type_at, ref_at = (field_offset(behavior_def, n) for n in ('variationId', 'refType', 'refId'))
    weapon_rows = rows(bnd, files['EquipParamWeapon.param'])
    behaviors = list(rows(bnd, files['BehaviorParam_PC.param']).values())
    reiter_atks = set()
    for key in weapons:
        wid, name = WEAPONS[key]
        weapon = weapon_rows.get(wid)
        if weapon is None:
            raise ValueError(f'EquipParamWeapon {wid} ({name}) is missing')
        variation, = struct.unpack_from('<i', bnd, weapon + field_offset(weapon_def, 'behaviorVariationId'))
        found = {struct.unpack_from('<i', bnd, o + ref_at)[0] for o in behaviors
                 if struct.unpack_from('<i', bnd, o + var_at)[0] == variation and bnd[o + type_at] == BEHAVIOR_ATTACK}
        if not found:
            raise ValueError(f'no {name} attacks found')
        reiter_atks |= found

    effect = rows(bnd, files['SpEffectParam.param'])[BULLET_EFFECT]
    if bnd[effect + ADD_BULLET_NUM] != 1:
        raise ValueError(f'SpEffect {BULLET_EFFECT} is not the +1 bullet effect')
    bnd[effect + TARGET_FLAGS] |= 0x03

    bullet_atks = {struct.unpack_from('<i', bnd, o + bullet_atk)[0]
                   for o in rows(bnd, files['Bullet.param']).values()}
    changed = 0
    for rid, o in rows(bnd, files['AtkParam_Pc.param']).items():
        slots = [struct.unpack_from('<i', bnd, o + a)[0] for a in ATK_SPEFFECT]
        if rid not in reiter_atks or slots[4] not in BEAST_ON_HIT or rid in bullet_atks or BULLET_EFFECT in slots:
            continue
        free = next((i for i in SLOT_ORDER if slots[i] in (-1, 0)), None)
        if free is not None:
            struct.pack_into('<i', bnd, o + ATK_SPEFFECT[free], BULLET_EFFECT)
            changed += 1
    return pack_dcx(raw, bytes(bnd)), changed


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('game', type=Path, help='game folder (with dvdroot_ps4)')
    p.add_argument('--out', type=Path, required=True, help='layer folder to write')
    p.add_argument('--source', type=Path, help='a layer whose gameparam to build on')
    p.add_argument('--weapon', action='append', choices=sorted(WEAPONS),
                   help='a weapon whose melee hits regenerate ammo (repeatable; default: reiterpallasch)')
    a = p.parse_args()
    weapons = a.weapon or ['reiterpallasch']
    data, changed = build(a.game, a.source, weapons)
    target = a.out / GAME_PARAMS
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)
    names = ' and '.join(WEAPONS[w][1] for w in weapons)
    print(f'Ammo regen: {changed} {names} melee attacks give a Quicksilver Bullet (1 per 3 hits)')


if __name__ == '__main__':
    main()
