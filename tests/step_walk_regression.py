"""Compare actual per-step MIPS gameplay against the unchanged world service.

Private game required; uses the --test-new-game build to set a legal map start.
Tests rendered poses and the complete NpeWorld, not a replacement game model.
"""
import argparse,hashlib,json,re,struct
from pathlib import Path
from unicorn import UC_HOOK_CODE
from unicorn.mips_const import UC_MIPS_REG_A0,UC_MIPS_REG_A1,UC_MIPS_REG_A2,UC_MIPS_REG_A3,UC_MIPS_REG_SP
from mips_smoke import NpeMachine,ROOT
from render_regression import RenderMachine
from walk_timing_regression import elf_symbols

def symbol_size(path,target):
    data=path.read_bytes();offset=struct.unpack_from('<I',data,32)[0]
    size,count=struct.unpack_from('<HH',data,46)
    sections=[struct.unpack_from('<10I',data,offset+i*size) for i in range(count)]
    for section in sections:
        if section[1]!=2:continue
        strings=sections[section[6]];names=data[strings[4]:strings[4]+strings[5]]
        for start in range(section[4],section[4]+section[5],section[9]):
            name,_,length,_,_,_=struct.unpack_from('<IIIBBH',data,start)
            if names[name:names.find(b'\0',name)].decode()==target:return length
    raise AssertionError('Missing world ABI symbol')

class StepMachine(NpeMachine):
    call=RenderMachine.call
    def __init__(self,game):
        self.bda=ROOT/'dist/H1NPE-test-new-game.bda';self.elf=ROOT/'build/test-new-game/H1NPE.elf'
        path='A:\\NPE\\Game.npe';files={path:game.read_bytes()}
        for name in ('gbk12-native.bin','gbk16-native.bin'):
            files['A:\\NPE\\assets\\'+name]=(ROOT/'third_party/noah-npe-engine/npe-sdl/assets'/name).read_bytes()
        super().__init__(self.bda,files,path)
        self.symbols=elf_symbols(self.elf);self.video_address=0x82000000
        self.expected_pixels=None;self.lcd_stores=0;self.phase=0;self.paused=False
        self.uc.hook_add(UC_HOOK_CODE,self.stop_on_step,begin=self.symbols['game_world_step_display'],end=self.symbols['game_world_step_display'])
    def event(self,code,key,*args):
        event=(-1,-1)
        if self.blits>=2:
            if self.phase==0:self.phase=1;event=(9,35)
            elif self.phase==2:event=(9,24);self.phase=3
        self.word(code,event[0]);self.word(key,event[1]);return 0
    def stop_on_step(self,uc,address,size,data):
        if self.paused:return
        self.args=[uc.reg_read(r) for r in (UC_MIPS_REG_A0,UC_MIPS_REG_A1,UC_MIPS_REG_A2,UC_MIPS_REG_A3)]
        self.args+=list(struct.unpack('<2I',self.read(uc.reg_read(UC_MIPS_REG_SP)+16,8)))
        self.paused=True;uc.emu_stop()

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--game',type=Path,required=True)
    args=parser.parse_args();m=StepMachine(args.game)
    m.uc.emu_start(0x83c00020,0,timeout=90_000_000,count=400_000_000)
    assert m.paused,'Did not reach actual gameplay movement'
    file,world,_,renderer,texture,font=m.args
    size=symbol_size(m.elf,'world_map_frame_state');initial=m.read(world,size)
    prefs=struct.unpack('<I',m.read(m.symbols['h1_npe_preferences'],4))[0]
    m.word(prefs+84,1)
    pixels=0x82b20000;oracle=0x82b30000;clone=0x82b50000;cases=[]
    for direction in (1,1,1):
        before=m.read(world,size)
        expected,_=m.call('npe_world_step_with_display',file,world,direction,0,0,0)
        expected_state=m.read(world,size)
        m.write(world,before)
        actual,_=m.call('h1_npe_step_world',file,world,direction,pixels)
        actual_state=m.read(world,size)
        assert actual==expected and actual_state==expected_state,('World service mismatch',direction,actual,expected)
        old_map,old_x,old_y=struct.unpack_from('<3I',before,1780)
        new_map,new_x,new_y=struct.unpack_from('<3I',actual_state,1780)
        pose=m.call('h1_npe_world_pose',world,1)[0]
        m.write(clone,actual_state)
        assert m.call('h1_npe_world_pose',clone,1)[0]==pose,'Copied/periodic state lost the held pose'
        m.word(prefs+84,0)
        m.call('npe_render_world_frame',file,world,pose,oracle)
        m.word(prefs+84,1)
        m.call('npe_render_world',file,world,pixels)
        assert m.read(pixels,28800)==m.read(oracle,28800),'Held pose differs from native indexed glyphs'
        cases.append(dict(direction=direction,result=actual,before=[old_map,old_x,old_y],after=[new_map,new_x,new_y],pose=pose))
    assert [c['pose'] for c in cases[:2]]==[0,2] and cases[2]['before']==cases[2]['after']
    assert cases[2]['pose']==cases[1]['pose'],'Non-moving trigger advanced the feet'
    # A real wall: compare all state, and require no pose advancement.
    m.write(world,initial);m.call('h1_npe_movement_reset')
    m.word(prefs+84,1)
    wall_found=False
    wall_route=[]
    for _ in range(32):
        before=m.read(world,size);old_pose=m.call('h1_npe_world_pose',world,1)[0]
        expected,_=m.call('npe_world_step_with_display',file,world,2,0,0,0)
        expected_state=m.read(world,size);m.write(world,before)
        actual,_=m.call('h1_npe_step_world',file,world,2,pixels)
        assert actual==expected and m.read(world,size)==expected_state
        wall_route.append(list(struct.unpack_from('<3I',expected_state,1780)))
        if struct.unpack_from('<3I',expected_state,1780)==struct.unpack_from('<3I',before,1780):
            assert m.call('h1_npe_world_pose',world,1)[0]==old_pose
            wall_found=True;break
    assert wall_found,('Test route did not reach a real wall',wall_route)
    # Isolated state comparisons rewind NpeWorld, not the sound/resource
    # owner. Check complete app cleanup in a fresh uninterrupted run instead.
    fresh=NpeMachine(m.bda,m.files,m.rom_path)
    seconds=fresh.run()
    report=dict(ok=True,kind='Actual MIPS per-step game path with private Tianjiang resource',
        test_bda_sha256=hashlib.sha256(m.bda.read_bytes()).hexdigest(),hardware_tested=False,
        cases=cases,world_bytes_compared=size,cleanup_seconds=round(seconds,2),
        assertions=['full world equals upstream service for each step', 'poses 0/2 alternate after actual tile movement',
            'non-moving trigger and wall do not advance feet', 'copied states retain pose',
            'indexed pixels match original actor frames', 'fresh native shutdown frees all files/heap/PCM'])
    (ROOT/'build/verification/step-walk-regression.json').write_bytes((json.dumps(report,indent=2)+'\n').encode())
    print(json.dumps(report,indent=2))

if __name__=='__main__':main()
