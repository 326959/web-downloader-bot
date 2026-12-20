import os
import json
import requests
from bs4 import BeautifulSoup
from googleapiclient.discovery import build
from google.oauth2 import service_account
from googleapiclient.http import MediaFileUpload

# טעינת הגדרות
SERVICE_ACCOUNT_INFO = json.loads(os.environ['GCP_SA_KEY'])
SPREADSHEET_ID = os.environ['SPREADSHEET_ID']
PARENT_FOLDER_ID = os.environ['FOLDER_ID']

creds = service_account.Credentials.from_service_account_info(SERVICE_ACCOUNT_INFO, scopes=['https://www.googleapis.com/auth/drive', 'https://www.googleapis.com/auth/spreadsheets'])
drive_service = build('drive', 'v3', credentials=creds)
sheets_service = build('sheets', 'v4', credentials=creds)

def upload_to_drive(filename, folder_id):
    media = MediaFileUpload(filename)
    drive_service.files().create(body={'name': filename, 'parents': [folder_id]}, media_body=media).execute()
    os.remove(filename)

def process_url(url, row_index):
    try:
        response = requests.get(url, timeout=20)
        soup = BeautifulSoup(response.text, 'html.parser')
        
        # יצירת תיקייה בשם האתר
        folder_name = url.split('//')[-1].replace('/', '_')[:30]
        folder = drive_service.files().create(body={'name': folder_name, 'parents': [PARENT_FOLDER_ID], 'mimeType': 'application/vnd.google-apps.folder'}, fields='id').execute()
        folder_id = folder.get('id')
        
        # 1. שמירת HTML
        with open("index.html", "w", encoding="utf-8") as f: f.write(response.text)
        upload_to_drive("index.html", folder_id)
        
        # 2. איסוף תמונות וסרטונים
        for tag in soup.find_all(['img', 'video', 'source']):
            link = tag.get('src') or tag.get('data-src')
            if link and link.startswith('http'):
                try:
                    content = requests.get(link, timeout=10).content
                    fname = link.split('/')[-1].split('?')[0][-20:]
                    with open(fname, 'wb') as f: f.write(content)
                    upload_to_drive(fname, folder_id)
                except: continue
        
        # עדכון הגיליון בעמודה C
        sheets_service.spreadsheets().values().update(spreadsheetId=SPREADSHEET_ID, range=f'Sheet1!C{row_index}', valueInputOption='RAW', body={'values': [['DONE']]}).execute()
    except Exception as e: print(f"Error: {e}")

# ריצה: מחפש ב-B, כותב ב-C
sheet = sheets_service.spreadsheets().values().get(spreadsheetId=SPREADSHEET_ID, range='Sheet1!B2:C100').execute()
for i, row in enumerate(sheet.get('values', [])):
    if len(row) < 2 or row[1] != 'DONE':
        process_url(row[0], i + 2)
