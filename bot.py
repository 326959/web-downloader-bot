import os
import json
import requests
from bs4 import BeautifulSoup
from googleapiclient.discovery import build
from google.oauth2 import service_account
from googleapiclient.http import MediaFileUpload

# טעינת הגדרות מהסביבה
SERVICE_ACCOUNT_INFO = json.loads(os.environ['GCP_SA_KEY'])
SPREADSHEET_ID = os.environ['SPREADSHEET_ID']
PARENT_FOLDER_ID = os.environ['FOLDER_ID']

creds = service_account.Credentials.from_service_account_info(SERVICE_ACCOUNT_INFO, scopes=['https://www.googleapis.com/auth/drive', 'https://www.googleapis.com/auth/spreadsheets'])
drive_service = build('drive', 'v3', credentials=creds)
sheets_service = build('sheets', 'v4', credentials=creds)

def process_url(url, row_index):
    try:
        response = requests.get(url, timeout=10)
        soup = BeautifulSoup(response.text, 'html.parser')
        
        # יצירת תיקייה בדרייב בשם האתר
        folder_metadata = {'name': url.split('//')[-1], 'parents': [PARENT_FOLDER_ID], 'mimeType': 'application/vnd.google-apps.folder'}
        folder = drive_service.files().create(body=folder_metadata, fields='id').execute()
        folder_id = folder.get('id')
        
        # איסוף והורדת תמונות
        for img in soup.find_all('img'):
            img_url = img.get('src')
            if img_url and img_url.startswith('http'):
                img_data = requests.get(img_url).content
                filename = img_url.split('/')[-1].split('?')[0]
                with open(filename, 'wb') as f: f.write(img_data)
                
                # העלאה
                media = MediaFileUpload(filename)
                drive_service.files().create(body={'name': filename, 'parents': [folder_id]}, media_body=media).execute()
                os.remove(filename)
        
        # עדכון הגיליון כ-DONE
        sheets_service.spreadsheets().values().update(spreadsheetId=SPREADSHEET_ID, range=f'Sheet1!D{row_index}', valueInputOption='RAW', body={'values': [['DONE']]}).execute()
    except Exception as e:
        print(f"Error processing {url}: {e}")

# ריצה על שורות לא מטופלות
sheet = sheets_service.spreadsheets().values().get(spreadsheetId=SPREADSHEET_ID, range='Sheet1!C2:D100').execute()
for i, row in enumerate(sheet.get('values', [])):
    if len(row) < 2 or row[1] != 'DONE':
        process_url(row[0], i + 2)
