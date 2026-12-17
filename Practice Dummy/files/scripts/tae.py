"""Reading FromSoftware TimeAct files (TAE, version 0x1000C, 64-bit, little-endian: Bloodborne), as laid out by
SoulsFormats' TAE3: a header, an animation table (id, offset), and per animation its event headers (start time
offset, end time offset, event data offset), event groups, a time table (f32 seconds) and an animation-file block.
An event's data is its type (i32), an unknown i32 and a pointer to its parameters (which follow it).
"""
import struct


def read(data):
    if data[:4] != b'TAE ' or data[7] != 0xFF:
        raise ValueError('not a 64-bit TAE')
    version, = struct.unpack_from('<I', data, 8)
    tae_id, count, anims_at = struct.unpack_from('<IIq', data, 0x50)
    anims = []
    for i in range(count):
        anim_id, at = struct.unpack_from('<qq', data, anims_at + i * 16)
        headers, groups, times, animfile, n_events, n_groups, n_times = struct.unpack_from('<qqqqiii', data, at)
        events = []
        for k in range(n_events):
            start_at, end_at, data_at = struct.unpack_from('<qqq', data, headers + k * 24)
            start, = struct.unpack_from('<f', data, start_at)
            end, = struct.unpack_from('<f', data, end_at)
            etype, unk, params_at = struct.unpack_from('<iiq', data, data_at)
            events.append(dict(index=k, type=etype, start=start, end=end, start_at=start_at, end_at=end_at,
                               data_at=data_at, params_at=params_at))
        anims.append(dict(id=anim_id, at=at, events=events, times_at=times, n_times=n_times, animfile_at=animfile))
    return dict(version=version, id=tae_id, anims=anims)
