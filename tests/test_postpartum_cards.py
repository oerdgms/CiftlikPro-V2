import unittest
from datetime import timedelta
import test_app_edition as fixture
server=fixture.server

class CycleCards(unittest.TestCase):
    setUp=fixture.AppEditionTests.setUp
    tearDown=fixture.AppEditionTests.tearDown
    get=fixture.AppEditionTests.get

    def test_observed_heat_and_pregnancy_loss(self):
        t=server.date.today()
        with server.db() as c:
            aid=c.execute("insert into animals(tag,gender,status) values('CYCLE-A','Dişi','Aktif')").lastrowid
            c.execute("insert into calves(tag,mother_id,birth_date,status) values('CYCLE-B',?,?,'Aktif')",(aid,str(t-timedelta(days=58))))
        page=lambda:self.get('/reproduction-center')[2].decode()
        self.assertIn('İlk kızgınlık bekleniyor',page())
        for days,label in [(35,'2. kızgınlık bekleniyor'),(14,'2. kızgınlık kaydedildi')]:
            with server.db() as c:c.execute("insert into estrus_records(animal_id,estrus_date,created_at) values(?,?,?)",(aid,str(t-timedelta(days=days)),str(t)))
            self.assertIn(label,page())
        with server.db() as c:
            iid=c.execute("insert into inseminations(animal_id,attempt,insemination_date,pregnancy_result,due_date) values(?,1,?,'Pozitif',?)",(aid,str(t-timedelta(days=10)),str(t+timedelta(days=270)))).lastrowid
            c.execute("update animals set dry_since='' where id=?",(aid,))
            self.assertTrue(server.is_currently_pregnant(c,aid))
        html=page()
        self.assertIn('Gebelik Kaybı (Atık) Kaydet',html)
        self.assertIn('Doğum bekleniyor',html)
        with server.db() as c:
            server.record_pregnancy_loss(c,iid,str(t))
            self.assertFalse(server.is_currently_pregnant(c,aid))
            with self.assertRaises(ValueError):server.record_pregnancy_loss(c,iid,str(t))
            self.assertEqual(c.execute('select event_date from pregnancy_loss_events where insemination_id=?',(iid,)).fetchone()[0],str(t))
