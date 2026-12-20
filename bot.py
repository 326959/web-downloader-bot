import os
import json
import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin
from googleapiclient.discovery import build
from google.oauth2.credentials import Credentials
from googleapiclient.http import MediaFileUpload

# טעינת ההרשאות מה-JSON ב-Secret
creds_data = json.loads(os.environ['TOKEN_JSON'])
creds = Credentials.from_authorized_user_info(creds_data)

drive_service = build('drive', 'v3', credentials=creds)
sheets_service = build('sheets', 'v4', credentials=creds)

SPREADSHEET_ID = os.environ['SPREADSHEET_ID']
FOLDER_ID = os.environ['FOLDER_ID']

# הגדרת דפדפן מזויף כדי לעקוף חסימות של אתרים
HEADERS = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'}

def upload_to_drive(filename, folder_id):
    try:
        media = MediaFileUpload(filename)
        drive_service.files().create(body={'name': filename, 'parents': [folder_id]}, media_body=media, supportsAllDrives=True).execute()
        os.remove(filename)
    except Exception as e:
        print(f"Failed to upload {filename}: {e}")
        if os.path.exists(filename): os.remove(filename)

def process_url(url, row_index):
    print(f"Starting to process: {url}")
    try:
        response = requests.get(url, headers=HEADERS, timeout=30)
        soup = BeautifulSoup(response.text, 'html.parser')
        
        # יצירת תיקייה בדרייב
        folder_name = url.split('//')[-1].replace('/', '_')[:30]
        folder = drive_service.files().create(
            body={'name': folder_name, 'parents': [FOLDER_ID], 'mimeType': 'application/vnd.google-apps.folder'}, 
            fields='id', supportsAllDrives=True).execute()
        folder_id = folder.get('id')
        
        # 1. שמירת HTML
        with open("index.html", "w", encoding="utf-8") as f: f.write(response.text)
        upload_to_drive("index.html", folder_id)
        
        # 2. איסוף כל הלינקים לתמונות
        image_links = set()
        for tag in soup.find_all(['img', 'source']):
            for attr in ['src', 'data-src', 'data-lazy-src', 'srcset']:
                val = tag.get(attr)
                if val:
                    if attr == 'srcset':
                        for s in val.split(','):
                            image_links.add(s.strip().split(' ')[0])
                    else:
                        image_links.add(val)

        # הורדה והעלאה
        for link in image_links:
            full_url = urljoin(url, link)
            if full_url.startswith('http'):
                try:
                    img_resp = requests.get(full_url, headers=HEADERS, timeout=10)
                    if img_resp.status_code == 200:
                        fname = full_url.split('/')[-1].split('?')[0].split('#')[0][-20:]
                        if not fname or '.' not in fname: fname = "image.jpg"
                        with open(fname, 'wb') as f: f.write(img_resp.content)
                        upload_to_drive(fname, folder_id)
                    else:
                        print(f"Could not download {full_url}, status: {img_resp.status_code}")
                except Exception as e:
                    print(f"Error downloading image {full_url}: {e}")
        
        sheets_service.spreadsheets().values().update(spreadsheetId=SPREADSHEET_ID, range=f'C{row_index}', valueInputOption='RAW', body={'values': [['DONE']]}).execute()
        print(f"Successfully finished: {url}")
        
    except Exception as e: 
        print(f"CRITICAL ERROR processing {url}: {e}")

# ריצה
sheet = sheets_service.spreadsheets().values().get(spreadsheetId=SPREADSHEET_ID, range='B2:C100').execute()
values = sheet.get('values', [])
for i, row in enumerate(values):
    if len(row) < 2 or row[1] != 'DONE':
        process_url(row[0], i + 2)
