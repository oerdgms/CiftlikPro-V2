"""Visual cattle analysis keeps estimates auditable and farm-scoped."""
import base64
from datetime import date, timedelta
import io
from pathlib import Path
import unittest

from PIL import Image

import multi_farm
import test_multi_farm as mf
import vision_analysis

server = mf.server


class VisionAnalysisTests(unittest.TestCase):
    setUp = mf.MultiFarmTests.setUp
    request = mf.MultiFarmTests.request
    create = mf.MultiFarmTests.create
    csrf = mf.MultiFarmTests.csrf

    def png_data(self, color='brown'):
        output = io.BytesIO()
        Image.new('RGB', (180, 120), color).save(output, 'PNG')
        return 'data:image/png;base64,'+base64.b64encode(output.getvalue()).decode()

    def save(self, **changes):
        values = {
            'subject_type': 'animal', 'subject_id': 1,
            'capture_date': date.today().isoformat(),
            'provider': 'Herd Scan', 'estimated_weight': '410',
            'actual_weight': '', 'bcs': '3.25', 'confidence': '88',
        }
        values.update(changes)
        return vision_analysis.save_record(server.__dict__, values, 'admin', json_images=True)

    def test_schema_navigation_profile_and_mobile_module_are_integrated(self):
        with server.db() as connection:
            self.assertTrue(connection.execute("select 1 from sqlite_master where name='animal_vision_analyses'").fetchone())
        page = self.request('/vision-analysis?farm=primary')[2].decode()
        self.assertIn('Görüntülü Hayvan Analizi', page)
        self.assertIn('Herd Scan', page)
        profile = self.request('/animal?id=1&farm=primary')[2].decode()
        self.assertIn('/vision-analysis?subject=animal:1', profile)
        self.assertIn('Fotoğrafla kilo, kondisyon ve kimlik referansı', profile)
        mobile = server.App.mobile_app_html(None)
        self.assertIn('onclick="visionCenter()"', mobile)
        self.assertIn('function saveVisionMobile()', mobile)
        self.assertNotIn('id="vsSide" capture=', mobile)
        modules = self.request('/?app_view=modules&farm=primary')[2].decode()
        self.assertIn('href="/vision-analysis', modules)

    def test_estimate_stays_separate_but_actual_scale_value_enters_weight_history(self):
        self.save()
        with server.db() as connection:
            self.assertEqual(connection.execute('select count(*) from weights').fetchone()[0], 0)
            row = connection.execute('select review_status,estimated_weight,actual_weight from animal_vision_analyses').fetchone()
            self.assertEqual(row['review_status'], 'Tahmini')
            self.assertIsNone(row['actual_weight'])
        tomorrow = date.today()-timedelta(days=1)
        self.save(capture_date=tomorrow.isoformat(), estimated_weight='420', actual_weight='400')
        with server.db() as connection:
            row = connection.execute('select * from weights').fetchone()
            self.assertEqual(row['weight'], 400)
            verified = connection.execute("select review_status from animal_vision_analyses where actual_weight is not null").fetchone()[0]
            self.assertEqual(verified, 'Tartımla doğrulandı')

    def test_existing_real_weight_is_reused_and_conflicting_value_is_rejected(self):
        day = date.today().isoformat()
        with server.db() as connection:
            connection.execute("insert into weights(animal_id,measure_date,weight,notes) values(1,?,405,'Kantar')", (day,))
        self.save(capture_date=day, estimated_weight='410')
        with server.db() as connection:
            self.assertEqual(connection.execute('select actual_weight from animal_vision_analyses').fetchone()[0], 405)
            self.assertEqual(connection.execute('select count(*) from weights').fetchone()[0], 1)
        with self.assertRaisesRegex(ValueError, 'tartım zaten var'):
            self.save(capture_date=day, actual_weight='399')

    def test_three_verified_samples_activate_provider_calibration(self):
        for offset, estimate, actual in [(3, 390, 400), (2, 440, 450), (1, 490, 500)]:
            self.save(
                capture_date=(date.today()-timedelta(days=offset)).isoformat(),
                estimated_weight=str(estimate), actual_weight=str(actual), bcs='3',
            )
        self.save(estimated_weight='520', actual_weight='')
        with server.db() as connection:
            snapshot = vision_analysis.data_snapshot(connection)
        calibration = next(item for item in snapshot['calibrations'] if item['provider'] == 'Herd Scan')
        self.assertEqual(calibration['samples'], 3)
        self.assertAlmostEqual(calibration['bias'], 10)
        latest = snapshot['records'][0]
        self.assertEqual(latest['calibrated_weight'], 530)
        self.assertEqual(snapshot['summary']['verified'], 3)

    def test_face_references_create_readiness_and_delete_keeps_real_weight(self):
        ids = []
        for n in range(3):
            record_id, _, _ = self.save(
                capture_date=(date.today()-timedelta(days=n)).isoformat(),
                estimated_weight=str(400+n), actual_weight=str(405+n),
                face_data=self.png_data('brown'), side_data=self.png_data('green'),
            )
            ids.append(record_id)
        with server.db() as connection:
            snapshot = vision_analysis.data_snapshot(connection)
            files = connection.execute('select side_photo,face_photo from animal_vision_analyses where id=?', (ids[0],)).fetchone()
        self.assertEqual(snapshot['summary']['identity_ready'], 1)
        self.assertTrue((Path(server.UPLOADS)/files['side_photo']).exists())
        vision_analysis.delete_record(server.__dict__, ids[0])
        self.assertFalse((Path(server.UPLOADS)/files['side_photo']).exists())
        with server.db() as connection:
            self.assertEqual(connection.execute('select count(*) from weights').fetchone()[0], 3)

    def test_http_post_csrf_export_and_farm_isolation(self):
        token = self.csrf()
        fields = {
            'csrf': token, 'subject': 'animal:1',
            'capture_date': date.today().isoformat(), 'provider': 'Herd Scan',
            'estimated_weight': '425', 'actual_weight': '420', 'bcs': '3.5',
        }
        status, headers, _ = self.request('/vision-analysis/save?farm=primary', fields)
        self.assertEqual(status, 303)
        self.assertIn('/vision-analysis', headers['Location'])
        status, headers, body = self.request('/vision-analysis/export.csv?farm=primary')
        self.assertEqual(status, 200)
        self.assertIn('text/csv', headers['Content-Type'])
        self.assertIn('FIRST-ANIMAL', body.decode('utf-8-sig'))

        farm = self.create('Görüntü Çiftliği')
        with multi_farm.scope(farm):
            with server.db() as connection:
                connection.execute("insert into animals(tag,gender,status) values('VISION-FARM','Dişi','Aktif')")
            vision_analysis.save_record(server.__dict__, {
                'subject_type': 'animal', 'subject_id': 1,
                'capture_date': date.today().isoformat(), 'provider': 'ÇiftlikPro Saha Kaydı',
                'estimated_weight': '500',
            }, 'admin', json_images=True)
            with server.db() as connection:
                self.assertEqual(connection.execute('select count(*) from animal_vision_analyses').fetchone()[0], 1)
        with server.db() as connection:
            self.assertEqual(connection.execute('select count(*) from animal_vision_analyses').fetchone()[0], 1)
            self.assertEqual(connection.execute('select provider from animal_vision_analyses').fetchone()[0], 'Herd Scan')


if __name__ == '__main__':
    unittest.main()
