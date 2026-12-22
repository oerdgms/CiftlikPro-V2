import unittest
import test_multi_farm as mf

class Catalog(unittest.TestCase):
    setUp=mf.MultiFarmTests.setUp
    request=mf.MultiFarmTests.request

    def test_search_edit_restart(self):
        s=mf.server
        with s.db() as c:
            rows=c.execute("select id,name from feed_catalog where name like 'CP Yem · %'").fetchall()
            self.assertEqual(len(rows),38)
            fid=next(r[0] for r in rows if '5820' in r[1])
        for query in ('cp','5820'):
            status,_,data=self.request('/feeds?q='+query)
            self.assertEqual(status,200)
            self.assertNotIn(b'cpProducts',data)
            self.assertIn('Analiz gerekli',data.decode())
            self.assertIn('38 yemden' if query=='cp' else 'Premium Besi Yemi',data.decode())
        self.assertIn(b'cpyem.com.tr',self.request('/feed-edit?id='+str(fid))[2])
        self.request('/feed/edit',dict(feed_id=fid,name='CP Yem · Deneme',dm_pct=90,
            label_cp_pct_as_fed=18,label_me_kcal_kg_as_fed=2700,ndf_pct=30,effective_ndf_pct=20,starch_pct=25,ca_pct=1,p_pct=.5))
        s.init_db()
        with s.db() as c:
            self.assertEqual(tuple(c.execute('select active,cp_pct,me_mcal_kg from feed_catalog where id=?',(fid,)).fetchone()),(1,20,3))
            self.assertEqual(c.execute("select count(*) from feed_catalog where name like 'CP Yem · %'").fetchone()[0],38)

    def test_labels_upgrade(self):
        s=mf.server
        with s.db() as c:
            c.execute("delete from settings where setting_key='cp_labels_115'")
            c.execute("delete from feed_catalog where name like 'CP Yem · 5810%'")
            c.execute("update feed_catalog set source='CP Yem',label_cp_pct_as_fed=0,label_crude_fiber_pct_as_fed=0,label_ash_pct_as_fed=0,label_fat_pct_as_fed=0,label_sodium_pct_as_fed=0 where name like 'CP Yem · 5711%'")
        s.init_db()
        for code,values in [('5711',(9.6,7.8,2.65,.36))]:
            with s.db() as c:
                row,=c.execute('select active,label_cp_pct_as_fed,label_crude_fiber_pct_as_fed,label_ash_pct_as_fed,label_fat_pct_as_fed,label_sodium_pct_as_fed from feed_catalog where name like ?',('CP Yem · '+code+'%',)).fetchall()
                self.assertEqual(tuple(row),(2,17,*values))
            self.assertIn('Etiket: HP %17',self.request('/feeds?q='+code)[2].decode())

        with s.db() as c:
            row,=c.execute("select * from feed_catalog where name like 'CP Yem · 5810%'").fetchall()
            self.assertEqual((row['active'],row['dm_pct'],row['me_mcal_kg']),(1,88.03,3.05))
            self.assertAlmostEqual(s._solver_nutrient(row,'ndf_pct')*s._solver_nutrient(row,'effective_ndf_pct')/100,7.19328)
            self.assertIn('tahmini',row['source'])
            fid=row['id']
            c.execute('update feed_catalog set effective_ndf_pct=18 where id=?',(fid,))
        s.init_db()
        with s.db() as c:
            self.assertEqual(c.execute('select effective_ndf_pct from feed_catalog where id=?',(fid,)).fetchone()[0],18)
