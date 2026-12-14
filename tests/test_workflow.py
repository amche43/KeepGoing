import sys
from pathlib import Path
_REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_REPO))
import unittest
from kg_workflow import decide, remaining, PASS, FAIL

class WorkflowTests(unittest.TestCase):
    def test_all_budgets(self):
        for n in range(6):
            for i in range(n+1):
                self.assertEqual(decide('evidence\n'+PASS,i,n),'pass')
                self.assertEqual(decide(FAIL,i,n),'repair' if i<n else 'exhausted')
                self.assertEqual(remaining(n,i),n-i)
            self.assertIsNone(remaining(n,n+1))
    def test_ambiguous(self):
        for s in ['',PASS+' details',FAIL+'\n'+PASS,PASS+'\n'+PASS,chr(96)*3+'\n'+PASS]:
            self.assertEqual(decide(s,0,2),'unknown')
    def test_linear(self):
        self.assertEqual(decide(FAIL,0,None),'linear')
        self.assertIsNone(remaining(None,0))
    def test_invalid_step(self):
        with self.assertRaises(ValueError):decide(PASS,3,2)

if __name__=='__main__':unittest.main()

