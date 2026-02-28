"""
Agent Memory System.
Provides short-term (conversation) and long-term (events/facts) memory
with persistence and semantic retrieval.
"""

import json
import logging
import os
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional
from dataclasses import dataclass, field, asdict
from pathlib import Path

logger = logging.getLogger(__name__)


@dataclass
class MemoryEntry:
    """A single memory entry."""
    id: str
    category: str  # "conversation", "event", "preference", "fact"
    content: str
    metadata: Dict = field(default_factory=dict)
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())
    importance: float = 0.5  # 0.0 to 1.0
    access_count: int = 0

    def to_dict(self) -> Dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict) -> "MemoryEntry":
        return cls(**data)


class AgentMemory:
    """
    Hybrid memory system for the scheduling agent.

    - Short-term: Current conversation context (last N messages)
    - Long-term: Persisted events, user preferences, learned facts
    - Working: Current task context (cleared between tasks)
    """

    def __init__(
        self,
        persistence_path: Optional[str] = None,
        max_short_term: int = 50,
        max_long_term: int = 1000,
    ):
        self.persistence_path = persistence_path
        self.max_short_term = max_short_term
        self.max_long_term = max_long_term

        # Memory stores
        self.short_term: List[MemoryEntry] = []    # Conversation
        self.long_term: List[MemoryEntry] = []     # Persisted knowledge
        self.working: Dict[str, Any] = {}          # Current task context

        # User preferences learned over time
        self.user_preferences: Dict[str, Any] = {
            "preferred_meeting_duration": 60,   # minutes
            "preferred_timezone": "UTC",
            "working_hours_start": "09:00",
            "working_hours_end": "17:00",
            "preferred_meeting_buffer": 15,     # minutes between meetings
        }

        # Load persisted memory
        if persistence_path:
            self._load()

    def add_conversation(self, role: str, content: str, metadata: Optional[Dict] = None):
        """Add a conversation message to short-term memory."""
        entry = MemoryEntry(
            id=f"conv_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}",
            category="conversation",
            content=content,
            metadata={"role": role, **(metadata or {})},
            importance=0.6 if role == "user" else 0.4,
        )
        self.short_term.append(entry)

        # Trim if over limit
        if len(self.short_term) > self.max_short_term:
            self.short_term = self.short_term[-self.max_short_term:]

    def add_event_memory(self, event_data: Dict, importance: float = 0.7):
        """Remember a calendar event that was created/modified."""
        entry = MemoryEntry(
            id=f"event_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}",
            category="event",
            content=json.dumps(event_data),
            metadata=event_data,
            importance=importance,
        )
        self.long_term.append(entry)
        self._trim_long_term()
        self._save()

    def add_fact(self, fact: str, metadata: Optional[Dict] = None, importance: float = 0.5):
        """Store a learned fact about the user or their preferences."""
        entry = MemoryEntry(
            id=f"fact_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}",
            category="fact",
            content=fact,
            metadata=metadata or {},
            importance=importance,
        )
        self.long_term.append(entry)
        self._trim_long_term()
        self._save()

    def update_preference(self, key: str, value: Any):
        """Update a user preference."""
        self.user_preferences[key] = value
        self.add_fact(
            f"User preference updated: {key} = {value}",
            metadata={"preference_key": key, "preference_value": value},
            importance=0.8,
        )

    def get_conversation_context(self, last_n: int = 20) -> List[Dict]:
        """Get recent conversation messages formatted for LLM context."""
        entries = self.short_term[-last_n:]
        return [
            {
                "role": e.metadata.get("role", "user"),
                "content": e.content,
            }
            for e in entries
            if e.category == "conversation"
        ]

    def get_relevant_memories(self, query: str, max_results: int = 5) -> List[MemoryEntry]:
        """
        Retrieve memories relevant to a query.
        Uses simple keyword matching (can be upgraded to embeddings).
        """
        query_lower = query.lower()
        query_words = set(query_lower.split())

        scored: List[tuple] = []
        for entry in self.long_term:
            content_lower = entry.content.lower()
            # Simple relevance score: keyword overlap + importance
            overlap = len(query_words & set(content_lower.split()))
            score = (overlap * 0.5) + (entry.importance * 0.3)
            if overlap > 0:
                scored.append((score, entry))

        scored.sort(key=lambda x: x[0], reverse=True)
        results = [entry for _, entry in scored[:max_results]]

        # Update access counts
        for entry in results:
            entry.access_count += 1

        return results

    def get_recent_events(self, days: int = 7) -> List[Dict]:
        """Get events created/modified in the last N days."""
        cutoff = (datetime.now() - timedelta(days=days)).isoformat()
        events = []
        for entry in self.long_term:
            if entry.category == "event" and entry.timestamp >= cutoff:
                events.append(entry.metadata)
        return events

    def set_working_context(self, key: str, value: Any):
        """Set a value in working memory (current task)."""
        self.working[key] = value

    def get_working_context(self, key: str, default: Any = None) -> Any:
        """Get a value from working memory."""
        return self.working.get(key, default)

    def clear_working(self):
        """Clear working memory after task completion."""
        self.working = {}

    def get_summary(self) -> Dict:
        """Get a summary of the memory state."""
        return {
            "short_term_count": len(self.short_term),
            "long_term_count": len(self.long_term),
            "working_keys": list(self.working.keys()),
            "user_preferences": self.user_preferences,
            "categories": self._count_by_category(),
        }

    def _count_by_category(self) -> Dict[str, int]:
        counts: Dict[str, int] = {}
        for entry in self.long_term:
            counts[entry.category] = counts.get(entry.category, 0) + 1
        return counts

    def _trim_long_term(self):
        """Trim long-term memory, keeping most important entries."""
        if len(self.long_term) > self.max_long_term:
            # Sort by importance (descending), then by timestamp (newest first)
            self.long_term.sort(
                key=lambda e: (e.importance, e.timestamp),
                reverse=True,
            )
            self.long_term = self.long_term[:self.max_long_term]

    def _save(self):
        """Persist long-term memory to disk."""
        if not self.persistence_path:
            return
        try:
            os.makedirs(os.path.dirname(self.persistence_path), exist_ok=True)
            data = {
                "long_term": [e.to_dict() for e in self.long_term],
                "user_preferences": self.user_preferences,
                "saved_at": datetime.now().isoformat(),
            }
            with open(self.persistence_path, "w") as f:
                json.dump(data, f, indent=2)
            logger.debug(f"Memory saved to {self.persistence_path}")
        except Exception as e:
            logger.error(f"Failed to save memory: {e}")

    def _load(self):
        """Load persisted memory from disk."""
        if not self.persistence_path or not os.path.exists(self.persistence_path):
            return
        try:
            with open(self.persistence_path, "r") as f:
                data = json.load(f)
            self.long_term = [MemoryEntry.from_dict(d) for d in data.get("long_term", [])]
            self.user_preferences.update(data.get("user_preferences", {}))
            logger.info(f"Loaded {len(self.long_term)} memory entries from disk")
        except Exception as e:
            logger.error(f"Failed to load memory: {e}")
