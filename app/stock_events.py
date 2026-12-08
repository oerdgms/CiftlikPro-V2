"""Durable stock invalidation per farm; page refreshes only read a revision row."""
from functools import wraps
import logging
import sqlite3

# Only input changes dirty today's consumption. Generated cost history does not.
WATCH = {
    'animals':'paddock_id,status',
    'calves':'paddock_id,status,promoted_animal_id',
    'paddocks':'name,active',
    'rations':'name,active',
    'ration_items':'ration_id,feed_id,kg_per_head_day',
    'ration_item_history':'ration_id,feed_id,kg_per_head_day,effective_date',
    'paddock_rations':None,
    'paddock_extra_feeds':None,
    'feed_catalog':'name',
    'feed_stock_transactions':None,
    'paddock_feed_consumptions':None,
}


def schema(c):
    c.execute('''create table if not exists stock_sync_state(
        id integer primary key check(id=1),revision integer not null default 0,
        synced_revision integer not null default -1,synced_day text not null default '')''')
    c.execute('insert or ignore into stock_sync_state(id) values(1)')
    for table,columns in WATCH.items():
        for event in ('insert','update','delete'):
            clause='update of '+columns if event=='update' and columns else event
            c.execute(f'''create trigger if not exists stock_dirty_{table}_{event}
                after {clause} on {table} begin
                update stock_sync_state set revision=revision+1 where id=1; end''')


def state(c):
    try:return c.execute('select revision,synced_revision,synced_day from stock_sync_state where id=1').fetchone()
    except sqlite3.OperationalError as exc:
        # Standalone callers on a legacy connection can still force reconciliation.
        if 'no such table' in str(exc).lower():return None
        raise


def clean(row,day):
    return row is not None and row['synced_day']==day and row['revision']==row['synced_revision']


def acknowledge(c,day):
    row=state(c)
    if row is not None and not clean(row,day):
        c.execute('update stock_sync_state set synced_revision=revision,synced_day=? where id=1',(day,))


def install(ns):
    old_init=ns['init_db']
    @wraps(old_init)
    def init_db():
        result=old_init()
        c=ns['db']()
        try:
            with c:schema(c)
        finally:c.close()
        return result
    ns['init_db']=init_db
    original_sync=ns['sync_daily_paddock_feed_stock']
    @wraps(original_sync)
    def sync(con=None,on_date=None):
        own=con is None;c=con if con is not None else ns['db']()
        day=str(on_date or ns['date'].today().isoformat())[:10]
        try:
            if own:c.execute('begin immediate')
            result=original_sync(c,day)
            # A rollback by the caller rolls back this marker and trigger revisions too.
            if day==ns['date'].today().isoformat():acknowledge(c,day)
            if own:c.commit()
            return result
        except Exception:
            if own:c.rollback()
            raise
        finally:
            if own:c.close()
    ns['sync_daily_paddock_feed_stock']=sync

    def ensure_daily_feed_stock():
        day=ns['date'].today().isoformat()
        c=ns['db']()
        try:
            if clean(state(c),day):return {'skipped':True}
            # Serialize the first request/change and recheck after acquiring the lock.
            c.execute('begin immediate')
            if clean(state(c),day):
                c.rollback();return {'skipped':True}
            result=ns['sync_daily_paddock_feed_stock'](c,day)
            c.commit()
            return dict(result,skipped=False)
        except Exception:
            c.rollback();raise
        finally:c.close()
    ns['ensure_daily_feed_stock']=ensure_daily_feed_stock

    app=ns['App'];previous_post=app.do_POST
    @wraps(previous_post)
    def do_POST(handler):
        result=previous_post(handler)
        # All existing handlers have left their transaction scopes at this point.
        # SQL triggers cover web/mobile/import/bulk actions without a brittle URL list.
        try:
            authorized=handler.user()
            if not authorized and handler.headers.get('Authorization','').lower().startswith('bearer '):
                authorized=ns['_api_auth_user'](handler)
            if authorized:ensure_daily_feed_stock()
        except Exception:
            # Keep dirty state for retry on the next stock-dependent request.
            logging.exception('Günlük yem tüketimi güncellenemedi; sonraki istekte yeniden denenecek')
        return result
    app.do_POST=do_POST
