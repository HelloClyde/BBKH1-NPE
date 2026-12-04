"""Execute H1 settings, variable textures and upstream input gates in MIPS.

Only the native firmware services are mocked. No game resources are needed.
"""
import hashlib
import json
import struct
from input_regression import InputMachine, ROOT, pair
from walk_timing_regression import elf_symbols

POINTER, VALUE, EVENT, SOURCE = 0x81120000, 0x81121000, 0x81122000, 0x81200000


class PreferencesMachine(InputMachine):
    def __init__(self):
        super().__init__(ROOT/'dist/H1NPE.bda', ROOT/'build/release/H1NPE.map')
        self.symbols.update(elf_symbols(ROOT/'build/release/H1NPE.elf'))
        self.short_write = False

    def fwrite(self, data, size, count, handle, *args):
        if self.short_write:
            return 0
        return super().fwrite(data, size, count, handle, *args)

    def prefs(self):
        address = struct.unpack('<I', self.read(self.symbols['h1_npe_preferences'], 4))[0]
        assert address
        return self.read(address, 96)

    def begin(self, path):
        self.profile(path)
        self.call('h1_npe_load_preferences')

    def commit(self, **changes):
        data = bytearray(self.prefs())
        offsets = dict(rows=64, cols=68, muted=72, volume=76, speed=80, mode=84, delay=88, interval=92)
        for key, value in changes.items():
            struct.pack_into('<I', data, offsets[key], value)
        self.write(VALUE, bytes(data))
        return self.call('h1_npe_commit_preferences', VALUE)[0]

    def host(self, key, mode=1, logical=False):
        self.word(POINTER, mode)
        self.word(self.symbols['h1_npe_mode'], POINTER)
        self.write(EVENT, struct.pack('<IBB2xiH2xi', 0x300, 1, 0, key, 0x8000 if logical else 0, 0))
        result, _ = self.call('game_host_event', EVENT)
        return result, struct.unpack('<i', self.read(EVENT+8, 4))[0]


def settings_roundtrip(m):
    game = 'A:\\游戏\\天降风云.npe'
    other = 'A:\\游戏\\其他.npe'
    m.begin(game)
    original = m.prefs()
    assert struct.unpack_from('<5I', original, 64) == (0, 0, 0, 100, 100)
    assert struct.unpack_from('<3I', original, 84) == (0,100,50)
    assert m.commit(rows=14, cols=25, speed=150, volume=70) == 0
    first = m.prefs()
    bank0 = m.files[game+'.h1cfg0']
    assert len(bank0) == 112 and bank0[:8] == b'HFC1\x02\0\0\0'
    m.begin(game)
    assert m.prefs() == first
    assert m.commit(rows=9, cols=22, speed=200) == 0
    second = m.prefs()
    assert m.files[game+'.h1cfg0'] == bank0
    m.begin(game)
    assert m.prefs() == second
    # Newer corrupt bank falls back to the older verified bank.
    bad=m.files[game+'.h1cfg1']
    m.files[game+'.h1cfg1'] = bad[:-1]+bytes([bad[-1]^128])
    m.begin(game)
    assert m.prefs() == first
    m.reject_write = True
    assert m.commit(speed=200) == 0xffffffff
    assert m.prefs() == first and m.files[game+'.h1cfg0'] == bank0
    m.reject_write = False
    m.short_write = True
    assert m.commit(speed=200) == 0xffffffff
    assert m.prefs() == first
    m.short_write = False
    m.begin(game)
    assert m.prefs() == first
    for changes in [dict(rows=6, cols=25), dict(rows=14, cols=61), dict(speed=175), dict(volume=101),
                    dict(mode=2),dict(delay=401),dict(interval=19),dict(interval=201)]:
        assert m.commit(**changes) == 0xffffffff
        assert m.prefs() == first
    m.begin(other)
    assert m.prefs() == original, 'Different games shared host preferences'
    m.begin(game)
    assert m.prefs() == first
    # Bind physical A to Confirm; virtual controls still denote logical keys.
    m.write(VALUE, first)
    m.call('h1_npe_bind_preference', VALUE, 4, ord('a'))
    assert m.call('h1_npe_commit_preferences', VALUE)[0] == 0
    assert m.host(ord('a')) == (1, 13)
    assert m.host(13) == (1, 0)
    assert m.host(13, logical=True) == (1, 13)
    assert m.host(ord('a'), mode=8) == (1, ord('a')), 'Quiz answers were remapped'
    assert m.host(13, mode=8, logical=True) == (1, 13), 'Quiz confirmation lost Enter'
    m.begin(game)
    assert struct.unpack_from('<i', m.prefs(), 16)[0] == ord('a')
    # An actual v0.2.0 record keeps its first 84 bytes and gains defaults.
    legacy=struct.pack('<3I',0x31434648,1,10)+first[:84]
    checksum=2166136261
    for byte in legacy:checksum=((checksum^byte)*16777619)&0xffffffff
    m.files[other+'.h1cfg0']=legacy+struct.pack('<I',checksum)
    m.begin(other)
    assert m.prefs()[:84]==first[:84]
    assert struct.unpack_from('<3I',m.prefs(),84)==(0,100,50)
    assert m.commit(mode=1,delay=0,interval=20,speed=400)==0
    m.begin(other)
    assert struct.unpack_from('<4I',m.prefs(),80)==(400,1,0,20)


def input_fence(m):
    m.call('h1_npe_reset')
    m.call('SDL_Init', 0x20)
    # Establish an actual held physical Confirm and begin the upstream fence.
    down = m.send((9, 39))
    assert down[0][1] == 13
    m.call('game_input_begin')
    def gate(kind, key, repeat=0):
        m.write(EVENT, struct.pack('<IBB2xiH2xi', kind, kind==0x300, repeat, key, 0, 0))
        return m.call('game_input_gate_event', EVENT)[0]
    assert gate(0x300, 13, 1) == 0
    # Set the legal post-animation precondition; the actual gate must still
    # reject the held control until its release, then accept a fresh press.
    m.word(m.symbols['game_input_busy'], 0)
    assert gate(0x300, 13, 1) == 0
    gate(0x301, 13)
    assert gate(0x300, 13) == 1
    m.word(m.symbols['game_input_busy'], 1)
    m.write(EVENT, struct.pack('<I', 0x100)+bytes(20))
    assert m.call('game_input_gate_event', EVENT)[0] == 1
    assert struct.unpack('<I', m.read(m.symbols['game_input_quit_pending'], 4))[0] == 1
    m.send((10,39))
    m.call('h1_npe_reset')

    window,_=m.call('SDL_CreateWindow',0,0,0,240,120,0)
    m.send((9,39))
    assert gate(0x300,13) == 0  # The legal busy-animation precondition remains set.
    m.word(m.symbols['game_input_busy'],0)
    m.send((9,31),(10,31))  # Open the native pause menu.
    m.send((10,39))         # Release the gameplay key while paused.
    scan=m.call('SDL_GetScancodeFromKey',13)[0]
    assert m.read(m.symbols['game_input_keys']+scan,1)==b'\0', 'Paused release left a stale upstream hold'
    m.send((9,41),(10,41))
    m.call('SDL_DestroyWindow',window)
    m.call('h1_npe_reset')


def variable_textures(m):
    m.begin('A:\\NPE\\view.npe')
    window, _ = m.call('SDL_CreateWindow', 0, 0, 0, 240, 120, 0)
    renderer, _ = m.call('SDL_CreateRenderer', window, 0, 0)
    # Independent nearest-neighbour oracle for H1's 480x240 game area.
    for width, height in [(240, 120), (400, 232), (480, 232), (960, 648)]:
        texture, _ = m.call('SDL_CreateTexture', renderer, 0, 0, width, height)
        assert texture
        pixels = [0x224466 if (x//8+y//8)%2 else 0x668822 for y in range(height) for x in range(width)]
        m.write(SOURCE, struct.pack('<%dI' % len(pixels), *pixels))
        assert m.call('SDL_UpdateTexture', texture, 0, SOURCE, width*4)[0] == 0
        m.call('SDL_RenderCopy', renderer, texture, 0, 0)
        w, h = width*2, height*2
        if w > 480: w, h = 480, height*480//width
        if h > 240: w, h = width*240//height, 240
        ox, oy = (480-w)//2, (240-h)//2
        expected = [0x10202a]*(480*240)
        for y in range(h):
            for x in range(w):
                expected[(oy+y)*480+ox+x] = pixels[(y*height//h)*width+x*width//w]
        m.call('SDL_RenderPresent', renderer)
        assert m.read(m.video_address, 480*240*4) == struct.pack('<115200I', *expected), (width,height)
        # Every LCD store on an identical redraw must be absent.
        actual = m.read(m.video_address, 480*272*4)
        _, stores = m.call('SDL_RenderPresent', renderer, expected=actual)
        assert stores == 0
        m.call('SDL_DestroyTexture', texture)
    assert m.call('SDL_CreateTexture', renderer, 0, 0, 961, 648)[0] == 0
    assert m.call('SDL_CreateTexture', renderer, 0, 0, 960, 649)[0] == 0
    # Exercise real touch UI, save/cancel and keyboard capture.
    m.tap(450,256);m.tap(380,256);m.tap(100,52)  # More -> Map.
    m.tap(100,52)  # Enable 14x25.
    m.tap(100,77);m.tap(400,256)  # Select rows, +1.
    m.tap(100,127)  # Save.
    assert struct.unpack_from('<2I',m.prefs(),64) == (15,25)
    m.tap(100,77);m.tap(100,102);m.tap(100,152)  # Speed -> 200 -> Save.
    assert struct.unpack_from('<I',m.prefs(),80)[0] == 200
    before = m.prefs()
    m.tap(100,52);m.tap(100,52);m.send((9,41),(10,41)) # Map draft -> Cancel.
    assert m.prefs() == before
    m.tap(100,102);m.tap(100,52);m.send((9,2),(10,2))  # Bind Up -> W.
    m.tap(100,202)  # Save.
    assert struct.unpack_from('<i',m.prefs(),0)[0] == ord('w')
    m.tap(100,127)  # More -> Operation/animation.
    m.tap(100,52)   # One frame per step.
    m.tap(100,77);m.tap(60,256)  # Initial repeat: 100 -> 80 ms.
    m.tap(100,102);m.tap(60,256) # Interval: 50 -> 40 ms.
    m.tap(100,127)  # Save and return.
    assert struct.unpack_from('<3I',m.prefs(),84)==(1,80,40)
    m.send((9,41),(10,41));m.send((9,41),(10,41))
    assert m.send((9,2))[0][1] == ord('w')
    m.now += 32
    assert m.drain() == [(0x300,ord('w'),1,1,0)], 'Rebound direction did not repeat'
    m.send((10,2))
    m.call('SDL_DestroyRenderer',renderer);m.call('SDL_DestroyWindow',window)
    assert not m.handles and not m.allocations


def main():
    machine = PreferencesMachine()
    settings_roundtrip(machine)
    input_fence(machine)
    variable_textures(machine)
    # Upstream now appends /assets to a trailing-separator SDL base path.
    # Collapse duplicate separators without treating GBK 0x5c as a slash.
    char=bytes([0x81,0x5c]).decode('gbk')
    target='A:\\'+char+'\\NPE\\asset.bin'
    machine.files[target]=b'ok'
    machine.write(VALUE,('A:/'+char+'//NPE///asset.bin').encode('gbk')+b'\0')
    machine.write(EVENT,b'rb\0')
    handle,_=machine.call('fopen',VALUE,EVENT)
    assert handle
    machine.call('fclose',handle)
    report = dict(ok=True, bda_sha256=hashlib.sha256((ROOT/'dist/H1NPE.bda').read_bytes()).hexdigest(),
        kind='Actual MIPS H1 preferences, renderer, menus and upstream input gate', hardware_tested=False,
        assertions=['per-game dual-bank save/reload', 'corrupt newest bank falls back',
            'rejected and short writes retain active and prior settings', 'bounds validation',
            'physical remap and logical touch isolation', 'quiz literal input and Enter',
            'animation fence requires release; quit retained', '240x120 to 960x648 textures',
            'release during native pause clears upstream held state',
            'independent H1 fit/nearest-pixel oracle', 'identical redraw has no LCD writes',
            'touch viewport adjustment/save/cancel', '200% speed UI', 'physical key capture and save',
            'rebound direction hold/repeat', 'duplicate separators and GBK 0x5c paths',
            'v0.2.0 bank migration', '400% and per-step/repeat UI save/reload',
            'window/texture/file cleanup'])
    out=ROOT/'build/verification/preferences-regression.json'
    out.parent.mkdir(exist_ok=True,parents=True)
    out.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(report,indent=2))


if __name__=='__main__':main()
