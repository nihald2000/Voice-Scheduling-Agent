import gradio as gr
import asyncio
import os
import logging
import numpy as np
import wave
import tempfile
from datetime import datetime, timedelta
from typing import Optional, List, Dict, Tuple, Any
import json
import traceback

# Setup logging first
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Try to import services with error handling
SERVICES_AVAILABLE = True
IMPORT_ERRORS = []

try:
    from services.stt_service import STTService
except Exception as e:
    SERVICES_AVAILABLE = False
    IMPORT_ERRORS.append(f"STT Service: {str(e)}")
    logger.error(f"Failed to import STTService: {e}")
    STTService = None

try:
    from services.tts_service import TTSService
except Exception as e:
    SERVICES_AVAILABLE = False
    IMPORT_ERRORS.append(f"TTS Service: {str(e)}")
    logger.error(f"Failed to import TTSService: {e}")
    TTSService = None

try:
    from services.llm_service_openai import LLMService
except Exception as e:
    SERVICES_AVAILABLE = False
    IMPORT_ERRORS.append(f"LLM Service: {str(e)}")
    logger.error(f"Failed to import LLMService: {e}")
    LLMService = None

try:
    from services.calendar_service import CalendarService
except Exception as e:
    SERVICES_AVAILABLE = False
    IMPORT_ERRORS.append(f"Calendar Service: {str(e)}")
    logger.error(f"Failed to import CalendarService: {e}")
    CalendarService = None


def save_audio_file(audio_data: np.ndarray, sample_rate: int) -> str:
    """Save audio data to a temporary WAV file."""
    output_dir = os.path.join(os.path.dirname(__file__), "output")
    os.makedirs(output_dir, exist_ok=True)
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_path = os.path.join(output_dir, f"recording_{timestamp}.wav")
    
    # Convert to int16 for WAV format
    audio_int16 = (audio_data * 32767).astype(np.int16)
    
    # Write WAV file
    with wave.open(output_path, 'wb') as wf:
        wf.setnchannels(1)  # Mono
        wf.setsampwidth(2)  # 16-bit
        wf.setframerate(sample_rate)
        wf.writeframes(audio_int16.tobytes())
    
    logger.info(f"Audio saved to {output_path}")
    return output_path


class VoiceSchedulingAgent:
    """Main application class for the Voice Scheduling Agent."""
    
    def __init__(self):
        self.stt_service = None
        self.tts_service = None
        self.llm_service = None
        self.calendar_service = None
        self.conversation_history = []
        self.is_initialized = False
        
        # Try to initialize calendar service immediately
        if CalendarService is not None:
            try:
                self.calendar_service = CalendarService()
            except Exception as e:
                logger.error(f"Failed to initialize CalendarService: {e}")
        
    async def initialize_services(self, model_choice: str = "gpt-4-turbo") -> str:
        """Initialize all services asynchronously."""
        try:
            if self.is_initialized:
                return "✅ Services already initialized!"
                
            errors = []
            
            if STTService is not None:
                try:
                    self.stt_service = STTService()
                except Exception as e:
                    errors.append(f"STT: {str(e)}")
                    
            if TTSService is not None:
                try:
                    self.tts_service = TTSService()
                except Exception as e:
                    errors.append(f"TTS: {str(e)}")
                    
            if LLMService is not None:
                try:
                    self.llm_service = LLMService(model=model_choice)
                except Exception as e:
                    errors.append(f"LLM: {str(e)}")
            
            if errors:
                return f"⚠️ Partial initialization. Errors:\n" + "\n".join(errors)
            
            self.is_initialized = True
            return "✅ Services initialized successfully!"
        except Exception as e:
            return f"❌ Error initializing services: {str(e)}\n{traceback.format_exc()}"
    
    async def process_voice_input(
        self,
        audio_input,
        conversation_history_state: List[Dict]
    ) -> Tuple[str, str, str, List[Dict]]:
        """
        Process voice input through the full pipeline with tool calling support.
        
        Flow:
        1. Transcribe audio to text
        2. Send to Claude LLM
        3. If Claude requests tools:
           - Execute tools via calendar_service
           - Send results back to Claude
           - Get final response
        4. Synthesize response to speech
        5. Update conversation history
        
        Returns: (transcription, llm_response, audio_path, updated_history)
        """
        try:
            if audio_input is None:
                return "", "⚠️ Please record audio first.", "", conversation_history_state
            
            if not self.is_initialized:
                await self.initialize_services()
            
            # Step 1: Transcribe audio
            logger.info("Step 1: Transcribing audio...")
            if isinstance(audio_input, tuple):
                sample_rate, audio_data = audio_input
                audio_path = save_audio_file(audio_data, sample_rate)
            else:
                audio_path = audio_input
            
            # Run transcription in thread pool for async
            loop = asyncio.get_event_loop()
            transcription_result = await loop.run_in_executor(
                None,
                self.stt_service.transcribe,
                audio_path
            )
            
            transcription = transcription_result.get("text", "")
            
            if not transcription:
                return "", "❌ Failed to transcribe audio. Please try again.", "", conversation_history_state
            
            logger.info(f"Transcription: {transcription}")
            
            # Step 2: Process with Claude LLM
            logger.info("Step 2: Processing with Claude...")
            llm_result = await loop.run_in_executor(
                None,
                self.llm_service.process_message,
                transcription
            )
            
            # Step 3: Handle tool calls if any
            final_response_text = llm_result.get("text", "")
            
            if llm_result.get("tool_calls"):
                logger.info(f"Step 3: Executing {len(llm_result['tool_calls'])} tool(s)...")
                
                # Execute each tool call
                tool_results = []
                for tool_call in llm_result["tool_calls"]:
                    tool_name = tool_call["name"]
                    tool_input = tool_call["input"]
                    tool_id = tool_call["id"]
                    
                    logger.info(f"Executing tool: {tool_name} with input: {tool_input}")
                    
                    try:
                        # Execute the appropriate calendar service method
                        result = await self._execute_tool(tool_name, tool_input)
                        
                        tool_results.append({
                            "type": "tool_result",
                            "tool_use_id": tool_id,
                            "content": json.dumps(result)
                        })
                        
                        logger.info(f"Tool {tool_name} executed successfully")
                        
                    except Exception as tool_error:
                        logger.error(f"Tool {tool_name} failed: {tool_error}")
                        tool_results.append({
                            "type": "tool_result",
                            "tool_use_id": tool_id,
                            "content": json.dumps({
                                "status": "error",
                                "message": str(tool_error)
                            }),
                            "is_error": True
                        })
                
                # Step 4: Send tool results back to Claude for final response
                logger.info("Step 4: Getting final response from Claude...")
                final_result = await loop.run_in_executor(
                    None,
                    self.llm_service.submit_tool_results,
                    tool_results
                )
                
                final_response_text = final_result.get("text", "")
                
                # Check if Claude wants to call more tools (recursive handling)
                if final_result.get("tool_calls"):
                    logger.warning("Claude requested additional tool calls - using previous response")
                    # For simplicity, we'll use the response we have
                    # In production, you might want to handle multiple rounds
            
            if not final_response_text:
                final_response_text = "I've processed your request."
            
            logger.info(f"Final response: {final_response_text}")
            
            # Step 5: Generate TTS response
            logger.info("Step 5: Generating speech response...")
            
            # Create output directory if needed
            output_dir = os.path.join(os.path.dirname(__file__), "output")
            os.makedirs(output_dir, exist_ok=True)
            
            # Generate unique filename
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            tts_output_path = os.path.join(output_dir, f"response_{timestamp}.wav")
            
            # Synthesize speech
            tts_audio_path = await loop.run_in_executor(
                None,
                self.tts_service.synthesize,
                final_response_text,
                tts_output_path
            )
            
            # Step 6: Update conversation history
            conversation_history_state.append({
                "role": "user",
                "content": transcription,
                "timestamp": datetime.now().isoformat()
            })
            conversation_history_state.append({
                "role": "assistant",
                "content": final_response_text,
                "timestamp": datetime.now().isoformat()
            })
            
            logger.info("Voice processing complete!")
            return transcription, final_response_text, tts_audio_path, conversation_history_state
            
        except Exception as e:
            error_msg = f"❌ Error processing voice: {str(e)}"
            logger.error(error_msg)
            import traceback
            traceback.print_exc()
            return "", error_msg, "", conversation_history_state
    
    async def _execute_tool(self, tool_name: str, tool_input: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute a calendar tool based on name and input.
        
        Args:
            tool_name: Name of the tool to execute
            tool_input: Input parameters for the tool
            
        Returns:
            Tool execution result
        """
        loop = asyncio.get_event_loop()
        
        try:
            if tool_name == "schedule_meeting":
                # Use lambda to avoid argument unpacking issues
                def schedule_meeting_wrapper():
                    return self.calendar_service.schedule_meeting(
                        title=tool_input.get("title"),
                        start_datetime=tool_input.get("start_datetime"),
                        end_datetime=tool_input.get("end_datetime"),
                        description=tool_input.get("description"),
                        location=tool_input.get("location"),
                        attendees=tool_input.get("attendees")
                    )
                result = await loop.run_in_executor(None, schedule_meeting_wrapper)
                return result
                
            elif tool_name == "set_reminder":
                def set_reminder_wrapper():
                    return self.calendar_service.set_reminder(
                        title=tool_input.get("title"),
                        reminder_datetime=tool_input.get("reminder_datetime"),
                        description=tool_input.get("description")
                    )
                result = await loop.run_in_executor(None, set_reminder_wrapper)
                return result
                
            elif tool_name == "list_events":
                def list_events_wrapper():
                    return self.calendar_service.list_events(
                        start_date=tool_input.get("start_date"),
                        end_date=tool_input.get("end_date"),
                        max_results=tool_input.get("max_results", 10)
                    )
                result = await loop.run_in_executor(None, list_events_wrapper)
                return {"status": "success", "events": result}
                
            elif tool_name == "cancel_event":
                def cancel_event_wrapper():
                    return self.calendar_service.cancel_event(
                        event_id=tool_input.get("event_id"),
                        event_title=tool_input.get("event_title")
                    )
                result = await loop.run_in_executor(None, cancel_event_wrapper)
                return result
                
            else:
                return {
                    "status": "error",
                    "message": f"Unknown tool: {tool_name}"
                }
                
        except Exception as e:
            logger.error(f"Tool execution error: {e}")
            return {
                "status": "error",
                "message": f"Failed to execute {tool_name}: {str(e)}"
            }
    
    async def process_text_input(
        self,
        text_input: str,
        conversation_history_state: List[Dict]
    ) -> Tuple[str, List[Dict]]:
        """
        Process text input through the LLM with tool calling support.
        Returns: (llm_response, updated_history)
        """
        try:
            if not text_input.strip():
                return "Please enter a message.", conversation_history_state
            
            if not self.is_initialized:
                await self.initialize_services()
            
            # Process with Claude (same flow as voice)
            loop = asyncio.get_event_loop()
            llm_result = await loop.run_in_executor(
                None,
                self.llm_service.process_message,
                text_input
            )
            
            # Handle tool calls if any
            final_response_text = llm_result.get("text", "")
            
            if llm_result.get("tool_calls"):
                # Execute tools
                tool_results = []
                for tool_call in llm_result["tool_calls"]:
                    try:
                        result = await self._execute_tool(tool_call["name"], tool_call["input"])
                        tool_results.append({
                            "type": "tool_result",
                            "tool_use_id": tool_call["id"],
                            "content": json.dumps(result)
                        })
                    except Exception as tool_error:
                        tool_results.append({
                            "type": "tool_result",
                            "tool_use_id": tool_call["id"],
                            "content": json.dumps({"status": "error", "message": str(tool_error)}),
                            "is_error": True
                        })
                
                # Get final response
                final_result = await loop.run_in_executor(
                    None,
                    self.llm_service.submit_tool_results,
                    tool_results
                )
                final_response_text = final_result.get("text", "")
            
            if not final_response_text:
                final_response_text = "I've processed your request."
            
            # Update conversation history
            conversation_history_state.append({
                "role": "user",
                "content": text_input,
                "timestamp": datetime.now().isoformat()
            })
            conversation_history_state.append({
                "role": "assistant",
                "content": final_response_text,
                "timestamp": datetime.now().isoformat()
            })
            
            return final_response_text, conversation_history_state
            
        except Exception as e:
            error_msg = f"❌ Error processing text: {str(e)}"
            logger.error(error_msg)
            return error_msg, conversation_history_state
    
    def get_calendar_events(self, days_ahead: int = 7) -> str:
        """Get upcoming calendar events."""
        try:
            # Try to list events
            events = self.calendar_service.list_events(max_results=20)
            
            if not events:
                return "📅 No upcoming events found."
            
            # Format events for display
            event_list = []
            for event in events:
                start = event.get('start', {})
                summary = event.get('summary', 'No title')
                
                # Parse start time
                start_str = start.get('dateTime', start.get('date', ''))
                try:
                    if 'T' in start_str:
                        dt = datetime.fromisoformat(start_str.replace('Z', '+00:00'))
                        formatted_time = dt.strftime('%Y-%m-%d %I:%M %p')
                    else:
                        formatted_time = start_str
                except:
                    formatted_time = start_str
                
                event_list.append(f"• {formatted_time} - {summary}")
            
            return "📅 **Upcoming Events:**\n\n" + "\n".join(event_list)
            
        except Exception as e:
            return f"❌ Error fetching events: {str(e)}"
    
    def authenticate_calendar(self) -> str:
        """Authenticate with Google Calendar."""
        try:
            # CalendarService auto-authenticates on initialization
            # Try to list events to verify
            self.calendar_service.list_events(max_results=1)
            return "✅ Successfully authenticated with Google Calendar!"
        except Exception as e:
            return f"❌ Authentication error: {str(e)}\n\nPlease ensure GOOGLE_CREDENTIALS_PATH is set or credentials.json exists."
    
    def format_conversation_history(self, history: List[Dict]) -> str:
        """Format conversation history for display."""
        if not history:
            return "No conversation history yet."
        
        formatted = []
        for msg in history[-10:]:  # Show last 10 messages
            role = "🎤 You" if msg["role"] == "user" else "🤖 Assistant"
            timestamp = msg.get("timestamp", "")
            try:
                dt = datetime.fromisoformat(timestamp)
                time_str = dt.strftime("%I:%M %p")
            except:
                time_str = ""
            
            content = msg["content"]
            formatted.append(f"**{role}** {time_str}\n{content}\n")
        
        return "\n---\n".join(formatted)


# Initialize the agent
agent = VoiceSchedulingAgent()


# Custom CSS for modern UI
custom_css = """
.gradio-container {
    font-family: 'Inter', sans-serif;
}

.main-header {
    text-align: center;
    padding: 20px;
    background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
    color: white;
    border-radius: 10px;
    margin-bottom: 20px;
}

.status-box {
    padding: 15px;
    border-radius: 8px;
    margin: 10px 0;
}

.success {
    background-color: #d4edda;
    border: 1px solid #c3e6cb;
    color: #155724;
}

.error {
    background-color: #f8d7da;
    border: 1px solid #f5c6cb;
    color: #721c24;
}

.conversation-box {
    max-height: 500px;
    overflow-y: auto;
    padding: 15px;
    background-color: #f8f9fa;
    border-radius: 8px;
}
"""


def create_ui():
    """Create the Gradio UI."""
    
    with gr.Blocks(title="Voice Scheduling Agent") as demo:
        # Inject custom CSS
        gr.HTML(f"<style>{custom_css}</style>")
        
        # Header
        gr.HTML("""
            <div class="main-header">
                <h1>🎙️ Voice Scheduling Agent</h1>
                <p>Manage your calendar with voice or text commands</p>
            </div>
        """)
        
        # Shared state for conversation history
        conversation_state = gr.State([])
        
        with gr.Tabs():
            # ============ VOICE CHAT TAB ============
            with gr.Tab("🎤 Voice Chat"):
                gr.Markdown("### Record your voice and let the AI handle your scheduling needs")
                
                with gr.Row():
                    with gr.Column(scale=1):
                        audio_input = gr.Audio(
                            sources=["microphone"],
                            type="numpy",
                            label="🎙️ Record Your Message",
                            format="wav"
                        )
                        process_voice_btn = gr.Button(
                            "Process Voice Input",
                            variant="primary",
                            size="lg"
                        )
                    
                    with gr.Column(scale=1):
                        transcription_output = gr.Textbox(
                            label="📝 Transcription",
                            placeholder="Your transcribed speech will appear here...",
                            lines=3
                        )
                        llm_response_voice = gr.Textbox(
                            label="🤖 AI Response",
                            placeholder="AI response will appear here...",
                            lines=5
                        )
                        tts_output = gr.Audio(
                            label="🔊 Voice Response",
                            type="filepath",
                            autoplay=True
                        )
                
                with gr.Row():
                    voice_history = gr.Markdown(
                        label="📜 Conversation History",
                        value="No conversation history yet."
                    )
                
                # Voice chat event handler
                async def handle_voice_input(audio, history):
                    transcription, response, audio_path, updated_history = await agent.process_voice_input(
                        audio, history
                    )
                    history_text = agent.format_conversation_history(updated_history)
                    return transcription, response, audio_path, updated_history, history_text
                
                process_voice_btn.click(
                    fn=handle_voice_input,
                    inputs=[audio_input, conversation_state],
                    outputs=[
                        transcription_output,
                        llm_response_voice,
                        tts_output,
                        conversation_state,
                        voice_history
                    ]
                )
            
            # ============ TEXT CHAT TAB ============
            with gr.Tab("💬 Text Chat"):
                gr.Markdown("### Type your scheduling requests")
                
                with gr.Row():
                    with gr.Column(scale=3):
                        text_input = gr.Textbox(
                            label="✍️ Your Message",
                            placeholder="Type your message here... (e.g., 'Schedule a meeting tomorrow at 2pm')",
                            lines=2
                        )
                        send_text_btn = gr.Button(
                            "Send Message",
                            variant="primary",
                            size="lg"
                        )
                    
                    with gr.Column(scale=3):
                        llm_response_text = gr.Textbox(
                            label="🤖 AI Response",
                            placeholder="AI response will appear here...",
                            lines=6
                        )
                
                with gr.Row():
                    text_history = gr.Markdown(
                        label="📜 Conversation History",
                        value="No conversation history yet."
                    )
                
                # Text chat event handler
                async def handle_text_input(text, history):
                    response, updated_history = await agent.process_text_input(text, history)
                    history_text = agent.format_conversation_history(updated_history)
                    return response, "", updated_history, history_text
                
                send_text_btn.click(
                    fn=handle_text_input,
                    inputs=[text_input, conversation_state],
                    outputs=[
                        llm_response_text,
                        text_input,
                        conversation_state,
                        text_history
                    ]
                )
                
                # Allow Enter key to send
                text_input.submit(
                    fn=handle_text_input,
                    inputs=[text_input, conversation_state],
                    outputs=[
                        llm_response_text,
                        text_input,
                        conversation_state,
                        text_history
                    ]
                )
            
            # ============ CALENDAR VIEW TAB ============
            with gr.Tab("📅 Calendar View"):
                gr.Markdown("### View your upcoming events")
                
                with gr.Row():
                    refresh_calendar_btn = gr.Button(
                        "🔄 Refresh Events",
                        variant="primary"
                    )
                    days_ahead = gr.Slider(
                        minimum=1,
                        maximum=30,
                        value=7,
                        step=1,
                        label="Days Ahead"
                    )
                
                calendar_output = gr.Markdown(
                    label="Upcoming Events",
                    value="Click 'Refresh Events' to load your calendar."
                )
                
                def refresh_events(days):
                    return agent.get_calendar_events(days)
                
                refresh_calendar_btn.click(
                    fn=refresh_events,
                    inputs=[days_ahead],
                    outputs=[calendar_output]
                )
            
            # ============ SETTINGS TAB ============
            with gr.Tab("⚙️ Settings"):
                gr.Markdown("### Configure your Voice Scheduling Agent")
                
                with gr.Row():
                    with gr.Column():
                        gr.Markdown("#### 🔐 Google Calendar Authentication")
                        auth_status = gr.Textbox(
                            label="Authentication Status",
                            value="Not authenticated",
                            interactive=False
                        )
                        auth_btn = gr.Button(
                            "🔑 Authenticate with Google Calendar",
                            variant="primary"
                        )
                        
                        gr.Markdown("---")
                        
                        gr.Markdown("#### 🤖 Model Selection")
                        model_choice = gr.Dropdown(
                            choices=[
                                "gpt-4-turbo",
                                "gpt-4",
                                "gpt-4o",
                                "gpt-3.5-turbo"
                            ],
                            value="gpt-4-turbo",
                            label="OpenAI Model",
                            info="Select the OpenAI model to use"
                        )
                        
                        init_btn = gr.Button(
                            "🚀 Initialize/Reinitialize Services",
                            variant="secondary"
                        )
                        init_status = gr.Textbox(
                            label="Initialization Status",
                            interactive=False
                        )
                    
                    with gr.Column():
                        gr.Markdown("#### ℹ️ System Information")
                        gr.Markdown(f"""
                        **Current Date:** {datetime.now().strftime('%Y-%m-%d')}
                        
                        **Services:**
                        - 🎤 Speech-to-Text: Whisper
                        - 🔊 Text-to-Speech: Piper
                        - 🤖 LLM: OpenAI GPT-4
                        - 📅 Calendar: Google Calendar API
                        
                        **Features:**
                        - Voice command processing
                        - Natural language scheduling
                        - Calendar integration
                        - Conversation history
                        - Multiple GPT-4 models
                        
                        **Setup Instructions:**
                        1. Authenticate with Google Calendar
                        2. Select your preferred OpenAI model
                        3. Initialize services
                        4. Start chatting!
                        """)
                
                # Settings event handlers
                def authenticate():
                    result = agent.authenticate_calendar()
                    return result
                
                async def initialize(model):
                    result = await agent.initialize_services(model)
                    return result
                
                auth_btn.click(
                    fn=authenticate,
                    outputs=[auth_status]
                )
                
                init_btn.click(
                    fn=initialize,
                    inputs=[model_choice],
                    outputs=[init_status]
                )
        
        # Footer
        gr.HTML("""
            <div style="text-align: center; padding: 20px; color: #666;">
                <p>Made with ❤️ using Gradio, OpenAI GPT-4, Whisper, and Piper</p>
            </div>
        """)
    
    return demo


def main():
    """Main entry point."""
    # Check for required environment variables
    if not os.getenv("OPENAI_API_KEY"):
        print("⚠️  Warning: OPENAI_API_KEY not found in environment variables")
        print("Please set it before using the LLM features.")
    
    # Create and launch the UI
    try:
        demo = create_ui()
    except Exception as e:
        logger.error(f"Failed to create UI: {e}")
        logger.error(traceback.format_exc())
        # Create fallback UI
        demo = create_fallback_ui(str(e))
    
    print("\n" + "="*50)
    print("🚀 Starting Voice Scheduling Agent")
    print("="*50)
    
    if not SERVICES_AVAILABLE:
        print("\n⚠️  WARNING: Some services failed to import:")
        for error in IMPORT_ERRORS:
            print(f"  - {error}")
    
    print("\nAccess the interface at: http://localhost:7860")
    print("\nPress Ctrl+C to stop the server\n")
    
    demo.launch(
        server_name="0.0.0.0",
        server_port=7860,
        share=False,
        show_error=True,
        quiet=False
    )


def create_fallback_ui(error_message: str):
    """Create a simple fallback UI when main UI fails."""
    with gr.Blocks(title="Voice Scheduling Agent - Setup Required") as demo:
        gr.HTML("""
            <div style="text-align: center; padding: 40px; background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; border-radius: 10px;">
                <h1>🎙️ Voice Scheduling Agent</h1>
                <p>Setup Required</p>
            </div>
        """)
        
        gr.Markdown(f"""
        ## ⚠️ Setup Required
        
        The application encountered errors during initialization:
        
        ```
        {error_message}
        ```
        
        ### Import Errors:
        """)
        
        if IMPORT_ERRORS:
            for err in IMPORT_ERRORS:
                gr.Markdown(f"- `{err}`")
        
        gr.Markdown("""
        ### 🔧 Setup Steps:
        
        1. **Install Dependencies:**
           ```bash
           pip install -r requirements.txt
           ```
        
        2. **Set Environment Variables:**
           ```bash
           export ANTHROPIC_API_KEY=your_api_key_here
           export GOOGLE_CREDENTIALS_PATH=path/to/credentials.json
           ```
        
        3. **Download Models:**
           ```bash
           python utils/download_models.py
           ```
        
        4. **Restart the Application:**
           ```bash
           python app.py
           ```
        
        ### 📚 Documentation:
        - Check `README.md` for full setup instructions
        - See `DEVELOPMENT.md` for development guidelines
        
        ### 🆘 Need Help?
        Make sure all required files are present:
        - `services/stt_service.py`
        - `services/tts_service.py`
        - `services/llm_service.py`
        - `services/calendar_service.py`
        """)
        
    return demo


if __name__ == "__main__":
    main()
