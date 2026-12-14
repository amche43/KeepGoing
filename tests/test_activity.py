import sys
from pathlib import Path
_REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_REPO))
import unittest,time,csv,io,tempfile
from unittest.mock import patch
from urllib.error import HTTPError
import kg_activity as a

class ActivityTests(unittest.TestCase):
    def test_quiet(self):
        for start,end,cases in [('22:00','08:00',[(22,True),(0,True),(8,False),(21,False)]),('09:00','12:00',[(8,False),(9,True),(12,False)])]:
            options=a.validate(dict(a.DEFAULTS,quiet=True,start=start,end=end))
            for h,expected in cases:
                self.assertEqual(a.quiet(options,time.struct_time((2026,1,1,h,0,0,0,1,0))),expected)
    def test_invalid(self):
        for opts in [dict(start='24:00'),dict(end='08:65'),dict(retain=True),dict(quiet=True,start='08:00'),dict(path='unknown')]:
            with self.assertRaises(ValueError):a.validate(dict(a.DEFAULTS,**opts))
    def test_summary(self):
        data=[['12-11 08:10','read-only','2','达到轮数上限'],['today','标准','3','检测到结束标记','start',123,0],['today','紧急停止','—','stop'],['today','标准','1','运行失败']]
        self.assertIn('任务 3    标记完成 1    异常 1    共 6 轮    累计用时 00:02:03',a.summary(a.search(data)))
        self.assertEqual(len(a.search(data,'READ','达到上限')),1)
        self.assertEqual(len(a.search(data,'标准','人工处理')),0)
        self.assertEqual(a.classify('队列结束 · 末步已回复'),'队列结束')
    def test_csv(self):
        with tempfile.TemporaryDirectory() as t:
            f=Path(t)/'test.csv'
            rows=a.search([['time','测试','2','=value,1','start',10,1,'secret']])
            a.export(f,rows)
            with f.open(encoding='utf-8-sig',newline='') as fd:
                header,row=list(csv.reader(fd))
            self.assertEqual(tuple(header),a.HEADERS)
            self.assertNotIn('secret',row)
            self.assertEqual(row[3],"'=value,1")
    def test_updates(self):
        for value,expected in [(b'{"tag_name":"v1.9.0"}','未发现'),(b'{"tag_name":"v2.0"}','发现较新'),(b'{}','无法获取')]:
            with patch.object(a,'urlopen',return_value=io.BytesIO(value)):
                self.assertIn(expected,a.check_release())
        with patch.object(a,'urlopen',side_effect=HTTPError('',404,'',{},None)):
            self.assertIn('未找到',a.check_release())

if __name__=='__main__':unittest.main()
