"""Send WhatsApp messages via Twilio."""
import os

from twilio.rest import Client

# Twilio sandbox default (change to your approved sender for production)
DEFAULT_FROM = 'whatsapp:+14155238886'


def send_whatsapp(message: str, to_number: str) -> None:
    account_sid = os.environ['TWILIO_ACCOUNT_SID']
    auth_token = os.environ['TWILIO_AUTH_TOKEN']
    from_number = os.environ.get('TWILIO_WHATSAPP_FROM', DEFAULT_FROM)

    if not from_number.startswith('whatsapp:'):
        from_number = f'whatsapp:{from_number}'
    if not to_number.startswith('whatsapp:'):
        to_number = f'whatsapp:{to_number}'

    client = Client(account_sid, auth_token)

    # Twilio auto-splits long messages; 1500 chars per chunk keeps formatting clean
    chunk_size = 1500
    if len(message) <= chunk_size:
        client.messages.create(body=message, from_=from_number, to=to_number)
        return

    chunks = []
    lines = message.split('\n')
    current = ''
    for line in lines:
        candidate = current + line + '\n'
        if len(candidate) > chunk_size and current:
            chunks.append(current.rstrip())
            current = line + '\n'
        else:
            current = candidate
    if current.strip():
        chunks.append(current.rstrip())

    for chunk in chunks:
        client.messages.create(body=chunk, from_=from_number, to=to_number)
