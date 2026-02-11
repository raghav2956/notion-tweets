import os
import re
from slack_bolt import App
from slack_bolt.adapter.socket_mode import SocketModeHandler
from dotenv import load_dotenv
from .parsers import parse_clippings, parse_amazon_notebook_html
from .organizer import organize_and_summarize
from .gmail_sender import send_email, format_clusters_as_html

load_dotenv()

app = App(token=os.environ.get("SLACK_BOT_TOKEN"))


@app.message("organize")
def handle_organize_request(message, say, client):
    """Handle 'organize' message from user.
    
    Expected format: organize /path/to/file [num_clusters] recipient@gmail.com
    """
    try:
        text = message.get('text', '')
        
        # Parse command: organize /path num_clusters email
        parts = text.split()
        if len(parts) < 3:
            say("Usage: organize /path/to/clippings.txt [num_clusters] recipient@email.com")
            return
        
        file_path = parts[1]
        num_clusters = 5
        recipient = parts[-1]
        
        # Try to parse num_clusters if provided
        if len(parts) > 3:
            try:
                num_clusters = int(parts[2])
            except ValueError:
                pass
        
        # Validate inputs
        if not os.path.exists(file_path):
            say(f"File not found: {file_path}")
            return
        
        if '@' not in recipient:
            say("Invalid recipient email address")
            return
        
        # Parse file
        if file_path.endswith('.txt'):
            highlights = parse_clippings(file_path)
        elif file_path.endswith('.html'):
            highlights = parse_amazon_notebook_html(file_path)
        else:
            say("Unsupported file type (use .txt or .html)")
            return
        
        if not highlights:
            say("No highlights found in the file")
            return
        
        # Organize
        say(f"Processing {len(highlights)} highlights into {num_clusters} themes...")
        clusters = organize_and_summarize(highlights, n_clusters=num_clusters)
        
        # Get book info from first highlight
        book_title = highlights[0].get('book', 'Unknown')
        author = highlights[0].get('author', '')
        
        # Send email
        html_body = format_clusters_as_html(book_title, author, clusters)
        subject = f"Kindle Highlights: {book_title}"
        
        msg_id = send_email(recipient, subject, html_body)
        
        if msg_id:
            summary = "\n".join([f"Theme {i}: {c['theme']} ({len(c['highlights'])} highlights)" 
                                for i, c in enumerate(clusters, 1)])
            say(f"✓ Email sent to {recipient}\n\n{summary}")
        else:
            say("Error sending email. Check logs.")
    
    except Exception as e:
        say(f"Error: {str(e)}")
        print(f"Exception in organize handler: {e}")


@app.message("help")
def handle_help(message, say):
    """Show help message."""
    say("""
Kindle Highlights Agent

Commands:
  organize /path/to/file [num_clusters] recipient@email.com
    - Organize highlights from a file into themes and email them
    
Example:
  organize /Users/me/My\ Clippings.txt 5 me@gmail.com
    """)


def start_slack_bot():
    """Start the Slack bot in Socket Mode."""
    handler = SocketModeHandler(app, os.environ.get("SLACK_APP_TOKEN"))
    handler.start()


if __name__ == "__main__":
    start_slack_bot()
