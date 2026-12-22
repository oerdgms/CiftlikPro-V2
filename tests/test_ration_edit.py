import unittest
from unittest.mock import patch
import test_multi_farm as mf

class RationEdit(unittest.TestCase):
    setUp=mf.MultiFarmTests.setUp
    request=mf.MultiFarmTests.request

    def test_edit_and_feed_pool(self):
        s=mf.server
        with s.db() as c:
            rid=c.execute('select ration_id from ration_items group by ration_id order by count(*) desc limit 1').fetchone()[0]
            c.execute("update rations set name='500' where id=?",(rid,))
            items='select feed_id,kg_per_head_day from ration_items where ration_id=? order by feed_id'
            before=list(map(tuple,c.execute(items,(rid,))))
            fid,name=c.execute("select id,name from feed_catalog where name like 'CP Yem · 5711%'").fetchone()
        url='/rations?edit='+str(rid)
        self.assertTrue(url in self.request('/rations')[2].decode())
        status,_,data=self.request(url)
        self.assertEqual(status,200)
        self.assertTrue(b'value="500"' in data and b'action="/ration/edit"' in data)
        self.assertEqual(self.request('/ration/edit',dict(ration_id=rid,name='500 A',target_group='Besi',notes='test'))[0],303)
        with s.db() as c:
            self.assertEqual(tuple(c.execute('select name,target_group,notes from rations where id=?',(rid,)).fetchone()),('500 A','Besi','test'))
            self.assertEqual(list(map(tuple,c.execute(items,(rid,)))),before)
        work='/ration-workbench?id='+str(rid)
        with patch.object(s,'ration_summary',wraps=s.ration_summary) as summary:
            html=self.request(work)[2].decode()
            self.assertTrue('data-feed-name=\'CP Yem · 5810' in html and 'data-search="cp yem · 5711' in html)
            self.assertTrue('/feed-edit?id='+str(fid) in html)
            self.assertEqual(summary.call_count,1)
        def solve_grid():
            return self.request('/rations?solve=1')[2].decode().split('id="solve-feed-grid">',1)[1].split('</div>',1)[0]
        grid=solve_grid()
        self.assertEqual(grid.count('CP Yem · '),38)
        self.assertTrue(f'href="/feed-edit?id={fid}"' in grid)
        self.assertFalse(f'name="feed_{fid}"' in grid)
        self.request('/feed/edit',dict(feed_id=fid,name=name,dm_pct=88,label_cp_pct_as_fed=17,label_me_kcal_kg_as_fed=2700,ndf_pct=30,effective_ndf_pct=20,starch_pct=25,ca_pct=1,p_pct=.5))
        self.assertTrue("data-feed-name='"+name+"'" in self.request(work)[2].decode())
        grid=solve_grid()
        self.assertTrue(f'name="feed_{fid}"' in grid)
        self.assertEqual(grid.count(name),1)
        self.request('/ration/item',dict(ration_id=rid,feed_id=fid,kg_per_head_day=1.25))
        with s.db() as c:
            self.assertEqual(dict(c.execute(items,(rid,)).fetchall()).get(fid),1.25)
