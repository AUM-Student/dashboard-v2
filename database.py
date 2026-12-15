import sqlite3, os, math, random
from pathlib import Path
from datetime import datetime,timedelta
from model import estimate, RHO, CP
BASE=Path(__file__).resolve().parent
DB=Path(os.environ.get('DB_PATH',BASE/'campus_prototype.sqlite'))
START=datetime(2026,9,13); END=START+timedelta(days=7)
CLOCK='2026-09-14 09:15:00'
DAYS=['Sunday','Monday','Tuesday','Wednesday','Thursday']
def connect(path=None):
    c=sqlite3.connect(path or DB,timeout=20)
    c.row_factory=sqlite3.Row
    c.execute('PRAGMA foreign_keys=ON')
    return c
def build(path=None):
    path=Path(path or DB); path.parent.mkdir(parents=True,exist_ok=True)
    with connect(path) as c:
        c.executescript((BASE/'schema.sql').read_text())
        if c.execute('SELECT count(*) FROM Classrooms').fetchone()[0]==0:
            c.executemany('INSERT INTO Classrooms VALUES(?,?,?,?,?,?)',[(1,'Room A',20,8,6,3),(2,'Room B',40,10,8,3),(3,'Lab A',20,9,6,3)])
            c.executemany('INSERT INTO HVAC_Units VALUES(?,?,?,?,?,?)',[(1,1,'Split AC',9,3,3),(2,2,'Split AC',12.8,4,3.2),(3,3,'Split AC',10,3.125,3.2)])
            for day in DAYS:
                for rid, periods in [(1,[('08:00','09:30',18),('11:00','12:30',16),('14:00','15:30',19)]),(2,[('09:30','11:00',35),('12:30','14:00',38)]),(3,[('08:30','10:00',15),('13:00','14:30',18)])]:
                    for s,e,n in periods:
                        c.execute('INSERT INTO Schedule(classroom_id,day_of_week,start_time,end_time,expected_occupancy) VALUES(?,?,?,?,?)',(rid,day,s,e,n))
        generate(c)
def generate(c):
    # A frozen, deterministic hot-weather sample week. No browser-driven writes.
    rng=random.Random(399)
    for room in c.execute('SELECT * FROM Classrooms ORDER BY classroom_id').fetchall():
        rid=room['classroom_id']; hvac=c.execute('SELECT * FROM HVAC_Units WHERE classroom_id=?',(rid,)).fetchall()
        schedule=c.execute('SELECT * FROM Schedule WHERE classroom_id=?',(rid,)).fetchall()
        t=START; indoor=29.0; last_power=0; last_t=None
        while t<END:
            h=t.hour+t.minute/60; outdoor=34+5*math.sin((h-9)*math.pi/12)+1.4*math.sin((t.day-13)*1.1)
            outdoor_rh=39+6*math.cos((h-4)*math.pi/12)
            clock=t.strftime('%H:%M'); day=t.strftime('%A')
            lecture=next((s for s in schedule if s['day_of_week']==day and s['start_time']<=clock<s['end_time']),None)
            n=max(0,min(room['capacity'],lecture['expected_occupancy']+rng.choice([-1,0,0,1]))) if lecture else 0
            solar=max(0,math.sin((h-6)*math.pi/12))*12
            # Elapsed interval from preceding recorded time; no drift at repeated timestamps.
            elapsed=(t-last_t).total_seconds()/3600 if last_t else 0
            if elapsed:
                # First-order lumped room response, 3h uncooled / 0.65h cooled (assumptions).
                equilibrium=24 if last_power>0 else outdoor+0.5
                tau=0.65 if last_power>0 else 3.0
                indoor=equilibrium+(indoor-equilibrium)*math.exp(-elapsed/tau)
            q=estimate(room,hvac,n,indoor,24,outdoor,outdoor_rh,5,solar)
            power=q['power'] if lecture else 0.0
            rh=max(25,min(75,50+0.4*(outdoor_rh-40)+0.8*(indoor-24)))
            c.execute('INSERT OR IGNORE INTO Readings(classroom_id,timestamp,indoor_temp,outdoor_temp,relative_humidity,occupancy,ac_on,power,energy_kwh,data_source) VALUES(?,?,?,?,?,?,?,?,?,?)',(rid,str(t),round(indoor,2),round(outdoor,2),round(rh,1),n,int(power>0),round(power,4),round(last_power*elapsed,6),'simulated'))
            last_power=round(power,4);last_t=t;t+=timedelta(minutes=5)
if __name__=='__main__': build()
