import os
import json
import requests
from bs4 import BeautifulSoup
from googleapiclient.discovery import build
from google.oauth2 import service_account
from googleapiclient.http import MediaFileUpload

# הגדרות מ-Secrets
SERVICE_ACCOUNT_INFO = json.loads(os.environ['GCP_SA_KEY'])
SPREADSHEET_ID = os.environ['SPREADSHEET_ID']
FOLDER_ID = os.environ['FOLDER_ID']

# חיבור ל-API
creds = service_account.Credentials.from_service_account_info(SERVICE_ACCOUNT_INFO, scopes=['https://www.googleapis.com/auth/drive', 'https://www.googleapis.com/auth/spreadsheets.readonly'])
drive_service = build('drive', 'v3', credentials=creds)
sheets_service = build('sheets', 'v4', credentials=creds)

def download_and_upload(url):
    response = requests.get(url)
    soup = BeautifulSoup(response.text, 'html.parser')
    
    # הורדת תמונות
    for img in soup.find_all('img'):
        img_url = img.get('src')
        if img_url and img_url.startswith('http'):
            img_data = requests.get(img_url).content
            filename = img_url.split('/')[-1].split('?')[0]
            with open(filename, 'wb') as f: f.write(img_data)
            
            # העלאה לדרייב
            file_metadata = {'name': filename, 'parents': [FOLDER_ID]}
            media = MediaFileUpload(filename)
            drive_service.files().create(body=file_metadata, media_body=media).execute()
            os.remove(filename)

# קריאת הקישורים מהגיליון (עמודה C)
sheet = sheets_service.spreadsheets().values().get(spreadsheetId=SPREADSHEET_ID, range='Sheet1!C2:C100').execute()
for row in sheet.get('values', []):
    download_and_upload(row[0])
