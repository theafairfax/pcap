import unittest
import numpy as np
from neuron_compare.measurements import analyze_events

class AHPDurationTests(unittest.TestCase):
    def waveform(self, final=-50.):
        t = np.arange(0., .1, .0001)
        v = np.interp(t*1000, [0,18,19,20,21,25,45,56,65,100],
                      [-65,-65,-60,30,-65,-70,-75,-80,final,final])
        return t,v

    def test_trough_between_old_and_new_cutoffs(self):
        t,v = self.waveform()
        old = analyze_events(t,v,0.,.09,ahp_trough_window_ms=30.)[0]
        new = analyze_events(t,v,0.,.09)[0]
        self.assertTrue(np.isnan(old['AHP Location (ms)']))
        self.assertAlmostEqual(new['AHP Location (ms)'],56.)
        self.assertGreater(new['AHP Return (ms)'],56.)
        self.assertAlmostEqual(new['AHP duration (ms)'],new['AHP Return (ms)']-new['AHP Onset (ms)'])
        self.assertAlmostEqual(np.interp(new['AHP Return (ms)'],t*1000,v),(new['Threshold Vm (mV)']+new['AHP trough Vm (mV)'])/2)

    def test_partial_recovery_resolves(self):
        t,v = self.waveform(-68.)
        r = analyze_events(t,v,0.,.09)[0]
        self.assertTrue(np.isfinite(r['AHP duration (ms)']))
        self.assertLess(v[-1], r['Threshold Vm (mV)'])
        self.assertAlmostEqual(np.interp(r['AHP Return (ms)'],t*1000,v), (r['Threshold Vm (mV)']+r['AHP trough Vm (mV)'])/2)

    def test_unresolved_and_injection_boundary(self):
        t,v = self.waveform(-79.)
        r = analyze_events(t,v,0.,.09)[0]
        self.assertTrue(np.isfinite(r['AHP Location (ms)']))
        self.assertTrue(np.isnan(r['AHP duration (ms)']))
        t,v = self.waveform()
        r = analyze_events(t,v,0.,.058,ahp_post_injection=True)[0]
        self.assertTrue(np.isnan(r['AHP duration (ms)']))

    def test_quarter_only_and_ordering(self):
        t,v = self.waveform(-73.)
        r = analyze_events(t,v,0.,.09)[0]
        self.assertTrue(np.isfinite(r['AHP duration (25%) (ms)']))
        self.assertTrue(np.isnan(r['AHP duration (ms)']))
        target = r['AHP trough Vm (mV)'] + .25*(r['Threshold Vm (mV)']-r['AHP trough Vm (mV)'])
        self.assertAlmostEqual(np.interp(r['AHP Return 25% (ms)'],t*1000,v), target)
        t,v = self.waveform()
        r = analyze_events(t,v,0.,.09)[0]
        self.assertLessEqual(r['AHP duration (25%) (ms)'], r['AHP duration (ms)'])
