from google_auth_oauthlib.flow import InstalledAppFlow
import pickle
import os

# הקובץ שהעלית
CLIENT_SECRET_FILE = 'client_secret.json'

flow = InstalledAppFlow.from_client_secrets_file(
    CLIENT_SECRET_FILE, 
    scopes=['https://www.googleapis.com/auth/drive', 'https://www.googleapis.com/auth/spreadsheets']
)

# ב-GitHub Actions אי אפשר לפתוח דפדפן, לכן אנחנו רק יוצרים את ה-flow
# אבל נשתמש בזה כדי לוודא שהקובץ תקין
print("Client secret loaded successfully.")
