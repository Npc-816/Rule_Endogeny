"""
Rule_Endogeny · Event Bus
Fully decoupled publish-subscribe system with wildcard matching,
asynchronous dispatch, and event sourcing.
"""

import re
import time
import threading
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Callable, Any


@dataclass
class Event:
    """Event object"""
    topic: str
    data: Any = None
    timestamp: float = field(default_factory=time.time)
    source: str = ""
    meta: dict = field(default_factory=dict)


class EventBus:
    """Publish-subscribe event bus"""

    def __init__(self, name: str = "RuleEndogenyBus"):
        self.name = name
        self._subscribers: dict[str, list[Callable]] = defaultdict(list)
        self._wildcard_subscribers: list[tuple[re.Pattern, Callable]] = []
        self._history: list[Event] = []
        self._max_history = 500
        self._lock = threading.Lock()
        self._running = True

    def subscribe(self, topic: str, callback: Callable):
        """Subscribe to a specific topic"""
        with self._lock:
            self._subscribers[topic].append(callback)
        return lambda: self.unsubscribe(topic, callback)

    def subscribe_pattern(self, pattern: str, callback: Callable):
        """Wildcard subscription, e.g. 'sensor.*' matches sensor.cpu, sensor.memory"""
        regex = re.compile(pattern.replace(".", "\\.").replace("*", ".*"))
        with self._lock:
            self._wildcard_subscribers.append((regex, callback))
        return lambda: self._unsubscribe_wildcard(regex, callback)

    def unsubscribe(self, topic: str, callback: Callable):
        with self._lock:
            if topic in self._subscribers and callback in self._subscribers[topic]:
                self._subscribers[topic].remove(callback)

    def _unsubscribe_wildcard(self, regex: re.Pattern, callback: Callable):
        with self._lock:
            self._wildcard_subscribers = [
                (r, c) for r, c in self._wildcard_subscribers
                if not (r == regex and c == callback)
            ]

    def emit(self, topic: str, data: Any = None, source: str = "", meta: dict = None):
        """Publish an event"""
        event = Event(topic=topic, data=data, source=source, meta=meta or {})
        with self._lock:
            self._history.append(event)
            if len(self._history) > self._max_history:
                self._history = self._history[-self._max_history:]
            callbacks = list(self._subscribers.get(topic, []))
            wildcard_cbs = [c for r, c in self._wildcard_subscribers if r.match(topic)]
        for cb in callbacks + wildcard_cbs:
            try:
                cb(event)
            except Exception:
                pass

    def emit_async(self, topic: str, data: Any = None, source: str = "", meta: dict = None):
        """Asynchronous non-blocking emit"""
        threading.Thread(
            target=self.emit, args=(topic, data, source, meta),
            daemon=True, name=f"eb-{topic}"
        ).start()

    @property
    def history(self) -> list[Event]:
        with self._lock:
            return list(self._history)

    def query(self, topic: str = None, since: float = None) -> list[Event]:
        """Query historical events"""
        with self._lock:
            events = self._history
            if topic:
                events = [e for e in events if e.topic == topic]
            if since:
                events = [e for e in events if e.timestamp >= since]
            return events

    def stats(self) -> dict:
        with self._lock:
            topic_counts = defaultdict(int)
            for e in self._history[-100:]:
                topic_counts[e.topic] += 1
            return {
                "name": self.name,
                "subscribers": sum(len(v) for v in self._subscribers.values()),
                "wildcard_subscribers": len(self._wildcard_subscribers),
                "history_size": len(self._history),
                "topic_distribution": dict(topic_counts),
            }
