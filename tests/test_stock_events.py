"""Daily stock is reconciled only after a durable change or a new day."""
from datetime import timedelta
from concurrent.futures import ThreadPoolExecutor
import unittest
from unittest.mock import patch
import test_performance_259 as fixture
import test_multi_farm as mf
import stock_events
server=mf.server

class StockEventTests(unittest.TestCase):
    setUp=mf.MultiFarmTests.setUp
    request=mf.MultiFarmTests.request
    seed_stock=fixture.Performance259Tests.seed_stock
    create=mf.MultiFarmTests.create

    def seed(self):
        with server.db() as c:
            return self.seed_stock(c)

    def test_refresh_is_read_only_but_changes_and_rollback_are_durable(self):
        feed,pad,day=self.seed()
        self.assertFalse(server.ensure_daily_feed_stock()['skipped'])
        with patch.object(server,'sync_daily_paddock_feed_stock',side_effect=AssertionError('no refresh rebuild')):
            for _ in range(3):self.assertTrue(server.ensure_daily_feed_stock()['skipped'])
            with server.db() as c:
                before=c.total_changes
                self.assertTrue(stock_events.clean(stock_events.state(c),day))
                self.assertEqual(c.total_changes,before)
        c=server.db()
        try:
            c.execute("insert into animals(tag,gender,paddock_id,status) values('ROLLBACK','Erkek',?,'Aktif')",(pad,))
            self.assertFalse(stock_events.clean(stock_events.state(c),day));c.rollback()
        finally:c.close()
        self.assertTrue(server.ensure_daily_feed_stock()['skipped'])
        with server.db() as c:
            c.execute("insert into animals(tag,gender,paddock_id,status) values('ADD','Erkek',?,'Aktif')",(pad,))
        self.assertFalse(server.ensure_daily_feed_stock()['skipped'])
        with server.db() as c:self.assertEqual(server.feed_stock_kg(feed,c),96)

    def test_new_day_and_concurrent_refresh_reconcile_once(self):
        feed,pad,day=self.seed();server.ensure_daily_feed_stock()
        original=server.date
        class Tomorrow(original):
            @classmethod
            def today(cls):return original.fromisoformat(day)+timedelta(days=1)
        with patch.object(server,'date',Tomorrow),patch.object(server,'sync_daily_paddock_feed_stock',wraps=server.sync_daily_paddock_feed_stock) as sync:
            with ThreadPoolExecutor(max_workers=5) as pool:results=list(pool.map(lambda _:server.ensure_daily_feed_stock(),range(5)))
            self.assertEqual(sync.call_count,1)
            self.assertEqual(sum(not r['skipped'] for r in results),1)
        with server.db() as c:self.assertEqual(c.execute('select count(*) from paddock_feed_consumptions').fetchone()[0],2)

    def test_mutations_all_dirty_but_unrelated_finance_does_not(self):
        feed,pad,day=self.seed();server.ensure_daily_feed_stock()
        with server.db() as c:
            c.execute("insert into finance(tx_date,tx_type,category,amount,created_at) values(?,'Gelir','Diğer',25,'test')",(day,))
        self.assertTrue(server.ensure_daily_feed_stock()['skipped'])
        for statement,params in [
            ("update animals set status='Satıldı' where paddock_id=?",(pad,)),
            ("update animals set status='Aktif' where paddock_id=?",(pad,)),
            ('update ration_items set kg_per_head_day=3 where feed_id=?',(feed,)),
            ('update ration_item_history set kg_per_head_day=3 where feed_id=?',(feed,)),
            ('update feed_stock_transactions set quantity_kg=99 where feed_id=? and tx_type=\'Tüketim\'',(feed,)),
            ('delete from paddock_feed_consumptions where paddock_id=?',(pad,)),
        ]:
            with server.db() as c:c.execute(statement,params)
            self.assertFalse(server.ensure_daily_feed_stock()['skipped'],statement)
        # Recovering deleted consumption metadata preserves existing legacy semantics.

    def test_explicit_sync_acknowledges_and_restart_needs_no_memory_cache(self):
        feed,pad,day=self.seed()
        server.sync_daily_paddock_feed_stock()
        self.assertTrue(server.ensure_daily_feed_stock()['skipped'])
        with server.db() as c:
            row=stock_events.state(c);self.assertEqual(row['synced_day'],day)
        # Another connection/process sees the persisted clean marker.
        with server.db() as c:self.assertTrue(stock_events.clean(stock_events.state(c),day))

    def test_failed_reconciliation_leaves_dirty_marker_for_retry(self):
        self.seed()
        with patch.object(server,'sync_daily_paddock_feed_stock',side_effect=RuntimeError('failed')):
            with self.assertRaises(RuntimeError):server.ensure_daily_feed_stock()
        self.assertFalse(server.ensure_daily_feed_stock()['skipped'])
        self.assertTrue(server.ensure_daily_feed_stock()['skipped'])

    def test_farms_have_separate_markers(self):
        self.seed();server.ensure_daily_feed_stock();farm=self.create()
        import multi_farm
        with multi_farm.scope(farm):
            self.assertFalse(server.ensure_daily_feed_stock()['skipped'])
            self.assertTrue(server.ensure_daily_feed_stock()['skipped'])
        self.assertTrue(server.ensure_daily_feed_stock()['skipped'])
        with multi_farm.scope(farm),server.db() as c:c.execute("insert into animals(tag,gender,status) values('FARM-ONLY','Erkek','Aktif')")
        self.assertTrue(server.ensure_daily_feed_stock()['skipped'])
        with multi_farm.scope(farm):self.assertFalse(server.ensure_daily_feed_stock()['skipped'])

    def test_http_post_updates_before_following_stock_page_and_no_refresh_recalc(self):
        feed,pad,day=self.seed();server.ensure_daily_feed_stock()
        with patch.object(server,'sync_daily_paddock_feed_stock',wraps=server.sync_daily_paddock_feed_stock) as sync:
            self.request('/animal-add',{'tag':'TR583099123','gender':'Erkek','breed':'Angus','birth_date':'2024-01-01','paddock_id':pad,'entry_date':day})
            self.assertEqual(sync.call_count,1)
            self.assertEqual(self.request('/?farm=primary')[0],200)
            self.assertEqual(self.request('/?farm=primary')[0],200)
            self.assertEqual(sync.call_count,1)
        with server.db() as c:self.assertEqual(c.execute('select animal_count from paddock_feed_consumptions where feed_id=?',(feed,)).fetchone()[0],2)
