import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


class FirstSetupTest(unittest.TestCase):
    def test_first_launch_and_restart(self):
        with tempfile.TemporaryDirectory() as root:
            env = dict(os.environ, CIFTLIKPRO_DATA_DIR=root)
            subprocess.run([sys.executable, '-c', r"""
import re, threading, urllib.parse, urllib.request, urllib.error
import server as s
s.start_application()
with s.db() as c:
    assert not c.execute('select 1 from users').fetchone()
http = s.QuietThreadingHTTPServer(('127.0.0.1',0),s.App)
threading.Thread(target=http.serve_forever,daemon=True).start()
base='http://127.0.0.1:'+str(http.server_port)
def request(path, expected, fields=None, headers=None):
    data = urllib.parse.urlencode(fields).encode() if fields else None
    try:
        response = urllib.request.urlopen(urllib.request.Request(base+path,data,headers or {}),timeout=10)
    except urllib.error.HTTPError as e:
        response=e
    with response:
        assert response.status == expected, response.status
        return response.read().decode()
request('/login',403,headers={'Host':'example.org'})
assert 'ÇiftlikPro' in request('/license',200)
request('/app-build.json',200)
form=request('/login',200)
token=re.search('name="token" value="([^"]+)"',form)[1]
fields=dict(farm_name='Sistem Hayvancılık',username='osman',full_name='Osman Test',password='Test12345',confirm='wrong',token=token)
request('/first-setup',400,fields)
assert not s.farm_profile()['farm_name']
fields['confirm']=fields['password']
request('/first-setup',200,fields)
assert s.farm_profile()['farm_name']==fields['farm_name']
with s.db() as c:
    row,=c.execute('select * from users').fetchall()
    assert row['username']=='osman' and row['role']=='admin' and s.password_verify(fields['password'],row['password'])
s.start_application()
assert '/first-setup' not in request('/login',200)
http.shutdown()
http.server_close()
"""], env=env, cwd=Path(__file__).resolve().parents[1]/'app', check=True, timeout=60)
