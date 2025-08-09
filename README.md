# Flask File Manager (Complete)

Simple Flask file manager with authentication (bcrypt), file upload/download/delete, search, and zip-all download.

## Quick start (local)

1. Create virtualenv and activate
2. pip install -r requirements.txt
3. python app.py
4. Open http://localhost:5000

Default account:
- username: admin
- password: admin123

## Docker

docker build -t flask_file_manager .
docker run -p 5000:5000 flask_file_manager