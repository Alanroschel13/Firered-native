"""Leitor dos mapas da FireRed 1.1 (ROM original ou tradução PT-BR)."""
import struct
import numpy as np

# Deslocamento dos dados da tradução em relação à FireRed 1.1 original.
TABLES = {'ptbr': 0x360CB4, 'rev1': 0x34EBFC}


def lz77(rom, at):
    assert rom[at] == 0x10, hex(at)
    size = int.from_bytes(rom[at + 1:at + 4], 'little')
    at += 4
    out = bytearray()
    while len(out) < size:
        flags = rom[at]
        at += 1
        for bit in range(7, -1, -1):
            if len(out) >= size:
                break
            if flags >> bit & 1:
                a, b = rom[at], rom[at + 1]
                at += 2
                back = ((a & 15) << 8 | b) + 1
                for _ in range((a >> 4) + 3):
                    out.append(out[-back])
            else:
                out.append(rom[at])
                at += 1
    return bytes(out[:size])


class Rom:
    def __init__(self, path):
        self.data = open(path, 'rb').read()
        self.tilesets = {}
        for name, table in TABLES.items():
            first = self.u32(table)
            if 0x082D0000 <= first < 0x08380000 and self.u32(first) < 200:
                self.kind, self.table = name, table
                break
        else:
            raise SystemExit('ROM sem a tabela de mapas da FireRed 1.1')
        self.layouts = {}
        for i in range(383):
            p = self.u32(self.table + 4 * i)
            if p and self.u32(p + 16):
                self.layouts[i + 1] = self.layout(p)

    def u32(self, p):
        return struct.unpack_from('<I', self.data, p & 0xFFFFFF)[0]

    def u16s(self, p, n):
        return np.frombuffer(self.data, '<u2', n, p & 0xFFFFFF)

    def layout(self, p):
        w, h, border, cells, first, second = (self.u32(p + 4 * i) for i in range(6))
        return dict(address=p, width=w, height=h, primary=first, secondary=second,
                    cells=self.u16s(cells, w * h).reshape(h, w) & 1023,
                    border=self.u16s(border, self.data[(p & 0xFFFFFF) + 24] *
                                     self.data[(p & 0xFFFFFF) + 25]) & 1023)

    def tileset(self, p):
        if p in self.tilesets:
            return self.tilesets[p]
        d = self.data
        a = p & 0xFFFFFF
        packed, second = d[a], d[a + 1]
        tiles, pals, metas, _, attrs = (self.u32(p + 4 + 4 * i) for i in range(5))
        raw = lz77(d, tiles & 0xFFFFFF) if packed else d[tiles & 0xFFFFFF:][:20480]
        raw = np.frombuffer(raw[:len(raw) // 32 * 32], np.uint8)
        px = np.stack([raw & 15, raw >> 4], 1).reshape(-1, 8, 8)
        n = min((attrs - metas) // 16, 384 if second else 640)
        self.tilesets[p] = dict(
            address=p, secondary=bool(second), tiles=px, count=n,
            palettes=self.u16s(pals, 256).reshape(16, 16),
            metatiles=self.u16s(metas, n * 8).reshape(n, 8),
            attributes=np.frombuffer(d, '<u4', n, attrs & 0xFFFFFF))
        return self.tilesets[p]


def rgb(colors):
    c = colors.astype(np.int32)
    return np.stack([c & 31, c >> 5 & 31, c >> 10 & 31], -1) * 255 // 31


class Pair:
    """Conjunto primário e secundário ativos ao mesmo tempo."""

    def __init__(self, rom, primary, secondary):
        a, b = rom.tileset(primary), rom.tileset(secondary)
        self.key = (primary, secondary)
        self.tiles = np.zeros((1024, 8, 8), np.uint8)
        self.tiles[:min(640, len(a['tiles']))] = a['tiles'][:640]
        self.tiles[640:640 + min(384, len(b['tiles']))] = b['tiles'][:384]
        self.pal = np.zeros((16, 16), np.uint16)
        self.pal[:7] = a['palettes'][:7]
        self.pal[7:13] = b['palettes'][7:13]
        self.colors = rgb(self.pal)
        self.metas = np.zeros((1024, 8), np.uint16)
        self.metas[:a['count']] = a['metatiles']
        self.metas[640:640 + b['count']] = b['metatiles']
        self.attrs = np.zeros(1024, np.uint32)
        self.attrs[:a['count']] = a['attributes']
        self.attrs[640:640 + b['count']] = b['attributes']

    def half(self, meta, top):
        """Índices de paleta 16x16 (0 é transparente) de uma das duas camadas."""
        out = np.zeros((16, 16), np.int32)
        for q in range(4):
            e = int(self.metas[meta, q + 4 * top])
            t = self.tiles[e & 1023]
            if e & 1024:
                t = t[:, ::-1]
            if e & 2048:
                t = t[::-1]
            y, x = q // 2 * 8, q % 2 * 8
            out[y:y + 8, x:x + 8] = np.where(t, t + 16 * (e >> 12), 0)
        return out

    def image(self, meta):
        a, b = self.half(meta, 0), self.half(meta, 1)
        return self.colors.reshape(-1, 3)[np.where(b, b, a)].astype(np.uint8)
