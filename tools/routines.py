#!/usr/bin/env python3
"""Assinaturas das rotinas usadas pela evolução por troca. Uso: routines.py PASTA_DO_POKEFIRERED

A tradução tem as mesmas rotinas da revisão 1 em outros endereços. Cada bloco guarda as instruções
e deixa livres as chamadas e os ponteiros. As variáveis saem dos ponteiros do bloco encontrado.
"""
import struct, subprocess, sys
from pathlib import Path

pret, root = Path(sys.argv[1]), Path(__file__).resolve().parents[1]
rom = (pret / 'pokefirered_rev1.gba').read_bytes()
names = {}
for line in subprocess.check_output(['arm-none-eabi-nm', pret / 'pokefirered_rev1.elf'], text=True).splitlines():
    at, _, name = line.split(' ', 2)
    names.setdefault(name, int(at, 16))

# bloco: início, fim, rotinas dentro dele, variáveis lidas dos ponteiros
BLOCKS = [
    ('FIELD', 'CleanupOverworldWindowsAndTilemaps', 'CB2_Overworld', 44,
     ['CleanupOverworldWindowsAndTilemaps', 'CB1_Overworld', 'CB2_Overworld'], ['gMain', 'gQuestLogState', 'gPaletteFade']),
    ('RETURN', 'CB2_ReturnToField', 'CB2_ReturnToFieldContinueScriptPlayMapMusic', 28,
     ['CB2_ReturnToFieldContinueScriptPlayMapMusic'], []),
    ('TARGET', 'GetEvolutionTargetSpecies', 'GetEvolutionTargetSpecies', 0x180, ['GetEvolutionTargetSpecies'], ['gEvolutionTable']),
    ('DEX', 'IsNationalPokedexEnabled', 'IsNationalPokedexEnabled', 62, [], ['gSaveBlock2Ptr']),
    ('BEGIN', 'BeginEvolutionScene', 'BeginEvolutionScene', 76, ['BeginEvolutionScene'], []),
    ('STONE', 'CB2_UseEvolutionStone', 'CB2_UseEvolutionStone', 80, [], ['gCB2_AfterEvolution', 'gPlayerParty']),
    ('AVATAR', 'UpdatePlayerAvatarTransitionState', 'UpdatePlayerAvatarTransitionState', 68, [], ['gPlayerAvatar']),
    ('LOCK', 'LockPlayerFieldControls', 'ArePlayerFieldControlsLocked', 60, [], ['sLockFieldControls']),
]

def half(at): return struct.unpack_from('<H', rom, at)[0]
def word(at): return struct.unpack_from('<I', rom, at)[0]

def pattern(start, end):
    keep = [True] * ((end - start) // 2)
    for at in range(start, end, 2):
        i = (at - start) // 2
        if at % 4 == 0 and at + 4 <= end:
            w = word(at)
            if 0x02000000 <= w < 0x02040000 or 0x03000000 <= w < 0x03008000 or 0x08000000 <= w < 0x09000000:
                keep[i] = keep[i + 1] = False
        if half(at) >> 11 == 30 and at + 4 <= end and half(at + 2) >> 11 == 31:
            keep[i] = keep[i + 1] = False
    return [half(start + 2 * i) if k else -1 for i, k in enumerate(keep)]

out = ['// Gerado por tools/routines.py. -1 é chamada ou ponteiro, que muda com o endereço.']
fields, blocks = [], []
for tag, first, last, size, code, data in BLOCKS:
    start, end = names[first] & 0xffffff, (names[last] & 0xffffff) + size
    p = pattern(start, end)
    hits = [at for at in range(0, 0x200000, 2) if half(at) == p[0] and all(v < 0 or half(at + 2 * i) == v for i, v in enumerate(p))]
    assert hits == [start], (tag, [hex(h) for h in hits])
    out.append(f'static const int32_t SIGN_{tag}[]={{' + ','.join(map(str, p)) + '};')
    blocks.append(f' {{SIGN_{tag},sizeof SIGN_{tag}/4}},')
    for n in code: fields.append((n, len(blocks) - 1, (names[n] & 0xffffff) - start, 0))
    for n in data:
        at = [a for a in range(start, end - 3, 4) if word(a) == names[n]]
        assert at, n
        fields.append((n, len(blocks) - 1, at[0] - start, 1))
    print(tag, len(p), 'livres', p.count(-1))
out.append('static const struct{const int32_t* code;int size;}SIGNS[]={\n' + '\n'.join(blocks) + '\n};')
short = lambda n: 'R_' + n
out.append('enum{' + ','.join(short(f[0]) for f in fields) + ',ROUTINES};')
out.append('// bloco, distância do início, 1 = ler o ponteiro que está ali')
out.append('static const struct{uint8_t block;uint16_t at;uint8_t pointer;}PLACES[]={\n' + '\n'.join(f' {{{b},{a},{p}}}, // {n}' for n, b, a, p in fields) + '\n};')
(root / 'native/routines.h').write_text('\n'.join(out) + '\n')
