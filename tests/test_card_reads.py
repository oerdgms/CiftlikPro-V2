"""Regression coverage for the indexed finance lookup and GET-only reuse."""
from unittest import TestCase
from unittest.mock import patch
from test_app_edition import server
import test_app_edition as app_tests
import performance_speed


class CardReads(TestCase):
    setUp = app_tests.AppEditionTests.setUp
    tearDown = app_tests.AppEditionTests.tearDown
    get = app_tests.AppEditionTests.get

    def setUpRecords(self):
        with server.db() as c:
            ids = [c.execute("insert into animals(tag,gender,status,purchase_date) values(?, 'Erkek','Aktif',?)",
                             (tag, server.date.today().isoformat())).lastrowid for tag in ('AAA','BBB','CCC')]
            def post(owner, day, description):
                return c.execute("""insert into finance(animal_id,tx_date,tx_type,category,amount,description,created_at)
                    values(?,?,'Gider','Diğer',10.01,?,?)""",(owner,day,description,day)).lastrowid
            day = server.date.today().isoformat()
            for owner in (ids[0], None, ids[1]):
                fid = post(owner,day,'shared')
                c.executemany('insert into finance_animals(finance_id,animal_id) values(?,?)',[(fid,a) for a in ids])
            post(ids[0],day,'direct')
            post(ids[1],day,'unrelated')
            post(ids[0],'2999-01-01','future')
        return ids

    def test_owner_order_and_no_double_charge(self):
        ids=self.setUpRecords()
        with server.db() as c:
            for sid, expected in zip(ids,(20.03,10.02,9.99)):
                animal=c.execute('select * from animals where id=?',(sid,)).fetchone()
                queries=[]
                c.set_trace_callback(queries.append)
                result=server.animal_financial_summary(c,animal)
                c.set_trace_callback(None)
                self.assertEqual(sum('finance_animals' in q for q in queries),1)
                rows=result['finance_rows']
                self.assertTrue(all('cp_owner_ids' not in r for r in rows))
                self.assertEqual(len([r for r in rows if r['description'].startswith('shared')]),3)
                self.assertEqual(round(sum(r['amount'] for r in rows if r['description']!='unrelated'),2),expected)
                self.assertFalse(any(r['description']=='future' for r in rows))
                self.assertEqual([r['id'] for r in rows],sorted([r['id'] for r in rows],reverse=True))

    def test_card_uses_one_calculation_and_refreshes_after_edit(self):
        sid=self.setUpRecords()[0]
        with patch.object(server,'animal_financial_summary',wraps=server.animal_financial_summary) as calc:
            self.assertIn('>direct<',self.get('/animal?id='+str(sid))[2].decode())
            self.assertEqual(calc.call_count,1)
            with server.db() as c:
                c.execute("update finance set description='CARD-UPDATED-138' where description='direct'")
            self.assertIn('CARD-UPDATED-138',self.get('/animal?id='+str(sid))[2].decode())
            self.assertEqual(calc.call_count,2)
        self.assertIsNone(performance_speed._request.get())
