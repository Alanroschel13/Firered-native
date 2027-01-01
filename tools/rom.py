"""Inspeciona a ROM local sem modificar o arquivo."""
import argparse
import hashlib
from pathlib import Path
import string

parser = argparse.ArgumentParser()
parser.add_argument('rom', type=Path)
args = parser.parse_args()
rom = args.rom.read_bytes()
if len(rom) < 192 or rom[172:176] != b'BPRE':
    parser.error('Esperado FireRed BPRE')
if (sum(rom[160:190]) + 0x19) % 256:
    parser.error('Checksum do cabeçalho inválido')
print('BPRE revisão', rom[188], 'bytes', len(rom), 'SHA1', hashlib.sha1(rom).hexdigest())
table = dict(enumerate(string.ascii_uppercase + string.ascii_lowercase, 187))
# Hipótese local para F4. Exibir códigos desconhecidos sem descartá-los.
table.update({0:' ', 0x1b:'é', 0x1c:'ê', 0xf4:'ã', 0xab:'!', 254:'|'})
codes = {v:k for k,v in table.items()}
for word in ['Você', 'estão', 'PROFESSOR CARVALHO', 'para ']:
    pattern = bytes(codes[c] for c in word)
    pos = rom.find(pattern)
    if pos >= 0:
        sample = rom[pos:pos+48].split(b'\xff')[0]
        print(word, rom.count(pattern), hex(pos), ''.join(table.get(c, f'[{c:02X}]') for c in sample))
    else:
        print(word, 0)
