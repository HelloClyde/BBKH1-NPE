"""Execute the real scene wait in MIPS; no game/firmware resources needed."""
import hashlib,json,struct
from input_regression import InputMachine,ROOT
from walk_timing_regression import elf_symbols

class OpeningMachine(InputMachine):
    def __init__(self):
        super().__init__(ROOT/'dist/H1NPE.bda',ROOT/'build/release/H1NPE.map')
        self.symbols.update(elf_symbols(ROOT/'build/release/H1NPE.elf'))
        self.advance=False
    def clock(self,*args):
        value=self.now
        if self.advance:self.now+=1
        return value

def check(active,key,expected):
    m=OpeningMachine();m.call('h1_npe_reset');m.call('SDL_Init',0x20)
    m.word(m.symbols['h1_npe_opening_active'],active)
    m.events.extend([(9,key),(10,key)])
    m.advance=True
    result,_=m.call('scene_frame_wait_parameter',20)
    assert result==expected,(active,key,result)
    skipped=struct.unpack('<I',m.read(m.symbols['h1_npe_opening_skipped'],4))[0]
    assert skipped==(expected==2)
    if key==24:
        m.call('SDL_PollEvent',0x81120000)
        assert struct.unpack('<I',m.read(0x81120000,4))[0]==0x100
    assert not m.allocations and not m.handles

def main():
    for key in (39,23,35,1):check(1,key,2) # Enter, Space, Right, Q.
    check(0,39,0)                         # Scripted scenes retain frame-only dismissal.
    check(0,1,0)                          # A letter waits until the original deadline.
    check(1,24,0xffffffff)                 # Escape remains application exit, not skip.
    m=OpeningMachine();m.call('h1_npe_reset');m.call('SDL_Init',0x20)
    m.word(m.symbols['h1_npe_opening_active'],1)
    m.advance=True
    result,_=m.call('scene_frame_wait_parameter',20)
    assert result==0 and m.now>=108, 'An unpressed opening did not retain normal timing'
    report=dict(ok=True,bda_sha256=hashlib.sha256((ROOT/'dist/H1NPE.bda').read_bytes()).hexdigest(),
        hardware_tested=False,assertions=['Enter/Space/direction/letter skip entire opening',
        'scripted scene keys only dismiss current frame', 'scripted letter still waits',
        'Escape stays queued for application exit','no key preserves original timing'])
    (ROOT/'build/verification/opening-regression.json').write_bytes((json.dumps(report,indent=2)+'\n').encode())
    print(json.dumps(report,indent=2))

if __name__=='__main__':main()
