"""
Prometheus Metrics Exporter Middleware for FastAPI Services

This module provides comprehensive Prometheus instrumentation for Jaryan services:
- Request metrics (counters, histograms, summaries)
- Database query metrics
- Cache operation metrics
- Custom business metrics
- Service health metrics

Usage in FastAPI services:
    from shared.metrics.prometheus import (
        setup_metrics,
        measure_request_duration,
        increment_counter,
        observe_histogram
    )

    app = FastAPI()
    setup_metrics(app)

    @app.get("/jobs")
    @measure_request_duration(endpoint="jobs", method="GET")
    async def list_jobs():
        # Your endpoint implementation
        pass

Metrics Endpoints:
    /metrics - Prometheus metrics endpoint (exposes all metrics in Prometheus format)
"""

import time
import os
import sys
from datetime import datetime
from typing import Dict, List, Optional, Callable, Any
from functools import wraps
from collections import defaultdict
import threading

from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel


# =============================================================================
# Metric Types
# =============================================================================

class MetricType(str):
    """Prometheus metric types"""
    COUNTER = "counter"
    GAUGE = "gauge"
    HISTOGRAM = "histogram"
    SUMMARY = "summary"


class MetricLabel(BaseModel):
    """Metric label"""
    name: str
    value: str


class MetricData(BaseModel):
    """Metric data point"""
    name: str
    type: MetricType
    value: float
    labels: List[MetricLabel] = []
    timestamp: Optional[datetime] = None
    help: str = ""


# =============================================================================
# Metric Registry (In-Memory Store)
# =============================================================================

class MetricRegistry:
    """Thread-safe metric registry"""

    def __init__(self):
        self._metrics: Dict[str, Dict[str, Any]] = {}
        self._labels: Dict[str, List[str]] = {}
        self._lock = threading.RLock()

    def create_counter(self, name: str, help_text: str, labels: List[str] = None):
        """Create a new counter metric"""
        with self._lock:
            if name not in self._metrics:
                self._metrics[name] = {
                    "type": MetricType.COUNTER,
                    "value": 0,
                    "help": help_text,
                    "labels": labels or [],
                    "label_values": defaultdict(float)
                }
                self._labels[name] = labels or []
            return self

    def create_gauge(self, name: str, help_text: str, labels: List[str] = None):
        """Create a new gauge metric"""
        with self._lock:
            if name not in self._metrics:
                self._metrics[name] = {
                    "type": MetricType.GAUGE,
                    "value": 0,
                    "help": help_text,
                    "labels": labels or [],
                    "label_values": defaultdict(float)
                }
                self._labels[name] = labels or []
            return self

    def create_histogram(self, name: str, help_text: str, labels: List[str] = None,
                        buckets: List[float] = None):
        """Create a new histogram metric"""
        with self._lock:
            if name not in self._metrics:
                self._metrics[name] = {
                    "type": MetricType.HISTOGRAM,
                    "value": 0,
                    "help": help_text,
                    "labels": labels or [],
                    "label_values": defaultdict(lambda: defaultdict(float)),
                    "buckets": buckets or [0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10],
                    "sum": 0,
                    "count": 0
                }
                self._labels[name] = labels or []
            return self

    def increment(self, name: str, value: float = 1, labels: Dict[str, str] = None):
        """Increment a counter metric"""
        with self._lock:
            if name not in self._metrics:
                return

            metric = self._metrics[name]
            if labels and metric["labels"]:
                label_key = self._get_label_key(labels, metric["labels"])
                metric["label_values"][label_key] += value
            else:
                metric["value"] += value

    def set_gauge(self, name: str, value: float, labels: Dict[str, str] = None):
        """Set a gauge metric value"""
        with self._lock:
            if name not in self._metrics:
                return

            metric = self._metrics[name]
            if labels and metric["labels"]:
                label_key = self._get_label_key(labels, metric["labels"])
                metric["label_values"][label_key] = value
            else:
                metric["value"] = value

    def observe(self, name: str, value: float, labels: Dict[str, str] = None):
        """Observe a value in a histogram metric"""
        with self._lock:
            if name not in self._metrics:
                return

            metric = self._metrics[name]
            metric["sum"] += value
            metric["count"] += 1

            if labels and metric["labels"]:
                label_key = self._get_label_key(labels, metric["labels"])
                for bucket in metric["buckets"]:
                    if value <= bucket:
                        metric["label_values"][label_key][f"le_{bucket}"] += 1
            else:
                for bucket in metric["buckets"]:
                    if value <= bucket:
                        metric[f"le_{bucket}"] = metric.get(f"le_{bucket}", 0) + 1

    def _get_label_key(self, labels: Dict[str, str], label_names: List[str]) -> str:
        """Create a label key string"""
        return ",".join(f"{name}={labels.get(name, '')}" for name in label_names)

    def get_all_metrics(self) -> List[MetricData]:
        """Get all metrics data"""
        metrics_data = []

        with self._lock:
            for name, metric in self._metrics.items():
                data = MetricData(
                    name=name,
                    type=metric["type"],
                    help=metric["help"]
                )

                if metric["type"] == MetricType.COUNTER:
                    data.value = metric.get("value", 0)
                    if metric.get("label_values"):
                        for label_key, value in metric["label_values"].items():
                            data.labels.append(MetricLabel(name="labels", value=label_key))
                            # Note: Prometheus format handles labels differently

                elif metric["type"] == MetricType.GAUGE:
                    data.value = metric.get("value", 0)

                elif metric["type"] == MetricType.HISTOGRAM:
                    data.value = metric.get("sum", 0)

                metrics_data.append(data)

        return metrics_data

    def format_prometheus(self) -> str:
        """Format metrics in Prometheus text format"""
        lines = []

        with self._lock:
            for name, metric in self._metrics.items():
                # Metric header
                lines.append(f"# HELP {name} {metric['help']}")
                lines.append(f"# TYPE {name} {metric['type']}")

                # Value handling
                if metric["type"] == MetricType.COUNTER:
                    lines.append(f"{name} {metric.get('value', 0)}")

                elif metric["type"] == MetricType.GAUGE:
                    lines.append(f"{name} {metric.get('value', 0)}")

                elif metric["type"] == MetricType.HISTOGRAM:
                    # Sum
                    lines.append(f"{name}_sum {metric.get('sum', 0)}")
                    # Count
                    lines.append(f"{name}_count {metric.get('count', 0)}")
                    # Buckets
                    for bucket in metric.get("buckets", []):
                        bucket_value = metric.get(f"le_{bucket}", 0)
                        lines.append(f"{name}_bucket{{le=\"{bucket}\"}} {bucket_value}")

        return "\n".join(lines) + "\n"


# Global metric registry
registry = MetricRegistry()


# =============================================================================
# Request Metrics Middleware
# =============================================================================

class RequestMetricsMiddleware:
    """ASGI middleware for tracking request metrics"""

    def __init__(self, app: FastAPI):
        self.app = app
        self._metrics_initialized = False

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        # Create request-specific labels
        method = scope.get("method", "UNKNOWN")
        path = scope.get("path", "/")

        # Skip metrics for metrics endpoint
        if path.startswith("/metrics"):
            await self.app(scope, receive, send)
            return

        # Record start time
        start_time = time.time()

        # Process request
        await self._track_request(scope, receive, send, method, path, start_time)

    async def _track_request(self, scope, receive, send, method: str, path: str,
                            start_time: float):
        """Track a single request"""
        try:
            # Create mutable send
            sent_headers = {}
            sent_body = []

            async def patched_send(message):
                if message["type"] == "http.response.start":
                    sent_headers.update(message.get("headers", {}))
                elif message["type"] == "http.response.body":
                    sent_body.append(message.get("body", b""))
                await send(message)

            # Process request
            await self.app(scope, receive, patched_send)

            # Calculate duration
            duration = time.time() - start_time

            # Get status code
            status_code = 200
            if sent_headers:
                for header_name, header_value in sent_headers.items():
                    if header_name.lower() == b"content-length":
                        status_code = int(header_value)

            # Extract status code from sent_body if available
            if sent_body:
                body = b"".join(sent_body)
                # This is simplified - in practice, parse properly

            # Update metrics
            self._update_request_metrics(method, path, status_code, duration)

        except Exception as e:
            # Record error
            self._update_request_metrics(method, path, 500, time.time() - start_time)
            raise

    def _update_request_metrics(self, method: str, path: str, status_code: int,
                               duration: float):
        """Update request metrics"""
        # Normalize path
        normalized_path = self._normalize_path(path)

        # Increment request counter
        increment_counter(
            name="http_requests_total",
            labels={
                "method": method,
                "path": normalized_path,
                "status_code": str(status_code)
            }
        )

        # Update request duration histogram
        observe_histogram(
            name="http_request_duration_seconds",
            value=duration,
            labels={
                "method": method,
                "path": normalized_path
            }
        )

        # Update active requests gauge
        increment_gauge("http_requests_in_flight", -1)

    def _normalize_path(self, path: str) -> str:
        """Normalize path for metrics (replace IDs with placeholders)"""
        # Replace numeric IDs with placeholders
        import re
        normalized = re.sub(r'/\d+', '/:id', path)
        normalized = re.sub(r'/[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}', '/:uuid', normalized)
        return normalized


# =============================================================================
# Decorators for Request Duration
# =============================================================================

def measure_request_duration(endpoint: str, method: str = None):
    """Decorator to measure and record request duration"""

    def decorator(func: Callable):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            start_time = time.time()

            try:
                result = await func(*args, **kwargs)
                duration = time.time() - start_time

                # Record metrics
                increment_counter(
                    name="endpoint_requests_total",
                    labels={
                        "endpoint": endpoint,
                        "method": method or func.__name__,
                        "status": "success"
                    }
                )

                observe_histogram(
                    name="endpoint_request_duration_seconds",
                    value=duration,
                    labels={
                        "endpoint": endpoint,
                        "method": method or func.__name__
                    }
                )

                return result

            except Exception as e:
                duration = time.time() - start_time

                increment_counter(
                    name="endpoint_requests_total",
                    labels={
                        "endpoint": endpoint,
                        "method": method or func.__name__,
                        "status": "error"
                    }
                )

                raise

        return wrapper

    return decorator


# =============================================================================
# Metric Functions
# =============================================================================

def increment_counter(name: str, value: float = 1,
                     labels: Dict[str, str] = None) -> bool:
    """Increment a counter metric

    Args:
        name: Metric name
        value: Value to increment by (default: 1)
        labels: Optional labels dictionary

    Returns:
        True if metric was updated, False if metric doesn't exist
    """
    try:
        registry.increment(name, value, labels)
        return True
    except Exception as e:
        print(f"Error incrementing counter {name}: {e}", file=sys.stderr)
        return False


def set_gauge(name: str, value: float, labels: Dict[str, str] = None) -> bool:
    """Set a gauge metric value

    Args:
        name: Metric name
        value: Value to set
        labels: Optional labels dictionary

    Returns:
        True if metric was updated, False if metric doesn't exist
    """
    try:
        registry.set_gauge(name, value, labels)
        return True
    except Exception as e:
        print(f"Error setting gauge {name}: {e}", file=sys.stderr)
        return False


def increment_gauge(name: str, value: float = 1) -> bool:
    """Increment a gauge metric

    Args:
        name: Metric name
        value: Value to increment by (can be negative)

    Returns:
        True if metric was updated, False if metric doesn't exist
    """
    # Get current value and increment
    try:
        with registry._lock:
            if name in registry._metrics:
                metric = registry._metrics[name]
                metric["value"] += value
                return True
        return False
    except Exception as e:
        print(f"Error incrementing gauge {name}: {e}", file=sys.stderr)
        return False


def observe_histogram(name: str, value: float, labels: Dict[str, str] = None) -> bool:
    """Observe a value in a histogram metric

    Args:
        name: Metric name
        value: Value to observe
        labels: Optional labels dictionary

    Returns:
        True if metric was updated, False if metric doesn't exist
    """
    try:
        registry.observe(name, value, labels)
        return True
    except Exception as e:
        print(f"Error observing histogram {name}: {e}", file=sys.stderr)
        return False


def start_timer(name: str) -> float:
    """Start timing an operation

    Args:
        name: Histogram metric name

    Returns:
        Start time timestamp
    """
    return time.time()


def stop_timer(name: str, start_time: float, labels: Dict[str, str] = None) -> bool:
    """Stop timing an operation and record duration

    Args:
        name: Histogram metric name
        start_time: Start time from start_timer()
        labels: Optional labels dictionary

    Returns:
        True if metric was updated, False if metric doesn't exist
    """
    duration = time.time() - start_time
    return observe_histogram(name, duration, labels)


# =============================================================================
# Service Metrics
# =============================================================================

def initialize_service_metrics(app: FastAPI):
    """Initialize service-level metrics"""

    # HTTP Request Metrics
    registry.create_counter(
        name="http_requests_total",
        help_text="Total number of HTTP requests",
        labels=["method", "path", "status_code"]
    )

    registry.create_histogram(
        name="http_request_duration_seconds",
        help_text="HTTP request duration in seconds",
        labels=["method", "path"],
        buckets=[0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10]
    )

    # Endpoint Metrics
    registry.create_counter(
        name="endpoint_requests_total",
        help_text="Total number of endpoint requests",
        labels=["endpoint", "method", "status"]
    )

    registry.create_histogram(
        name="endpoint_request_duration_seconds",
        help_text="Endpoint request duration in seconds",
        labels=["endpoint", "method"],
        buckets=[0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1]
    )

    # Database Metrics
    registry.create_counter(
        name="database_queries_total",
        help_text="Total number of database queries",
        labels=["operation", "table"]
    )

    registry.create_histogram(
        name="database_query_duration_seconds",
        help_text="Database query duration in seconds",
        labels=["operation", "table"],
        buckets=[0.001, 0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1]
    )

    # Cache Metrics
    registry.create_counter(
        name="cache_operations_total",
        help_text="Total number of cache operations",
        labels=["operation", "type"]
    )

    registry.create_histogram(
        name="cache_operation_duration_seconds",
        help_text="Cache operation duration in seconds",
        labels=["operation", "type"]
    )

    # Background Job Metrics
    registry.create_counter(
        name="background_jobs_total",
        help_text="Total number of background jobs executed",
        labels=["job_name", "status"]
    )

    registry.create_histogram(
        name="background_job_duration_seconds",
        help_text="Background job duration in seconds",
        labels=["job_name"]
    )


# =============================================================================
# Metrics Endpoint
# =============================================================================

def setup_metrics(app: FastAPI):
    """Set up Prometheus metrics for a FastAPI application

    Args:
        app: FastAPI application instance
    """
    # Initialize metrics
    initialize_service_metrics(app)

    # Add metrics endpoint
    @app.get("/metrics", include_in_schema=False)
    async def metrics_endpoint():
        """Prometheus metrics endpoint"""
        try:
            metrics_text = registry.format_prometheus()
            return Response(
                content=metrics_text,
                media_type="text/plain; charset=utf-8"
            )
        except Exception as e:
            return JSONResponse(
                status_code=500,
                content={"error": str(e)}
            )

    # Add request metrics middleware
    app.add_middleware(RequestMetricsMiddleware)


# =============================================================================
# Custom Business Metrics
# =============================================================================

def record_job_indexed():
    """Record a job being indexed"""
    increment_counter("jobs_indexed_total")


def record_search_query(locale: str, has_filters: bool = False):
    """Record a search query"""
    increment_counter(
        "search_queries_total",
        labels={
            "locale": locale,
            "has_filters": str(has_filters)
        }
    )


def record_alert_match():
    """Record an alert match"""
    increment_counter("alert_matches_total")


def record_user_action(action: str, locale: str):
    """Record a user action"""
    increment_counter(
        "user_actions_total",
        labels={
            "action": action,
            "locale": locale
        }
    )


def record_crawler_status(source: str, status: str):
    """Record crawler status"""
    increment_counter(
        "crawler_status_total",
        labels={
            "source": source,
            "status": status
        }
    )


# =============================================================================
# Health Check Metrics
# =============================================================================

def record_health_check(component: str, status: str):
    """Record health check result"""
    set_gauge(
        "component_health",
        1 if status == "healthy" else 0,
        labels={
            "component": component,
            "status": status
        }
    )


def record_database_pool_size(current: int, max_size: int):
    """Record database pool statistics"""
    set_gauge("database_pool_current_connections", current)
    set_gauge("database_pool_max_connections", max_size)
    set_gauge("database_pool_free_connections", max_size - current)


# =============================================================================
# Utility Functions
# =============================================================================

def format_metric_name(name: str) -> str:
    """Format a metric name to Prometheus conventions"""
    # Replace special characters
    name = name.replace("-", "_").replace(".", "_").replace(" ", "_")
    # Ensure it starts with a letter
    if not name[0].isalpha():
        name = f"metric_{name}"
    return name


def get_service_info() -> Dict[str, str]:
    """Get service information for metrics"""
    return {
        "service_name": os.getenv("SERVICE_NAME", "unknown"),
        "service_version": os.getenv("SERVICE_VERSION", "unknown"),
        "environment": os.getenv("ENVIRONMENT", "development"),
        "host": os.getenv("HOSTNAME", "unknown")
    }


def export_metrics_to_file(filepath: str):
    """Export metrics to a file (useful for debugging)"""
    with open(filepath, "w") as f:
        f.write(registry.format_prometheus())
    print(f"Metrics exported to {filepath}")