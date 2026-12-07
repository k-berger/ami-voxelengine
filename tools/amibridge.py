#!/usr/bin/env python3
"""Build / run AmiBlitz programs on Amiberry from the command line.

Talks to the same AmiBridge.rexx agent as the VS Code extension (Amiberry
serial port over TCP), so the agent must be running on the Amiga, and the
VS Code extension must not be busy at the same time.

    python3 tools/amibridge.py build ami-voxelengine.ab3
    python3 tools/amibridge.py run ami-voxelengine.ab3 --args "100 build/shot.iff"
    python3 tools/amibridge.py iff2png build/shot.iff shot.png [--scale 3]

The run arguments above make ami-voxelengine quit after 100 frames and save a
screenshot, which iff2png turns into a PNG (to check the picture without
looking at the emulator).
"""
import argparse, os, re, socket, struct, sys, time

HOST, PORT = '127.0.0.1', 1234
COMPILER = 'DH0:AmiBlitz3.14/AmiBlitz3'
# host folder -> Amiga volume (see the filesystem2 lines in the .uae config)
MOUNTS = {'/home/amikit/Amiberry/HardDrives/Source': 'DH1:'}


def amiga_path(p):
    p = os.path.abspath(p)
    for host, vol in MOUNTS.items():
        if p == host or p.startswith(host + '/'):
            rel = os.path.relpath(p, host)
            return vol if rel == '.' else vol + rel
    sys.exit(f'{p} is not on a mounted Amiga drive (MOUNTS in {__file__})')


class Agent:
    def __init__(self):
        try:
            self.sock = socket.create_connection((HOST, PORT), timeout=5)
        except OSError as e:
            sys.exit(f'cannot reach the agent at {HOST}:{PORT}: {e}')
        self.buf, self.id = '', 0

    def request(self, verb, args, timeout):
        self.id += 1
        rid = str(self.id)
        # ARexx reads SER: in 204 byte blocks: pad with empty lines
        self.sock.sendall(('AB!' + '\t'.join([rid, verb] + args) + '\n' + '\n' * 204).encode('latin1'))
        out, end = [], time.time() + timeout
        self.sock.settimeout(1)
        while time.time() < end:
            try:
                data = self.sock.recv(4096)
            except socket.timeout:
                continue
            if not data:
                sys.exit('connection closed')
            self.buf += data.decode('latin1')
            *lines, self.buf = re.split(r'\r\n|\r|\n', self.buf)
            for line in lines:
                p = line.find('AB!')
                if p < 0:
                    continue
                f = line[p + 3:].split('\t')
                if f[0] != rid:
                    continue
                if f[1] == 'OUT':
                    out.append('\t'.join(f[2:]))
                elif f[1] in ('END', 'PONG'):
                    return '\t'.join(f[2:]), out
                elif f[1] == 'ERR':
                    sys.exit('agent error: ' + '\t'.join(f[2:]))
        sys.exit(f'no answer after {timeout}s')


def build(agent, src):
    src = os.path.abspath(src)
    exe = os.path.join(os.path.dirname(src), 'build', os.path.basename(src)[:-4])
    os.makedirs(os.path.dirname(exe), exist_ok=True)
    t0 = time.time()
    _, out = agent.request('EXEC', [COMPILER, f'-s "{amiga_path(src)}" -e "{amiga_path(exe)}"',
                                    os.path.dirname(COMPILER), '65536'], 180)
    print('\n'.join(l for l in (re.sub(r'\x1b\[[0-9;]*m', '', l) for l in out) if not l.startswith('Linking')))
    ok = os.path.exists(exe) and os.path.getmtime(exe) >= t0 - 2
    print('BUILD', 'OK' if ok else 'FAILED')
    return exe if ok else None


def load_iff(path):
    """Decode an uncompressed IFF ILBM: returns width, height, pixel indices, palette."""
    d = open(path, 'rb').read()
    if d[:4] != b'FORM' or d[8:12] != b'ILBM':
        sys.exit('not an IFF ILBM')
    p, pal = 12, []
    while p < len(d):
        cid, ln = d[p:p + 4], struct.unpack('>I', d[p + 4:p + 8])[0]
        c = d[p + 8:p + 8 + ln]
        if cid == b'BMHD':
            w, h, _, _, depth, _, comp = struct.unpack('>HHhhBBB', c[:11])
        elif cid == b'CMAP':
            pal = list(c)
        elif cid == b'BODY':
            body = c
        p += 8 + ln + (ln & 1)
    if comp:
        sys.exit('compressed IFF not supported')
    bpr = ((w + 15) // 16) * 2
    idx = bytearray(w * h)
    for y in range(h):
        for pl in range(depth):
            row = body[(y * depth + pl) * bpr:(y * depth + pl + 1) * bpr]
            for x in range(w):
                if row[x >> 3] & (0x80 >> (x & 7)):
                    idx[y * w + x] |= 1 << pl
    return w, h, idx, pal


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('command', choices=['build', 'run', 'iff2png', 'ping'])
    ap.add_argument('files', nargs='*')
    ap.add_argument('--args', default='', help='program arguments (run)')
    ap.add_argument('--timeout', type=int, default=120, help='seconds to wait for the program (run)')
    ap.add_argument('--scale', type=int, default=1, help='enlarge the PNG (iff2png)')
    a = ap.parse_args()

    if a.command == 'iff2png':
        from PIL import Image
        w, h, idx, pal = load_iff(a.files[0])
        im = Image.frombytes('P', (w, h), bytes(idx))
        im.putpalette(pal)
        im = im.convert('RGB')
        if a.scale > 1:
            im = im.resize((w * a.scale, h * a.scale), Image.NEAREST)
        im.save(a.files[1])
        return

    agent = Agent()
    if a.command == 'ping':
        print('agent version', agent.request('PING', [], 5)[0])
        return
    exe = build(agent, a.files[0])
    if a.command == 'run' and exe:
        rc, out = agent.request('EXEC', [amiga_path(exe), a.args, amiga_path(os.path.dirname(os.path.abspath(a.files[0]))),
                                         '16384'], a.timeout)
        print('\n'.join(out))
        print('RUN rc =', rc)


if __name__ == '__main__':
    main()
