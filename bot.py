import os
import json
import requests
from bs4 import BeautifulSoup
from googleapiclient.discovery import build
from google.oauth2.credentials import Credentials
from googleapiclient.http import MediaFileUpload

# טעינת הטוקן מה-Secret שהגדרת בגיטהאב
creds_data = json.loads(os.environ['TOKEN_JSON'])
creds = Credentials.from_authorized_user_info(creds_data)

drive_service = build('drive', 'v3', credentials=creds)
sheets_service = build('sheets', 'v4', credentials=creds)

SPREADSHEET_ID = os.environ['SPREADSHEET_ID']
FOLDER_ID = os.environ['FOLDER_ID']

def upload_to_drive(filename, folder_id):
    try:
        media = MediaFileUpload(filename)
        drive_service.files().create(body={'name': filename, 'parents': [folder_id]}, media_body=media, supportsAllDrives=True).execute()
        os.remove(filename)
    except Exception as e:
        print(f"Failed to upload {filename}: {e}")
        if os.path.exists(filename): os.remove(filename)

def process_url(url, row_index):
    try:
        response = requests.get(url, timeout=30)
        soup = BeautifulSoup(response.text, 'html.parser')
        
        # יצירת תיקייה ייחודית בדרייב
        folder_name = url.split('//')[-1].replace('/', '_')[:30]
        folder = drive_service.files().create(
            body={'name': folder_name, 'parents': [FOLDER_ID], 'mimeType': 'application/vnd.google-apps.folder'}, 
            fields='id', supportsAllDrives=True).execute()
        folder_id = folder.get('id')
        
        # 1. שמירת HTML כקובץ
        with open("index.html", "w", encoding="utf-8") as f: f.write(response.text)
        upload_to_drive("index.html", folder_id)
        
        # 2. איסוף כל סוגי הקישורים לתמונות
        image_links = set()
        for img in soup.find_all(['img', 'source']):
            # בדיקת כל המקורות האפשריים
            links = [img.get('src'), img.get('data-src'), img.get('data-lazy-src')]
            srcset = img.get('srcset')
            
            for l in links:
                if l: image_links.add(l)
            if srcset:
                for s in srcset.split(','):
                    image_links.add(s.strip().split(' ')[0])

        # הורדה והעלאה של התמונות
        for link in image_links:
            # תיקון נתיבים יחסיים
            if link.startswith('//'): link = "https:" + link
            elif link.startswith('/'): link = url.rstrip('/') + link
            
            if link.startswith('http'):
                try:
                    img_resp = requests.get(link, timeout=10)
                    if img_resp.status_code == 200:
                        fname = link.split('/')[-1].split('?')[0][-20:]
                        if not fname.lower().endswith(('.jpg', '.jpeg', '.png', '.gif', '.webp')): fname += ".jpg"
                        with open(fname, 'wb') as f: f.write(img_resp.content)
                        upload_to_drive(fname, folder_id)
                except: continue
        
        # סימון בגיליון
        sheets_service.spreadsheets().values().update(spreadsheetId=SPREADSHEET_ID, range=f'C{row_index}', valueInputOption='RAW', body={'values': [['DONE']]}).execute()
    except Exception as e: 
        print(f"Error processing {url}: {e}")

# ריצה על הגיליון
sheet = sheets_service.spreadsheets().values().get(spreadsheetId=SPREADSHEET_ID, range='B2:C100').execute()
values = sheet.get('values', [])
for i, row in enumerate(values):
    if len(row) < 2 or row[1] != 'DONE':
        process_url(row[0], i + 2)
