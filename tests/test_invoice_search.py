import json
import unittest
import test_multi_farm as mf

class InvoiceSearch(unittest.TestCase):
    setUp=mf.MultiFarmTests.setUp
    request=mf.MultiFarmTests.request

    def test_pending_feeds_purchase_edit_and_stock(self):
        with mf.server.db() as c:
            ids=[c.execute("select id from feed_catalog where name like ? and active in (1,2)",('CP Yem · '+code+'%',)).fetchone()[0] for code in ('5810','5711')]
            def check_page(url):
                html=self.request(url)[2].decode()
                for term in ['attachInvoiceSearch(row)','CP Yem · 5810','CP Yem · 5711']:
                    self.assertTrue(term in html,term)
            check_page('/finance')
            fields=dict(tx_date='2026-12-18',category='Yem',tx_type='Gider',supplier='Deneme',payment_method='Nakit',description='Test',animal_id='')
            def save(items,path='/finance'):
                fields['feed_items_json']=json.dumps([dict(feed_id=i,quantity=q,unit='torba',package_kg=50,unit_price='1000') for i,q in items])
                status,headers,_=self.request(path,fields)
                self.assertEqual(status,303,headers)
            save(zip(ids,[2,3]))
            rid,amount=c.execute("select id,amount from finance where category='Yem' order by id desc").fetchone()
            self.assertEqual(amount,5000)
            check_page('/finance/edit?id='+str(rid))
            fields.update(id=rid,invoice_edit='yes')
            save([(ids[1],4)],'/finance/edit')
            save([(9999999,3)],'/finance/edit')
            rows=c.execute('select feed_id,quantity_kg from feed_stock_transactions where feed_id in (?,?)',ids).fetchall()
            self.assertEqual([tuple(x) for x in rows],[(ids[1],200)])
            self.assertEqual(c.execute('select amount from finance where id=?',(rid,)).fetchone()[0],4000)
