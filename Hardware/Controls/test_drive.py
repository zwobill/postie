"""Offline logic checks. Run with python3 Controls/test_drive.py -v."""
import contextlib
import io
import unittest
from unittest.mock import patch
import drive

class Motor:
    def __init__(self):
        self.history=[]
        self.value=0
    def duty(self,v):
        self.value=v
        self.history.append(v)
    def disable(self):
        self.value=0

class Encoder:
    def __init__(self):
        self.value=0
    def count(self):
        return round(self.value)

class Sim:
    def __init__(self):
        self.t=0
        self.active=False
        self.gain=[140.,95.]
        self.motors=[Motor(),Motor()]
        self.encoders=[Encoder(),Encoder()]
        self.crossed=False
        self.stuck_after=10.
        self.cut=10.
        self.deadline=10.
        self.lag=0
    def disable_motors(self):
        for m in self.motors:m.disable()
    def switch_pressed(self):return self.t>=self.cut
    def set_watchdog_control(self,n):assert n==32
    def activate_watchdog(self):self.active=True
    def is_watchdog_active(self):return self.active
    def feed_watchdog(self):self.deadline=self.t+.2048
    def watchdog_timeout_occurred(self):return self.t>self.deadline
    def pause(self,dt):
        self.t+=dt+self.lag
        if self.t>=self.stuck_after:return
        for i,m in enumerate(self.motors):
            self.encoders[1-i if self.crossed else i].value+=m.value*self.gain[i]*dt*1400/60
    def run(self,*words):
        return drive.pulse(self,drive.parse(words),lambda:self.t,self.pause)

CAL='--lifted --motor-signs 1 -1 --encoder-signs 1 -1 --cpr 1400 1400'.split()

class Logic(unittest.TestCase):
    def setUp(self):
        self.s=Sim()
    def tearDown(self):
        self.assertEqual([m.value for m in self.s.motors],[0,0])
    def test_one_channel_at_a_time(self):
        for i,cmd in enumerate(['test-a','test-b']):
            self.s=Sim()
            result=self.s.run(cmd,'--lifted')
            self.assertGreater(result[i],0)
            self.assertEqual(self.s.motors[1-i].history,[])
            self.assertEqual(result[1-i],0)
    def test_reversed_probe_sign_allowed(self):
        self.s.gain[0]=-130
        self.assertLess(self.s.run('test-a','--lifted')[0],0)
    def test_correction(self):
        a,b=self.s.run('forward',*CAL,'--seconds','.45')
        left,right=[sum(map(abs,m.history)) for m in self.s.motors]
        self.assertGreater(right,left)
        self.assertLess(abs(a+b)/max(a,-b),1-95/140)
        for m in self.s.motors:self.assertLessEqual(max(map(abs,m.history)),.24)
    def test_four_directions(self):
        for cmd,sign in [('forward',(1,-1)),('back',(-1,1)),('left',(-1,-1)),('right',(1,1))]:
            self.s=Sim()
            counts=self.s.run(cmd,*CAL)
            self.assertTrue(all(n*d>0 for n,d in zip(counts,sign)))
    def test_stop(self):
        self.s.motors[0].duty(.12)
        self.assertEqual(self.s.run('stop','--lifted'),(0,0))
    def test_missing_counts(self):
        self.s.gain[0]=0
        with self.assertRaisesRegex(RuntimeError,'feedback'):self.s.run('test-a','--lifted')
    def test_lost_counts(self):
        self.s.stuck_after=.085
        with self.assertRaisesRegex(RuntimeError,'feedback'):self.s.run('forward',*CAL)
    def test_crossed(self):
        self.s.crossed=True
        with self.assertRaisesRegex(RuntimeError,'Inactive'):self.s.run('test-a','--lifted')
    def test_wrong_direction(self):
        self.s.gain[1]=-90
        with self.assertRaisesRegex(RuntimeError,'sign'):self.s.run('forward',*CAL)
    def test_button(self):
        self.s.cut=.08
        with self.assertRaises(InterruptedError):self.s.run('test-a','--lifted')
    def test_unarmed_watchdog(self):
        self.s.activate_watchdog=lambda:None
        with self.assertRaises(InterruptedError):self.s.run('test-a','--lifted')
        self.assertFalse(self.s.motors[0].history)
    def test_watchdog_timeout(self):
        self.s.lag=.25
        with self.assertRaises(InterruptedError):self.s.run('forward',*CAL)
    def test_latency(self):
        self.s.lag=.065
        with self.assertRaisesRegex(RuntimeError,'late'):self.s.run('forward',*CAL)
    def test_write_failure(self):
        with patch.object(self.s.motors[1],'duty',side_effect=OSError):
            with self.assertRaises(OSError):self.s.run('forward',*CAL)
    def test_reject(self):
        for cmd in ['test-a --floor','test-b --duty 1','forward --floor','forward --lifted','test-b --seconds nan','forward --cpr nan 0']:
            with contextlib.redirect_stderr(io.StringIO()),self.assertRaises(SystemExit):
                drive.parse(cmd.split())
    def test_power_flag(self):
        with patch.object(drive.subprocess,'check_output',return_value='throttled=0x10000'):
            with self.assertRaises(RuntimeError):drive.power_check()
    def test_no_hardware(self):
        with patch('sys.argv',['drive.py','test-a']),patch.object(drive,'power_check',side_effect=AssertionError),contextlib.redirect_stdout(io.StringIO()) as f:
            drive.main()
            self.assertIn('Dry run',f.getvalue())

if __name__=='__main__':unittest.main()
