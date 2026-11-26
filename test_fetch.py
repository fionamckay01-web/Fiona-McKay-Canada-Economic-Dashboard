import unittest
import pandas as pd
from fetch_data import yoy,raw_series,select
class Tests(unittest.TestCase):
 def test_yoy_calendar(self):
  x=pd.Series([100,110],index=pd.to_datetime(['2014-01-01','2015-01-01'])); y,p=yoy(x); self.assertAlmostEqual(y.iloc[-1],10); self.assertEqual(p.iloc[-1],100)
 def test_missing_month(self):
  x=pd.Series([100,110],index=pd.to_datetime(['2014-02-01','2015-01-01'])); self.assertTrue(pd.isna(yoy(x)[0].iloc[-1]))
 def test_units(self):
  d=pd.DataFrame({'VECTOR':['v1'],'UOM':['Percent'],'SCALAR_FACTOR':['units'],'VALUE':[6.5],'REF_DATE':['2025-01']}); self.assertEqual(raw_series(d,'percent')[0].iloc[0],6.5)
  with self.assertRaises(ValueError): raw_series(d,'dollars')
 def test_ambiguous(self):
  d=pd.DataFrame({'VECTOR':['v1','v2']});
  with self.assertRaises(ValueError): raw_series(d,'percent')
 def test_select(self):
  d=pd.DataFrame({'GEO':['Canada','Ontario']}); self.assertEqual(len(select(d,{'GEO':'canada'})),1)
if __name__=='__main__': unittest.main()
