PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS Classrooms (
 classroom_id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE, capacity INTEGER NOT NULL CHECK(capacity BETWEEN 1 AND 100),
 length REAL NOT NULL CHECK(length>0), width REAL NOT NULL CHECK(width>0), height REAL NOT NULL CHECK(height>0));
CREATE TABLE IF NOT EXISTS Schedule (
 schedule_id INTEGER PRIMARY KEY, classroom_id INTEGER NOT NULL REFERENCES Classrooms(classroom_id),
 day_of_week TEXT NOT NULL CHECK(day_of_week IN ('Sunday','Monday','Tuesday','Wednesday','Thursday')),
 start_time TEXT NOT NULL, end_time TEXT NOT NULL CHECK(start_time<end_time),
 expected_occupancy INTEGER NOT NULL CHECK(expected_occupancy>=0), UNIQUE(classroom_id,day_of_week,start_time));
CREATE TABLE IF NOT EXISTS Readings (
 reading_id INTEGER PRIMARY KEY, classroom_id INTEGER NOT NULL REFERENCES Classrooms(classroom_id),
 timestamp TEXT NOT NULL, indoor_temp REAL NOT NULL, outdoor_temp REAL NOT NULL,
 relative_humidity REAL NOT NULL CHECK(relative_humidity BETWEEN 0 AND 100),
 occupancy INTEGER NOT NULL CHECK(occupancy>=0), ac_on INTEGER NOT NULL CHECK(ac_on IN (0,1)),
 power REAL NOT NULL CHECK(power>=0), energy_kwh REAL NOT NULL CHECK(energy_kwh>=0),
 data_source TEXT NOT NULL, UNIQUE(classroom_id,timestamp));
CREATE TABLE IF NOT EXISTS HVAC_Units (
 hvac_id INTEGER PRIMARY KEY, classroom_id INTEGER NOT NULL REFERENCES Classrooms(classroom_id),
 type TEXT NOT NULL, rated_cooling_capacity REAL NOT NULL CHECK(rated_cooling_capacity>0),
 rated_electrical_power REAL NOT NULL CHECK(rated_electrical_power>0), COP REAL NOT NULL CHECK(COP>0));
CREATE TABLE IF NOT EXISTS Users (
 user_id INTEGER PRIMARY KEY, full_name TEXT NOT NULL, email TEXT NOT NULL UNIQUE COLLATE NOCASE,
 password_hash TEXT NOT NULL, role TEXT NOT NULL CHECK(role IN ('Admin','Viewer')),
 is_active INTEGER NOT NULL CHECK(is_active IN (0,1)));
