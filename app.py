import os, secrets, sqlite3, re, math
from datetime import datetime,timedelta
from functools import wraps
from flask import Flask, request, render_template, redirect, url_for, session, abort, flash, jsonify, g
from werkzeug.security import generate_password_hash,check_password_hash
from database import connect, build, CLOCK, DAYS
from model import estimate
app=Flask(__name__)
app.secret_key=os.getenv('SECRET_KEY') or secrets.token_hex(32)
app.config.update(SESSION_COOKIE_HTTPONLY=True,SESSION_COOKIE_SAMESITE='Lax',SESSION_COOKIE_SECURE=bool(os.getenv('RENDER')),PERMANENT_SESSION_LIFETIME=timedelta(hours=8))
if os.getenv('RENDER') and not all(os.getenv(k) for k in ('SECRET_KEY','ADMIN_PASSWORD','VIEWER_PASSWORD')):
    raise RuntimeError('Set SECRET_KEY, ADMIN_PASSWORD and VIEWER_PASSWORD on Render.')
build()
with connect() as c:
    for role,email,name,var,local in [('Admin','aum@aum.com','Campus administrator','ADMIN_PASSWORD','AumDemoAdmin!399'),('Viewer','viewer@aum.com','Campus viewer','VIEWER_PASSWORD','AumDemoViewer!399')]:
        if not c.execute('SELECT 1 FROM Users WHERE email=?',(email,)).fetchone():
            c.execute('INSERT INTO Users(full_name,email,password_hash,role,is_active) VALUES(?,?,?,?,1)',(name,email,generate_password_hash(os.getenv(var,local)),role))
@app.before_request
def init():
    g.db=connect()
    g.user=g.db.execute('SELECT user_id,full_name,email,role,is_active FROM Users WHERE user_id=? AND is_active=1',(session.get('uid'),)).fetchone()
    if 'csrf' not in session: session['csrf']=secrets.token_urlsafe(32)
    if request.method=='POST':
        supplied=request.headers.get('X-CSRF-Token') or request.form.get('csrf','')
        if not secrets.compare_digest(session['csrf'],supplied):abort(400)
@app.teardown_request
def close(exc):
    if hasattr(g,'db'): g.db.close()
def require(role=None):
    def deco(f):
        @wraps(f)
        def wrapped(*a,**kw):
            if not g.user: return redirect(url_for('login')) if request.method=='GET' else abort(401)
            if role and g.user['role']!=role:abort(403)
            return f(*a,**kw)
        return wrapped
    return deco
def rows(sql,args=()):return g.db.execute(sql,args).fetchall()
def room_for(rid):
    r=g.db.execute('SELECT * FROM Classrooms WHERE classroom_id=?',(rid,)).fetchone()
    if not r:abort(404)
    return r
def current(rid):
    return g.db.execute('SELECT * FROM Readings WHERE classroom_id=? AND timestamp<=? ORDER BY timestamp DESC LIMIT 1',(rid,CLOCK)).fetchone()
def hvacs(rid):return rows('SELECT * FROM HVAC_Units WHERE classroom_id=?',(rid,))
def num(data,key,lo,hi,integer=False):
    x=float(data[key])
    if not math.isfinite(x) or not lo<=x<=hi or (integer and x!=int(x)):raise ValueError(f'Invalid {key}')
    return int(x) if integer else x
@app.route('/login',methods=['GET','POST'])
def login():
    if request.method=='POST':
        u=g.db.execute('SELECT * FROM Users WHERE email=? AND is_active=1',(request.form.get('email','').strip(),)).fetchone()
        if u and check_password_hash(u['password_hash'],request.form.get('password','')):
            session.clear();session['uid']=u['user_id'];session.permanent=True
            return redirect(url_for('overview'))
        flash('Invalid login or inactive account.')
    return render_template('login.html',page='')
@app.post('/logout')
@require()
def logout():
    session.clear();return redirect(url_for('login'))
@app.get('/')
@require()
def overview():
    cards=[(r,current(r['classroom_id'])) for r in rows('SELECT * FROM Classrooms ORDER BY classroom_id')]
    return render_template('overview.html',cards=cards,page='Overview',total=sum(v['power'] for r,v in cards),students=sum(v['occupancy'] for r,v in cards),capacity=sum(r['capacity'] for r,v in cards),active=sum(v['ac_on'] for r,v in cards),clock=CLOCK)
@app.get('/room/<int:rid>')
@require()
def detail(rid):
    room=room_for(rid); v=current(rid); day=CLOCK[:10]; today=datetime.fromisoformat(CLOCK).strftime('%A'); hh=CLOCK[11:16]
    history=rows('SELECT timestamp,power,indoor_temp FROM Readings WHERE classroom_id=? AND timestamp BETWEEN ? AND ? ORDER BY timestamp',(rid,day+' 07:30:00',CLOCK))
    daily=g.db.execute('SELECT COALESCE(sum(energy_kwh),0) FROM Readings WHERE classroom_id=? AND timestamp>? AND timestamp<=?',(rid,day+' 00:00:00',CLOCK)).fetchone()[0]
    sched=rows('SELECT * FROM Schedule WHERE classroom_id=? AND day_of_week=? AND end_time>? ORDER BY start_time',(rid,today,hh))
    return render_template('detail.html',room=room,v=v,daily=daily,sched=sched,hh=hh,history=[dict(x) for x in history],page='Overview')
@app.get('/simulation')
@require()
def simulation():
    allrooms=rows('SELECT * FROM Classrooms ORDER BY classroom_id')
    rid=request.args.get('room',allrooms[0]['classroom_id'],type=int)
    r=room_for(rid);v=current(rid)
    return render_template('simulation.html',rooms=allrooms,room=r,v=v,hvac=hvacs(rid),page='Simulation')
@app.post('/api/simulate')
@require()
def simulate():
    try:
        d=request.get_json();r=room_for(int(d['room']));v=current(r['classroom_id'])
        n=num(d,'students',0,r['capacity'],True);target=num(d,'target',18,30);out=num(d,'outdoor',15,55);rh=num(d,'humidity',0,100);duration=num(d,'duration',0,240)
        return jsonify(estimate(r,hvacs(r['classroom_id']),n,v['indoor_temp'],target,out,rh,duration))
    except (ValueError,KeyError,TypeError):return jsonify(error='Check scenario input ranges.'),400
@app.get('/schedule')
@require()
def schedule():
    rooms=rows('SELECT * FROM Classrooms ORDER BY classroom_id');rid=request.args.get('room',rooms[0]['classroom_id'],type=int);room=room_for(rid)
    entries=rows('SELECT * FROM Schedule WHERE classroom_id=? ORDER BY start_time',(rid,))
    def mins(s):h,m=map(int,s.split(':'));return h*60+m
    blocks=[dict(day=DAYS.index(s['day_of_week']),start=(mins(s['start_time'])-480)/600*100,height=(mins(s['end_time'])-mins(s['start_time']))/600*100,time=s['start_time']+' – '+s['end_time'],students=s['expected_occupancy']) for s in entries]
    return render_template('schedule.html',rooms=rooms,room=room,days=DAYS,blocks=blocks,page='Schedule')
@app.route('/admin',methods=['GET','POST'])
@require('Admin')
def admin():
    if request.method=='POST':
        f=request.form
        try:
            action=f['action']
            if action=='room':
                rid=int(f['id']);r=room_for(rid);cap=num(f,'capacity',1,100,True)
                maxn=g.db.execute('SELECT max(n) FROM (SELECT max(occupancy) n FROM Readings WHERE classroom_id=? UNION ALL SELECT max(expected_occupancy) FROM Schedule WHERE classroom_id=?)',(rid,rid)).fetchone()[0] or 0
                if cap<maxn: raise ValueError('Capacity cannot be below existing attendance.')
                name=f['name'].strip()
                if not name:raise ValueError('Room name required.')
                g.db.execute('UPDATE Classrooms SET name=?,capacity=?,length=?,width=?,height=? WHERE classroom_id=?',(name,cap,num(f,'length',1,50),num(f,'width',1,50),num(f,'height',2,12),rid))
            elif action=='hvac':
                rid=int(f['id']); cooling=num(f,'cooling',0.1,100); power=num(f,'power',0.1,100)
                if not 1<=cooling/power<=8:raise ValueError('COP must be between 1 and 8 for this demo.')
                g.db.execute('UPDATE HVAC_Units SET type=?,rated_cooling_capacity=?,rated_electrical_power=?,COP=? WHERE hvac_id=?',(f['type'].strip(),cooling,power,cooling/power,rid))
            elif action=='schedule':
                rid=int(f['room']);r=room_for(rid);s,e=f['start'],f['end'];day=f['day']
                if day not in DAYS or not all(re.fullmatch(r'(?:[01][0-9]|2[0-3]):[0-5][0-9]',x) for x in (s,e)) or not '08:00'<=s<e<='18:00':raise ValueError('Select Sunday–Thursday, within 08:00–18:00.')
                if g.db.execute('SELECT 1 FROM Schedule WHERE classroom_id=? AND day_of_week=? AND start_time<? AND end_time>?',(rid,day,e,s)).fetchone():raise ValueError('Lecture overlaps an existing booking.')
                g.db.execute('INSERT INTO Schedule(classroom_id,day_of_week,start_time,end_time,expected_occupancy) VALUES(?,?,?,?,?)',(rid,day,s,e,num(f,'students',0,r['capacity'],True)))
            elif action=='delete_schedule':g.db.execute('DELETE FROM Schedule WHERE schedule_id=?',(int(f['id']),))
            elif action=='user':
                if len(f['password'])<12 or f['role'] not in ('Admin','Viewer') or '@' not in f['email'] or not f['name'].strip():raise ValueError('Provide name, email, role and password (12+ characters).')
                g.db.execute('INSERT INTO Users(full_name,email,password_hash,role,is_active) VALUES(?,?,?,?,1)',(f['name'].strip(),f['email'].strip(),generate_password_hash(f['password']),f['role']))
            elif action=='active':
                uid=int(f['id'])
                if uid==g.user['user_id']:raise ValueError('Cannot deactivate the signed-in account.')
                g.db.execute('UPDATE Users SET is_active=1-is_active WHERE user_id=?',(uid,))
            else:raise ValueError('Invalid action.')
            g.db.commit();flash('Saved. Historical readings remain unchanged.')
        except (KeyError,ValueError,sqlite3.IntegrityError) as exc:
            g.db.rollback();flash(str(exc) if isinstance(exc,ValueError) else 'Could not save; check fields and duplicates.')
        return redirect(url_for('admin'))
    return render_template('admin.html',rooms=rows('SELECT * FROM Classrooms'),hvac=rows('SELECT h.*,c.name FROM HVAC_Units h JOIN Classrooms c USING(classroom_id)'),schedules=rows('SELECT s.*,c.name FROM Schedule s JOIN Classrooms c USING(classroom_id) ORDER BY classroom_id,day_of_week,start_time'),users=rows('SELECT user_id,full_name,email,role,is_active FROM Users'),days=DAYS,page='Admin')
if __name__=='__main__':app.run(host='0.0.0.0',port=int(os.getenv('PORT',5000)))
