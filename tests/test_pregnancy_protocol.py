import unittest,urllib.request,urllib.parse
from datetime import date,timedelta
import test_app_edition as fixture
s=fixture.server

class Protocol(unittest.TestCase):
    setUp=fixture.AppEditionTests.setUp
    tearDown=fixture.AppEditionTests.tearDown
    get=fixture.AppEditionTests.get
    def test_cycle(self):
        now=date.today()
        with s.db() as c:
            aid=c.execute("insert into animals(tag,gender,status) values('PV-TEST','Dişi','Aktif')").lastrowid
            iid=c.execute("insert into inseminations(animal_id,insemination_date,pregnancy_result,due_date) values(?,?,'Pozitif',?)",(aid,str(now-timedelta(days=240)),str(now+timedelta(days=40)))).lastrowid
            self.assertEqual(s.pregnancy_vaccine_tasks(c,aid,370)[0]['code'],'review')
        self.assertIn('Gebelik aşısı protokolü',self.get('/reproduction-settings')[2].decode())
        self.assertIn('Aşı planı · Kolibin',self.get('/reproduction-center')[2].decode())
        def submit(route,**fields):
            data=urllib.parse.urlencode(dict(animal_id=aid,insemination_id=iid,**fields)).encode()
            with urllib.request.urlopen(urllib.request.Request(self.base+'/pregnancy-vaccine/'+route,data=data,headers={'Cookie':'sid=app-edition-test'})) as resp:resp.read()
        submit('history',brand='kol',history='initial')
        with s.db() as c:
            self.assertEqual(s.pregnancy_vaccine_tasks(c,aid,370)[0]['code'],'kol1')
            s.pv.save(c,{'pv':'rot'},s.active_pregnancy_records(c))
            self.assertEqual(s.pv.config(c,iid)[0],'kol')
            self.assertEqual(s.pv.config(c,iid+1)[0],'rot')
        submit('done',code='kol1')
        submit('done',code='kol1')
        submit('done',code='kol2')
        with s.db() as c:
            self.assertEqual(c.execute("select count(*) from health where animal_id=?",(aid,)).fetchone()[0],1)
            t=s.pregnancy_vaccine_tasks(c,aid,370)[0]
            self.assertEqual(t['task_date'],str(now+timedelta(days=21)))
            self.assertFalse(t['ready'])
            s.record_pregnancy_loss(c,iid,str(now))
            self.assertFalse(s.pregnancy_vaccine_tasks(c,aid,370))

    def test_windows_and_off(self):
        now=date.today()
        with s.db() as c:
            aid=c.execute("insert into animals(tag,gender,status) values('PV-2','Dişi','Aktif')").lastrowid
            iid=c.execute("insert into inseminations(animal_id,insemination_date,pregnancy_result,due_date) values(?,?,'Pozitif',?)",(aid,str(now-timedelta(days=250)),str(now+timedelta(days=21)))).lastrowid
            r=s.current_pregnancy_record(c,aid)
            for b,hist,code in [('rot','initial','rot1'),('kol','repeat','kolR'),('kol','initial','review'),('off','','')]:
                s.pv.history(c,r,dict(brand=b,history=hist))
                tasks=s.pregnancy_vaccine_tasks(c,aid,370)
                self.assertEqual(tasks[0]['code'] if tasks else '',code)
                if tasks:self.assertEqual(tasks[0]['ready'],code!='review')

    def test_legacy_dates_and_confirmation(self):
        now=date.today()
        first=str(now-timedelta(days=10))
        with s.db() as c:
            aid=c.execute("insert into animals(tag,gender,status) values('PV-OLD','Dişi','Aktif')").lastrowid
            iid=c.execute("insert into inseminations(animal_id,insemination_date,pregnancy_result,due_date) values(?,?,'Pozitif',?)",(aid,str(now-timedelta(days=248)),str(now+timedelta(days=32)))).lastrowid
            r=s.current_pregnancy_record(c,aid)
            def add(title,day,notes=''):
                return c.execute("insert into health(animal_id,kind,product,applied_date,notes) values(?,'Aşı',?,?,?)",(aid,title,day,notes)).lastrowid
            def task():return s.pregnancy_vaccine_tasks(c,aid,370)[0]
            add('Kolibin RC Neo',str(now-timedelta(days=350)))
            hid=add('KOLİBİN RC NEO · 1. Doz',first)
            self.assertEqual(task()['code'],'kol2')
            self.assertEqual(task()['task_date'],str(now+timedelta(days=11)))
            c.execute("update health set product='7. Ay Gebelik Aşısı',notes=? where id=?",(f'GEBELIK_ASI|{iid}|7 | eski',hid))
            self.assertEqual(task()['code'],'review')
            self.assertIn('Kolibin ilk dozu olarak onayla',s.pv.editor(c,r))
            f=dict(legacy_id=str(hid),brand='kol',history='first',first_day=first)
            with self.assertRaises(ValueError):s.pv.history(c,r,dict(f,first_day=str(now)))
            s.pv.history(c,r,f)
            self.assertEqual(task()['task_date'],str(now+timedelta(days=11)))
            self.assertEqual(c.execute('select count(*) from health where animal_id=?',(aid,)).fetchone()[0],2)

    def test_complete_and_uncertain_history(self):
        now=date.today()
        due=now+timedelta(days=20)
        entries=[('kol',str(due-timedelta(days=42)),1,'Kolibin RC Neo')]
        r=dict(due_date=str(due))
        self.assertEqual(s.pv.match_entries(entries,r,'repeat')[0],'review')
        self.assertEqual(s.pv.match_entries(entries*2,r,'')[0],'review')
        entries.append(('second',str(due-timedelta(days=21)),2,'Kolibin RC Neo · Rapel'))
        self.assertEqual(s.pv.match_entries(entries,r,'')[0],'complete')

    def test_review_is_not_overdue(self):
        now=date.today()
        with s.db() as c:
            aid=c.execute("insert into animals(tag,gender,status) values('PV-REVIEW','Dişi','Aktif')").lastrowid
            c.execute("insert into inseminations(animal_id,insemination_date,pregnancy_result,due_date) values(?,?,'Pozitif',?)",(aid,str(now-timedelta(days=281)),str(now-timedelta(days=1))))
            c.execute("insert into health(animal_id,kind,product,next_date) values(?,'Aşı','Şap',?)",(aid,str(now-timedelta(days=28))))
        rows=[r for r in s.dashboard_export_tasks('all') if r['subject']=='PV-REVIEW']
        self.assertEqual({r['state'] for r in rows},{'review','overdue'})
        self.assertEqual([r['detail'] for r in rows if r['state']=='overdue'],['Şap'])
        self.assertIn('Kontrol bekliyor',self.get('/health?filter=review')[2].decode())
        import mobile_ui
        url=mobile_ui.task_url(next(r for r in rows if r['state']=='review'))
        self.assertIn('<details open ',self.get(url)[2].decode())

    def test_two_prior_applications(self):
        now=date.today()
        with s.db() as c:
            aid=c.execute("insert into animals(tag,gender,status) values('PV-PAIR','Dişi','Aktif')").lastrowid
            iid=c.execute("insert into inseminations(animal_id,insemination_date,pregnancy_result,due_date) values(?,?,'Pozitif',?)",(aid,str(now-timedelta(days=281)),str(now-timedelta(days=1)))).lastrowid
            for month,days in [(7,69),(8,29)]:
                c.execute("insert into health(animal_id,kind,product,applied_date,notes) values(?,'Aşı',?,?,?)",(aid,f'{month}. Ay Gebelik Aşısı',str(now-timedelta(days=days)),f'GEBELIK_ASI|{iid}|{month} | eski'))
            r=s.current_pregnancy_record(c,aid)
            s.pv.history(c,r,dict(brand='kol',history='first',first_day=str(now-timedelta(days=29))))
            html=s.pv.editor(c,r)
            self.assertIn('İkisi de Kolibin',html)
            self.assertNotIn('name="first_day"',html)
            fields=dict(animal_id=aid,insemination_id=iid,brand='kol',history='recorded',pair=s.pv.legacy_pair(s.pv.prior_entries(c,r)))
        req=urllib.request.Request(self.base+'/pregnancy-vaccine/history',data=urllib.parse.urlencode(fields).encode(),headers={'Cookie':'sid=app-edition-test'})
        with urllib.request.urlopen(req) as resp:
            self.assertIn('filter=review',resp.url)
        with s.db() as c:
            self.assertFalse(s.pregnancy_vaccine_tasks(c,aid,370))
            self.assertEqual(c.execute('select count(*) from health where animal_id=?',(aid,)).fetchone()[0],2)
            s.pv.history(c,r,dict(fields,history='undo'))
            self.assertEqual(s.pregnancy_vaccine_tasks(c,aid,370)[0]['code'],'review')
            c.execute('update health set applied_date=? where animal_id=?',(str(now),aid))
            with self.assertRaises(ValueError):s.pv.history(c,r,fields)
