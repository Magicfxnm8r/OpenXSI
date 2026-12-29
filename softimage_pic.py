"""Decode 8-bit RGB/RGBA Softimage PIC (uncompressed & mixed-RLE) and deduplicate Blender loads."""
import struct
import zlib
from pathlib import Path
from tempfile import TemporaryDirectory


def _read_packet_channels(data, offset, width, ptype, chan_count):
    out = bytearray()
    remaining = width
    if ptype == 0:  # Uncompressed
        need = width * chan_count
        if offset + need > len(data):
            raise ValueError('Truncated uncompressed Softimage PIC')
        return data[offset:offset + need], offset + need
    if ptype != 2:  # Mixed RLE
        raise ValueError(f'Unsupported Softimage PIC packet type {ptype}')
    while remaining:
        if offset >= len(data):
            raise ValueError('Truncated Softimage PIC')
        token = data[offset]
        offset += 1
        if token == 128:
            count = struct.unpack_from('>H', data, offset)[0]
            offset += 2
        else:
            count = token - 127 if token > 128 else token + 1
        length = chan_count if token >= 128 else chan_count * count
        if not 0 < count <= remaining or offset + length > len(data):
            raise ValueError('Invalid Softimage PIC run')
        chunk = data[offset:offset + length]
        if token >= 128:
            out.extend(chunk * count)
        else:
            out.extend(chunk)
        offset += length
        remaining -= count
    return bytes(out), offset


def png_bytes(path):
    path = Path(path)
    if path.stat().st_size > 64 * 1024 * 1024:
        raise ValueError('Softimage PIC exceeds the import size limit')
    data = path.read_bytes()
    if data[:4] != b'S\x80\xf64' or data[88:92] != b'PICT':
        raise ValueError('Unsupported Softimage PIC header')
    width, height = struct.unpack_from('>HH', data, 92)
    if not width or not height or width * height > 16000000:
        raise ValueError('Invalid Softimage PIC dimensions')

    # Parse chained channel packet descriptors starting at byte 104
    offset = 104
    packets = []
    while True:
        if offset + 4 > len(data):
            raise ValueError('Truncated Softimage PIC channel descriptors')
        chained, size_bits, ptype, channels = struct.unpack_from('>BBBB', data, offset)
        offset += 4
        if size_bits != 8 or ptype not in (0, 2):
            raise ValueError(f'Unsupported Softimage PIC encoding: bits={size_bits} type={ptype}')
        ch_indices = []
        if channels & 0x80:
            ch_indices.append(0)  # R
        if channels & 0x40:
            ch_indices.append(1)  # G
        if channels & 0x20:
            ch_indices.append(2)  # B
        if channels & 0x10:
            ch_indices.append(3)  # A
        packets.append((ptype, ch_indices))
        if not chained:
            break

    has_alpha = any(3 in chs for _, chs in packets)
    bpp = 4 if has_alpha else 3
    pixels = bytearray()
    for _ in range(height):
        pixels.append(0)  # PNG filter type 0
        row = bytearray(width * bpp)
        if has_alpha:
            row[3::4] = b'\xff' * width
        for ptype, ch_indices in packets:
            raw, offset = _read_packet_channels(data, offset, width, ptype, len(ch_indices))
            n_ch = len(ch_indices)
            for local_i, target_c in enumerate(ch_indices):
                row[target_c::bpp] = raw[local_i::n_ch]
        pixels.extend(row)

    def chunk(kind, payload):
        return struct.pack('>I', len(payload)) + kind + payload + struct.pack('>I', zlib.crc32(kind + payload))

    color_type = 6 if has_alpha else 2
    return (b'\x89PNG\r\n\x1a\n'
            + chunk(b'IHDR', struct.pack('>IIBBBBB', width, height, 8, color_type, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(pixels))
            + chunk(b'IEND', b''))


def load_pic_image(pic_path, clip_name=None, reuse_existing=True):
    """Load a Softimage .pic file into bpy.data.images, deduplicating by source path / clip name."""
    import bpy
    pic_path = Path(pic_path)
    norm_src = str(pic_path).lower()
    if reuse_existing:
        if clip_name:
            ex = bpy.data.images.get(clip_name)
            if ex is not None and ex.size[0] > 0:
                return ex
        for im in bpy.data.images:
            if str(im.get('openxsi_source_pic_path', '')).lower() == norm_src and im.size[0] > 0:
                if clip_name and im.name != clip_name:
                    # Distinct Softimage clip alias sharing the same source image
                    break
                return im
    with TemporaryDirectory(prefix='openxsi-pic-') as folder:
        png = Path(folder) / (pic_path.stem + '.png')
        try:
            png.write_bytes(png_bytes(pic_path))
        except struct.error as error:
            raise ValueError('Truncated Softimage PIC header or run') from error
        img = bpy.data.images.load(str(png), check_existing=False)
        img.pack()
    if clip_name:
        img.name = clip_name
    img['openxsi_source_pic_path'] = str(pic_path)
    return img
