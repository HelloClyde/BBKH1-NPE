"""Run the H1 millisecond adapter with 40/80-Hz ticks and RTC edges in MIPS."""
import hashlib,json,struct
from input_regression import InputMachine,ROOT

def main():
    m=InputMachine(ROOT/'dist/H1NPE.bda',ROOT/'build/release/H1NPE.map')
    rtc=1791199800
    def now(tick,second):
        m.now=tick;m.word(0xb0003004,second)
        return m.call('h1_npe_raw_ms')[0]
    m.call('h1_npe_reset');start=now(400,rtc)
    assert (now(404,rtc)-start)&0xffffffff==100
    a=now(440,rtc+1);b=now(480,rtc+2)
    assert b-a==1000
    # Two observed RTC edges calibrate an 80-Hz environment, preserving
    # accumulated time rather than dividing the entire counter again.
    m.call('h1_npe_clock_reset');a=now(800,rtc)
    b=now(880,rtc+1);c=now(960,rtc+2);d=now(1000,rtc+2)
    assert a<=b<=c<d and d-c==500
    e=now(1040,rtc-1000)
    assert e-d==500,'Editing the wall clock changed elapsed game time'
    m.call('h1_npe_clock_reset');a=now(0xffffffff,rtc)
    b=now(1,rtc)
    assert (b-a)&0xffffffff==50,'Raw tick wrap broke elapsed time'
    report=dict(ok=True,bda_sha256=hashlib.sha256((ROOT/'dist/H1NPE.bda').read_bytes()).hexdigest(),
        hardware_tested=False,assertions=['physical 40-Hz default is 100ms per four ticks',
        '80-Hz RTC calibration keeps time monotonic', 'wall-clock edits do not jump game time',
        '32-bit raw counter wrap preserves elapsed milliseconds'])
    (ROOT/'build/verification/clock-regression.json').write_bytes((json.dumps(report,indent=2)+'\n').encode())
    print(json.dumps(report,indent=2))

if __name__=='__main__':main()
