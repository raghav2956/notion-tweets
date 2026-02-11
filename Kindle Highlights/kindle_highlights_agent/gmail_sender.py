import os
import base64
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials as UserCredentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build


SCOPES = ['https://www.googleapis.com/auth/gmail.send']


def get_gmail_service():
    """Get authenticated Gmail service.
    
    Uses OAuth2 flow with cached credentials in token.json.
    """
    creds = None
    
    if os.path.exists('token.json'):
        creds = UserCredentials.from_authorized_user_file('token.json', SCOPES)
    
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file('credentials.json', SCOPES)
            creds = flow.run_local_server(port=0)
        
        # Save credentials for next time
        with open('token.json', 'w') as token:
            token.write(creds.to_json())
    
    return build('gmail', 'v1', credentials=creds)


def send_email(to_email, subject, html_body, sender_email=None):
    """Send an email via Gmail API.
    
    Args:
        to_email: recipient email address
        subject: email subject
        html_body: HTML content of email
        sender_email: sender address (if None, uses authenticated user)
    
    Returns:
        message id on success, None on failure
    """
    try:
        service = get_gmail_service()
        
        message = MIMEMultipart('alternative')
        message['to'] = to_email
        message['subject'] = subject
        
        # Attach HTML part
        msg_html = MIMEText(html_body, 'html')
        message.attach(msg_html)
        
        raw_message = base64.urlsafe_b64encode(message.as_bytes()).decode()
        send_message = {'raw': raw_message}
        
        result = service.users().messages().send(userId='me', body=send_message).execute()
        return result.get('id')
    
    except Exception as e:
        print(f"Error sending email: {e}")
        return None


def format_clusters_as_html(book_title, author, clusters):
    """Format organized highlights as HTML email.
    
    Args:
        book_title: title of the book
        author: author of the book
        clusters: list of cluster dicts with 'theme' and 'highlights'
    
    Returns:
        HTML string suitable for email
    """
    html_parts = [
        f"<h1>{book_title}</h1>",
        f"<p><em>by {author}</em></p>" if author else "",
        "<hr />",
    ]
    
    for i, cluster in enumerate(clusters, 1):
        html_parts.append(f"<h2>Theme {i}: {cluster['theme']}</h2>")
        for h in cluster['highlights']:
            html_parts.append(f"<blockquote><p>{h['text']}</p></blockquote>")
    
    html_body = f"""
    <html>
        <body style="font-family: Arial, sans-serif; line-height: 1.6;">
            {chr(10).join(html_parts)}
        </body>
    </html>
    """
    return html_body
