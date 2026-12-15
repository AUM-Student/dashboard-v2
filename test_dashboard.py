import os,tempfile,unittest,sqlite3
from pathlib import Path
tmp=tempfile.TemporaryDirectory()
os.environ['DB_PATH']=str(Path(tmp.name)/'test.sqlite')
from app import app
from database import connect,build,CLOCK
from model import estimate
class DashboardTest(unittest.TestCase):
    def login(self,email='viewer@aum.com',password='AumDemoViewer!399'):
        c=app.test_client();c.get('/login')
        with c.session_transaction() as s: token=s['csrf']
        self.assertEqual(c.post('/login',data={'email':email,'password':password,'csrf':token}).status_code,302)
        return c
    def test_roles(self):
        c=self.login()
        for path in ['/','/room/1','/simulation','/schedule']:self.assertEqual(c.get(path).status_code,200)
        self.assertEqual(c.get('/admin').status_code,403)
        with c.session_transaction() as s: token=s['csrf']
        self.assertEqual(c.post('/admin',data={'csrf':token,'action':'delete_schedule','id':1}).status_code,403)
        a=self.login('aum@aum.com','AumDemoAdmin!399');self.assertEqual(a.get('/admin').status_code,200)
        with a.session_transaction() as s: token=s['csrf']
        self.assertEqual(a.post('/admin',data={'csrf':token,'action':'user','name':'Test viewer','email':'test@example.com','password':'TestPassword!399','role':'Viewer'}).status_code,302)
        with connect() as db:
            u=db.execute("SELECT * FROM Users WHERE email='test@example.com'").fetchone()
            self.assertTrue(u['password_hash'].startswith('scrypt:'));self.assertNotIn('TestPassword',u['password_hash'])
    def test_readings(self):
        with connect() as db:
            self.assertEqual(db.execute('SELECT count(*) FROM Readings').fetchone()[0],6048)
            raw=db.execute('SELECT * FROM Readings ORDER BY reading_id').fetchall()
            self.assertFalse(db.execute('PRAGMA foreign_key_check').fetchall())
            self.assertEqual(len(db.execute('SELECT name FROM sqlite_master WHERE type="table"').fetchall()),5)
            for a,b in zip(raw,raw[1:]):
                if a['classroom_id']==b['classroom_id'] and a['timestamp'][:10]==b['timestamp'][:10]:
                    self.assertAlmostEqual(b['energy_kwh'],a['power']/12,places=5)
        build()
        with connect() as db:self.assertEqual(len(raw),db.execute('SELECT count(*) FROM Readings').fetchone()[0])
    def test_simulation(self):
        c=self.login();c.get('/simulation')
        with c.session_transaction() as s:token=s['csrf']
        with connect() as db: before=[tuple(x) for x in db.execute('SELECT * FROM Readings ORDER BY reading_id')]
        d=dict(room=1,students=3,target=25,outdoor=30,humidity=20,duration=60)
        def sim(**change):
            result=c.post('/api/simulate',json=d|change,headers={'X-CSRF-Token':token});self.assertEqual(result.status_code,200);return result.json
        base=sim()
        for key,val in [('students',8),('target',23),('outdoor',35),('humidity',50)]:
            self.assertGreater(sim(**{key:val})['demand'],base['demand'])
        self.assertAlmostEqual(sim(duration=120)['energy'],2*base['energy'])
        self.assertEqual(c.post('/api/simulate',json=d|{'students':100},headers={'X-CSRF-Token':token}).status_code,400)
        with connect() as db:self.assertEqual(before,[tuple(x) for x in db.execute('SELECT * FROM Readings ORDER BY reading_id')])
    def test_admin_schedule(self):
        c=self.login('aum@aum.com','AumDemoAdmin!399');c.get('/admin')
        with c.session_transaction() as s:token=s['csrf']
        data={'csrf':token,'action':'schedule','room':1,'day':'Sunday','start':'16:00','end':'17:00','students':12}
        self.assertEqual(c.post('/admin',data=data).status_code,302)
        with connect() as db:self.assertEqual(db.execute("SELECT count(*) FROM Schedule WHERE classroom_id=1 AND day_of_week='Sunday' AND start_time='16:00'").fetchone()[0],1)
        c.post('/admin',data=data)
        with connect() as db:self.assertEqual(db.execute("SELECT count(*) FROM Schedule WHERE classroom_id=1 AND day_of_week='Sunday' AND start_time='16:00'").fetchone()[0],1)
if __name__=='__main__':unittest.main()
