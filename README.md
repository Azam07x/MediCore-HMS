# MediCore - Hospital Management System

A lightweight hospital management web application built with Python, SQLite and vanilla JavaScript.

## Requirements
Python 3.8 or later. No third-party packages are needed.

## Getting Started
1. Open a terminal in the project folder.
2. Run `python server.py` (macOS/Linux: `python3 server.py`).
3. Visit http://localhost:8000
4. Sign in with **admin** / **admin123**

## Features
- Animated dashboard with key figures, billing chart and bed occupancy
- Management of patients, doctors, appointments, rooms and billing
- Double-booking and double-admission prevention
- Search, CSV export and printable invoices
- Dark and light themes

## Project Structure
| File | Purpose |
|------|---------|
| `server.py` | Web server, authentication and REST API |
| `database.py` | Schema, queries and sample data |
| `static/index.html` | Page markup |
| `static/style.css` | Styling and animations |
| `static/app.js` | Front-end logic |

## API
`POST /api/login`, `POST /api/logout`, `GET /api/data`,
`POST /api/{table}`, `PUT /api/{table}/{id}`, `DELETE /api/{table}/{id}`

## Database
`hospital.db` is created with fictitious sample data on first run.
To reset it, stop the server and delete the file.

## Production Notes
This is a demo project. Real patient data would require HTTPS, role-based access,
audit logging, backups and a new administrator password.
