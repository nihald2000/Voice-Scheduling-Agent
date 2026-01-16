"""
Google Calendar Service with OAuth 2.0
Handles calendar operations including meetings, events, and reminders.
"""

import os
import json
import logging
from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta
import base64

from google.oauth2 import service_account
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
import pickle

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class CalendarService:
    """Google Calendar service for scheduling and event management."""
    
    SCOPES = [
        'https://www.googleapis.com/auth/calendar',
        'https://www.googleapis.com/auth/calendar.events'
    ]
    
    def __init__(
        self,
        credentials_path: Optional[str] = None,
        token_path: Optional[str] = "token.pickle",
        calendar_id: str = "primary"
    ):
        """
        Initialize Google Calendar service.
        
        Args:
            credentials_path: Path to OAuth credentials JSON file
            token_path: Path to save OAuth token
            calendar_id: Calendar ID to use (default: 'primary')
        """
        self.credentials_path = credentials_path or os.getenv("GOOGLE_CREDENTIALS_PATH")
        self.token_path = token_path
        self.calendar_id = calendar_id
        self.service = None
        
        # Initialize service
        self._initialize_service()
    
    def _initialize_service(self):
        """Initialize Google Calendar API service with authentication."""
        creds = None
        
        # Try multiple authentication methods
        try:
            # Method 1: Service Account (for server-to-server)
            creds = self._get_service_account_creds()
        except Exception as e:
            logger.debug(f"Service account auth failed: {e}")
        
        if not creds:
            # Method 2: OAuth 2.0 (for user authentication)
            creds = self._get_oauth_creds()
        
        if not creds:
            raise ValueError(
                "Could not authenticate with Google Calendar. "
                "Please set GOOGLE_CREDENTIALS_PATH or provide credentials."
            )
        
        # Build service
        self.service = build('calendar', 'v3', credentials=creds)
        logger.info("Google Calendar service initialized successfully")
    
    def _get_service_account_creds(self) -> Optional[Credentials]:
        """Get credentials from service account (multiple sources)."""
        
        # Helper to load from dict
        def load_from_dict(info):
            try:
                return service_account.Credentials.from_service_account_info(
                    info, scopes=self.SCOPES
                )
            except Exception as e:
                logger.debug(f"Error creating credentials from dict: {e}")
                return None
        
        # 1. Try local file
        if self.credentials_path and os.path.exists(self.credentials_path):
            logger.info(f"Loading credentials from {self.credentials_path}")
            return service_account.Credentials.from_service_account_file(
                self.credentials_path, scopes=self.SCOPES
            )
        
        # 2. Try environment variables
        sources = [
            ('GOOGLE_CREDENTIALS_BASE64', os.getenv('GOOGLE_CREDENTIALS_BASE64')),
            ('GOOGLE_CREDENTIALS_JSON', os.getenv('GOOGLE_CREDENTIALS_JSON')),
            ('GOOGLE_APPLICATION_CREDENTIALS', os.getenv('GOOGLE_APPLICATION_CREDENTIALS')),
        ]
        
        for var_name, content in sources:
            if not content:
                continue
            
            # Try as file path
            if os.path.exists(content):
                try:
                    return service_account.Credentials.from_service_account_file(
                        content, scopes=self.SCOPES
                    )
                except:
                    pass
            
            # Try as base64
            try:
                decoded = base64.b64decode(content)
                info = json.loads(decoded)
                creds = load_from_dict(info)
                if creds:
                    return creds
            except:
                pass
            
            # Try as raw JSON
            try:
                info = json.loads(content)
                creds = load_from_dict(info)
                if creds:
                    return creds
            except:
                pass
        
        return None
    
    def _get_oauth_creds(self) -> Optional[Credentials]:
        """Get credentials using OAuth 2.0 flow."""
        creds = None
        
        # Load saved token if exists
        if os.path.exists(self.token_path):
            with open(self.token_path, 'rb') as token:
                creds = pickle.load(token)
        
        # Refresh or get new credentials
        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                creds.refresh(Request())
            elif self.credentials_path and os.path.exists(self.credentials_path):
                flow = InstalledAppFlow.from_client_secrets_file(
                    self.credentials_path, self.SCOPES
                )
                creds = flow.run_local_server(port=0)
            else:
                return None
            
            # Save token
            with open(self.token_path, 'wb') as token:
                pickle.dump(creds, token)
        
        return creds
    
    def schedule_meeting(
        self,
        title: str,
        start_datetime: str,
        end_datetime: str,
        description: Optional[str] = None,
        attendees: Optional[List[str]] = None,
        location: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Schedule a new meeting/event.
        
        Args:
            title: Event title
            start_datetime: Start time (ISO format or datetime object)
            end_datetime: End time (ISO format or datetime object)
            description: Event description
            attendees: List of attendee email addresses
            location: Meeting location or video link
            
        Returns:
            Created event details
        """
        logger.info(f"Scheduling meeting: {title}")
        
        # Parse datetimes
        if isinstance(start_datetime, str):
            start_dt = datetime.fromisoformat(start_datetime.replace('Z', '+00:00'))
        else:
            start_dt = start_datetime
        
        if isinstance(end_datetime, str):
            end_dt = datetime.fromisoformat(end_datetime.replace('Z', '+00:00'))
        else:
            end_dt = end_datetime
        
        # Build event
        event = {
            'summary': title,
            'start': {
                'dateTime': start_dt.isoformat(),
                'timeZone': 'UTC',
            },
            'end': {
                'dateTime': end_dt.isoformat(),
                'timeZone': 'UTC',
            },
        }
        
        if description:
            event['description'] = description
        
        if location:
            event['location'] = location
        
        if attendees:
            event['attendees'] = [{'email': email} for email in attendees]
        
        try:
            # Create event
            created_event = self.service.events().insert(
                calendarId=self.calendar_id,
                body=event,
                sendUpdates='all' if attendees else 'none'
            ).execute()
            
            logger.info(f"Meeting scheduled successfully: {created_event['id']}")
            
            return {
                'id': created_event['id'],
                'title': created_event['summary'],
                'start': created_event['start']['dateTime'],
                'end': created_event['end']['dateTime'],
                'link': created_event.get('htmlLink'),
                'status': 'success'
            }
            
        except Exception as e:
            logger.error(f"Failed to schedule meeting: {e}")
            raise
    
    def set_reminder(
        self,
        title: str,
        reminder_datetime: str,
        description: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Set a reminder (creates a short event).
        
        Args:
            title: Reminder title
            reminder_datetime: When to be reminded (ISO format)
            description: Additional details
            
        Returns:
            Created reminder details
        """
        logger.info(f"Setting reminder: {title}")
        
        # Parse datetime
        if isinstance(reminder_datetime, str):
            reminder_dt = datetime.fromisoformat(reminder_datetime.replace('Z', '+00:00'))
        else:
            reminder_dt = reminder_datetime
        
        # Create 15-minute event for reminder
        end_dt = reminder_dt + timedelta(minutes=15)
        
        return self.schedule_meeting(
            title=f"⏰ Reminder: {title}",
            start_datetime=reminder_dt,
            end_datetime=end_dt,
            description=description
        )
    
    def list_events(
        self,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        max_results: int = 10
    ) -> List[Dict[str, Any]]:
        """
        List upcoming events.
        
        Args:
            start_date: Start date (YYYY-MM-DD) or None for today
            end_date: End date (YYYY-MM-DD) or None for 7 days later
            max_results: Maximum number of events to return
            
        Returns:
            List of events
        """
        logger.info("Listing calendar events")
        
        # Set default date range
        if start_date is None:
            time_min = datetime.utcnow()
        else:
            time_min = datetime.fromisoformat(start_date)
        
        if end_date is None:
            time_max = time_min + timedelta(days=7)
        else:
            time_max = datetime.fromisoformat(end_date)
        
        try:
            # Fetch events
            events_result = self.service.events().list(
                calendarId=self.calendar_id,
                timeMin=time_min.isoformat() + 'Z',
                timeMax=time_max.isoformat() + 'Z',
                maxResults=max_results,
                singleEvents=True,
                orderBy='startTime'
            ).execute()
            
            events = events_result.get('items', [])
            
            # Format events
            formatted_events = []
            for event in events:
                start = event['start'].get('dateTime', event['start'].get('date'))
                formatted_events.append({
                    'id': event['id'],
                    'title': event.get('summary', 'No Title'),
                    'start': start,
                    'end': event['end'].get('dateTime', event['end'].get('date')),
                    'location': event.get('location', ''),
                    'description': event.get('description', ''),
                    'link': event.get('htmlLink')
                })
            
            logger.info(f"Found {len(formatted_events)} events")
            return formatted_events
            
        except Exception as e:
            logger.error(f"Failed to list events: {e}")
            raise
    
    def cancel_event(
        self,
        event_id: Optional[str] = None,
        event_title: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Cancel/delete an event.
        
        Args:
            event_id: Event ID to delete
            event_title: Event title to search for (if no ID provided)
            
        Returns:
            Deletion status
        """
        # If no ID, search by title
        if not event_id and event_title:
            events = self.list_events(max_results=50)
            matching = [e for e in events if event_title.lower() in e['title'].lower()]
            
            if not matching:
                return {
                    'status': 'error',
                    'message': f'No event found with title: {event_title}'
                }
            
            if len(matching) > 1:
                return {
                    'status': 'error',
                    'message': f'Multiple events found. Please specify which one.',
                    'matches': [e['title'] for e in matching]
                }
            
            event_id = matching[0]['id']
        
        if not event_id:
            return {
                'status': 'error',
                'message': 'Event ID or title required'
            }
        
        try:
            logger.info(f"Canceling event: {event_id}")
            
            self.service.events().delete(
                calendarId=self.calendar_id,
                eventId=event_id
            ).execute()
            
            logger.info("Event canceled successfully")
            
            return {
                'status': 'success',
                'message': 'Event canceled successfully',
                'event_id': event_id
            }
            
        except Exception as e:
            logger.error(f"Failed to cancel event: {e}")
            return {
                'status': 'error',
                'message': str(e)
            }


# Global instance for reuse
_calendar_instance: Optional[CalendarService] = None


def get_calendar_service(
    credentials_path: Optional[str] = None,
    calendar_id: str = "primary"
) -> CalendarService:
    """
    Get or create Calendar service instance (singleton pattern).
    
    Args:
        credentials_path: Path to credentials file
        calendar_id: Calendar ID to use
        
    Returns:
        CalendarService instance
    """
    global _calendar_instance
    
    if _calendar_instance is None:
        _calendar_instance = CalendarService(
            credentials_path=credentials_path,
            calendar_id=calendar_id
        )
    
    return _calendar_instance


if __name__ == "__main__":
    # Test the service
    try:
        calendar = get_calendar_service()
        print("Calendar Service initialized successfully!")
        print(f"Calendar ID: {calendar.calendar_id}")
        
        # List upcoming events
        events = calendar.list_events(max_results=5)
        print(f"\nUpcoming events: {len(events)}")
        for event in events:
            print(f"  - {event['title']} at {event['start']}")
            
    except Exception as e:
        print(f"Error: {e}")
        print("Please configure Google Calendar credentials")
