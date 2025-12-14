import gradio as gr
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
import uvicorn
import os
import json
from datetime import datetime
from dotenv import load_dotenv
from calendar_integration import create_calendar_event, initialize_calendar, get_busy_slots

# Load environment variables from .env file
load_dotenv()

# Initialize FastAPI
app = FastAPI()

# Store conversation logs
conversation_logs = []

@app.post("/webhook")
async def elevenlabs_webhook(request: Request):
    """
    Webhook endpoint that ElevenLabs agent calls to create calendar events
    """
    try:
        data = await request.json()
        print(f"📥 Received webhook data: {json.dumps(data, indent=2)}")
        
        # ElevenLabs sends function parameters in different formats
        # Handle both direct parameters and nested format
        if "parameters" in data:
            params = data["parameters"]
        elif "tool_calls" in data:
            params = data["tool_calls"][0]["parameters"]
        else:
            params = data
        
        # Extract booking details
        name = params.get("name", "Guest")
        date = params.get("date")
        time = params.get("time")
        title = params.get("title", "Meeting")
        
        print(f"📋 Extracted: name={name}, date={date}, time={time}, title={title}")
        
        # Validate required fields
        if not date or not time:
            error_msg = "Missing required date or time information"
            print(f"❌ {error_msg}")
            return JSONResponse({
                "success": False,
                "message": error_msg
            })
        
        # Create the calendar event
        event_result = create_calendar_event(
            name=name,
            date=date,
            time=time,
            title=title
        )
        
        if event_result["success"]:
            # Log successful booking
            log_entry = {
                "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "name": name,
                "date": date,
                "time": time,
                "title": title,
                "event_link": event_result["event_link"]
            }
            conversation_logs.append(log_entry)
            print(f"✅ Event created successfully!")
            
            return JSONResponse({
                "success": True,
                "message": f"Perfect! I've created '{title}' for {date} at {time}. Check your Google Calendar!",
                "event_link": event_result["event_link"]
            })
        else:
            error_msg = event_result.get("error", "Unknown error")
            print(f"❌ Failed to create event: {error_msg}")
            return JSONResponse({
                "success": False,
                "message": f"Sorry, I couldn't create the event. Error: {error_msg}"
            })
            
    except Exception as e:
        print(f"❌ Webhook error: {str(e)}")
        import traceback
        traceback.print_exc()
        return JSONResponse({
            "success": False,
            "message": f"An error occurred: {str(e)}"
        })


@app.post("/webhook/check-availability")
async def check_availability_webhook(request: Request):
    """
    Webhook endpoint to check calendar availability
    """
    try:
        data = await request.json()
        print(f"🔍 Received availability check: {json.dumps(data, indent=2)}")
        
        # ElevenLabs logic to extract parameters
        if "parameters" in data:
            params = data["parameters"]
        elif "tool_calls" in data:
            params = data["tool_calls"][0]["parameters"]
        else:
            params = data
            
        date_str = params.get("date")
        
        if not date_str:
            return JSONResponse({
                "success": False,
                "message": "Please provide a date to check."
            })
            
        # Get busy slots
        result = get_busy_slots(date_str)
        
        return JSONResponse({
            "success": True,
            "message": result
        })
        
    except Exception as e:
        print(f"❌ Availability check error: {str(e)}")
        return JSONResponse({
            "success": False,
            "message": f"Error checking availability: {str(e)}"
        })

@app.get("/api")
async def root():
    """Health check endpoint"""
    return {
        "status": "✅ Voice Scheduling Agent is running!",
        "endpoints": {
            "webhook": "/webhook",
            "logs": "/logs",
            "health": "/api"
        }
    }

@app.get("/logs")
async def get_logs():
    """Get recent conversation logs"""
    return {
        "total_bookings": len(conversation_logs),
        "recent_logs": conversation_logs[-10:]  # Last 10 bookings
    }

@app.get("/health")
async def health_check():
    """Detailed health check"""
    return {
        "status": "healthy",
        "calendar_initialized": True,
        "total_bookings": len(conversation_logs),
        "environment": "HuggingFace Spaces"
    }


# Create Gradio Interface
def create_gradio_interface():
    """
    Create a "Command Center" style UI for the autonomous agent.
    - Top: ElevenLabs Widget for voice interaction
    - Bottom: Real-time Live Booking Monitor
    - Auto-polling for new bookings
    """
    
    # Get agent ID from environment
    agent_id = os.getenv("ELEVENLABS_AGENT_ID", "")
    
    with gr.Blocks(
        theme=gr.themes.Soft(
            primary_hue="indigo",
            neutral_hue="slate",
        ),
        title="Voice Scheduling Agent",
        css="""
        /* Modern Dark Theme Command Center */
        .gradio-container {
            background: linear-gradient(135deg, #0f172a 0%, #1e293b 100%) !important;
            min-height: 100vh;
        }
        
        /* Header styling */
        .header-container {
            text-align: center;
            padding: 40px 20px;
            background: rgba(255, 255, 255, 0.03);
            border-bottom: 1px solid rgba(255, 255, 255, 0.05);
            margin-bottom: 40px;
        }
        
        .app-title {
            color: #f8fafc;
            font-size: 2.5rem;
            font-weight: 800;
            background: linear-gradient(to right, #818cf8, #c084fc);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
            margin-bottom: 10px;
        }
        
        .app-subtitle {
            color: #94a3b8;
            font-size: 1.1rem;
            font-weight: 400;
        }

        /* Widget Section */
        .widget-section {
            display: flex;
            justify-content: center;
            margin-bottom: 50px;
        }

        .widget-card {
            background: rgba(30, 41, 59, 0.7);
            border: 1px solid rgba(148, 163, 184, 0.1);
            border-radius: 20px;
            padding: 30px;
            width: 100%;
            max-width: 500px;
            box-shadow: 0 10px 40px -10px rgba(0, 0, 0, 0.5);
            backdrop-filter: blur(10px);
            text-align: center;
        }

        .widget-status {
            color: #4ade80;
            font-size: 0.9rem;
            margin-bottom: 20px;
            display: flex;
            align-items: center;
            justify-content: center;
            gap: 8px;
        }

        .pulse-dot {
            width: 8px;
            height: 8px;
            background-color: #4ade80;
            border-radius: 50%;
            animation: pulse 2s infinite;
        }
        
        @keyframes pulse {
            0% { box-shadow: 0 0 0 0 rgba(74, 222, 128, 0.7); }
            70% { box-shadow: 0 0 0 10px rgba(74, 222, 128, 0); }
            100% { box-shadow: 0 0 0 0 rgba(74, 222, 128, 0); }
        }

        /* Logs Section */
        .monitor-section {
            max-width: 1000px;
            margin: 0 auto;
            padding: 20px;
        }

        .monitor-header {
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 20px;
            color: #e2e8f0;
            border-bottom: 2px solid rgba(255, 255, 255, 0.1);
            padding-bottom: 10px;
        }

        .log-display textarea {
            background-color: rgba(15, 23, 42, 0.8) !important;
            border: 1px solid rgba(148, 163, 184, 0.2) !important;
            color: #60a5fa !important;
            font-family: 'Fira Code', 'Courier New', monospace;
            font-size: 0.95rem;
            line-height: 1.6;
            border-radius: 12px;
        }
        
        footer { visibility: hidden; }
        """
    ) as demo:
        
        with gr.Column(elem_classes=["header-container"]):
            gr.Markdown(
                """
                # 🎙️ Voice Scheduling Agent
                <div class="app-subtitle">Autonomous AI Receptionist & Booking System</div>
                """
            )

        if agent_id:
            # Widget Section
            with gr.Row(elem_classes=["widget-section"]):
                gr.HTML(
                    f"""
                    <div class="widget-card">
                        <div class="widget-status">
                            <div class="pulse-dot"></div>
                            <span>Agent is Online & Listening</span>
                        </div>
                        <div style="font-size: 1rem; color: #cbd5e1; margin-bottom: 25px;">
                            Click the widget below to start a conversation. <br>
                            I will automatically extract details and book your meeting.
                        </div>
                        <elevenlabs-convai agent-id="{agent_id}"></elevenlabs-convai>
                        <script src="https://elevenlabs.io/convai-widget/index.js" async type="text/javascript"></script>
                    </div>
                    """
                )

            # Monitor Section
            with gr.Column(elem_classes=["monitor-section"]):
                with gr.Row(elem_classes=["monitor-header"]):
                    gr.Markdown("### 📡 Live Booking Monitor")
                
                # We'll use a TextArea to show a "Console Log" feed
                log_feed = gr.TextArea(
                    label="System Activity Log",
                    placeholder="Waiting for incoming bookings...",
                    lines=15,
                    max_lines=20,
                    interactive=False,
                    elem_classes=["log-display"]
                )
                
                # Stats
                with gr.Row():
                    total_bookings = gr.Number(value=0, label="Total Bookings", interactive=False)
                    last_update = gr.Textbox(value="-", label="Last Update", interactive=False)

            # Auto-polling mechanism
            timer = gr.Timer(3.0) # Check every 3 seconds

            def fetch_logs():
                try:
                    current_count = len(conversation_logs)
                    
                    if current_count == 0:
                        return "Use the widget above to make your first booking...", 0, datetime.now().strftime("%H:%M:%S")

                    # Format logs into a readable stream
                    log_text = ""
                    for i, log in enumerate(reversed(conversation_logs)): # Newest first
                        log_text += f"[{log['timestamp']}] ✅ EVENT BOOKED\n"
                        log_text += f"   Guest: {log['name']}\n"
                        log_text += f"   When: {log['date']} at {log['time']}\n"
                        log_text += f"   Title: {log['title']}\n"
                        log_text += f"   Link: {log.get('event_link', '#')}\n"
                        log_text += "-" * 40 + "\n"
                    
                    return log_text, current_count, datetime.now().strftime("%H:%M:%S")
                except Exception as e:
                    return f"Error fetching logs: {str(e)}", 0, datetime.now().strftime("%H:%M:%S")

            timer.tick(
                fn=fetch_logs,
                outputs=[log_feed, total_bookings, last_update]
            )

        else:
            # Fallback if ID is missing
            gr.Markdown(
                """
                ## ⚠️ Configuration Missing
                
                The `ELEVENLABS_AGENT_ID` environment variable is not set.
                
                Please configure it in your environment (or `.env` file) to enable the autonomous agent.
                """
            )

    return demo


# Mount Gradio to FastAPI
gradio_app = create_gradio_interface()
app = gr.mount_gradio_app(app, gradio_app, path="/")


if __name__ == "__main__":
    print("=" * 60)
    print("🚀 Starting Voice Scheduling Agent (Autonomous Mode)")
    print("=" * 60)
    
    # Initialize calendar service
    print("\n📅 Initializing Google Calendar...")
    if initialize_calendar():
        print("✅ Calendar service ready!")
    else:
        print("⚠️  Calendar service initialization failed")
        print("Make sure credentials.json exists or GOOGLE_CREDENTIALS_BASE64 is set")
    
    # Show configuration
    print("\n🔧 Configuration:")
    print(f"   Agent ID: {'✅ Set' if os.getenv('ELEVENLABS_AGENT_ID') else '❌ Not set'}")
    
    # Check for credentials in all supported locations
    creds_found = (
        os.path.exists('credentials.json') or 
        os.getenv('GOOGLE_CREDENTIALS_BASE64') or 
        os.getenv('GOOGLE_APPLICATION_CREDENTIALS')
    )
    print(f"   Google Credentials: {'✅ Found' if creds_found else '❌ Not found'}")
    
    print("\n" + "=" * 60)
    print("🌐 Server starting...")
    print("   Local: http://localhost:7860")
    print("   Webhook: http://localhost:7860/webhook")
    print("=" * 60 + "\n")
    
    # Run the server
    uvicorn.run(app, host="127.0.0.1", port=7860)