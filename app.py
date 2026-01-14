#!/usr/bin/env python3
"""Simple Streamlit UI for viewing timeline orchestrator output from Redis cache.

Usage:
    streamlit run app.py

Set REDIS_DSN environment variable or use default: redis://svc.grvxr.com
"""

import json
import os
from datetime import datetime

import redis
import streamlit as st

# Default Redis DSN
DEFAULT_REDIS_DSN = "redis://svc.grvxr.com"


def format_timestamp(ts):
    """Format epoch timestamp to readable date."""
    if ts is None:
        return "N/A"
    try:
        if isinstance(ts, (int, float)):
            return datetime.fromtimestamp(ts).strftime("%b %d, %Y")
        return str(ts)
    except Exception:
        return str(ts)


def format_timestamp_full(ts):
    """Format epoch timestamp to full readable date with time."""
    if ts is None:
        return "N/A"
    try:
        if isinstance(ts, (int, float)):
            return datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M:%S")
        return str(ts)
    except Exception:
        return str(ts)


def is_duplicate(event: dict) -> bool:
    """Check if event was filtered as a duplicate."""
    reason = event.get("display_filter_reason")
    return isinstance(reason, dict) and "duplicate_of" in reason


def get_duplicate_info(event: dict) -> dict:
    """Get duplicate info from the JSON reason field.

    Returns dict with 'uuid', 'similarity', 'title' keys (may be None).
    """
    reason = event.get("display_filter_reason")
    if isinstance(reason, dict):
        return {
            "uuid": reason.get("duplicate_of"),
            "similarity": reason.get("similarity"),
            "title": reason.get("original_title"),
        }
    return {"uuid": None, "similarity": None, "title": None}


def find_event_by_uuid(data: dict, event_uuid: str) -> dict | None:
    """Find an event by its UUID."""
    for timeline in data.get("timelines", []):
        for event in timeline.get("timeline_events", []):
            if event.get("event_uuid") == event_uuid:
                return event
    return None


def find_events_by_uuid(data: dict, search_term: str) -> list[tuple[int, int, dict, dict]]:
    """Find events matching the search UUID (partial match)."""
    results = []
    search_lower = search_term.lower()

    for i, timeline in enumerate(data.get("timelines", [])):
        for j, event in enumerate(timeline.get("timeline_events", [])):
            event_uuid = event.get("event_uuid", "")
            if search_lower in event_uuid.lower():
                results.append((i, j, timeline, event))

    return results


def display_event_card(event: dict, data: dict | None = None, show_as_duplicate: bool = False, timeline_info: str = ""):
    """Display an event as a clean card."""
    event_title = event.get("generated_title", "Untitled Event")
    description = event.get("generated_description", "")
    article_count = len(event.get("article_uuids", []))
    timeline_badge = f'<span style="background: #333; color: #aaa; padding: 2px 6px; border-radius: 4px; font-size: 0.7rem; margin-left: 8px;">{timeline_info}</span>' if timeline_info else ""

    if show_as_duplicate:
        # Get duplicate info from JSON reason
        dup_info = get_duplicate_info(event)
        original_title = dup_info.get("title") or ""
        similarity = dup_info.get("similarity")

        # If title not in reason, try to look it up by UUID
        if not original_title and dup_info.get("uuid") and data:
            source_event = find_event_by_uuid(data, dup_info["uuid"])
            if source_event:
                original_title = source_event.get("generated_title", "Unknown")

        # Format similarity as percentage if available
        similarity_text = f" ({similarity:.0%} similar)" if similarity is not None else ""

        # Red-tinted container for duplicates
        st.markdown(
            f"""
            <div style="border-left: 4px solid #ff4b4b; padding: 1rem; margin: 0.75rem 0; background: rgba(255,75,75,0.1); border-radius: 0 8px 8px 0;">
                <div style="color: #ff4b4b; font-size: 0.7rem; font-weight: 600; margin-bottom: 0.25rem;">DUPLICATE - REMOVED {timeline_badge}</div>
                <div style="font-size: 1rem; font-weight: 600; margin-bottom: 0.25rem;">{event_title}</div>
                <div style="color: #888; font-size: 0.8rem; margin-bottom: 0.5rem;">{article_count} sources</div>
                <div style="font-size: 0.9rem; line-height: 1.4; margin-bottom: 0.5rem;">{description}</div>
                <div style="color: #ff6b6b; font-size: 0.75rem; font-style: italic;">Duplicate of: {original_title}{similarity_text}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    else:
        # Normal card styling
        st.markdown(
            f"""
            <div style="border-left: 4px solid #4CAF50; padding: 1rem; margin: 0.75rem 0; background: rgba(76,175,80,0.05); border-radius: 0 8px 8px 0;">
                <div style="font-size: 1rem; font-weight: 600; margin-bottom: 0.25rem;">{event_title} {timeline_badge}</div>
                <div style="color: #888; font-size: 0.8rem; margin-bottom: 0.5rem;">{article_count} sources</div>
                <div style="font-size: 0.9rem; line-height: 1.4;">{description}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )


def display_event_details(event: dict):
    """Display detailed event info in an expander."""
    with st.expander("Event Details"):
        col1, col2 = st.columns(2)
        with col1:
            st.caption(f"**Event UUID:** `{event.get('event_uuid', 'N/A')}`")
            st.caption(f"**Start:** {format_timestamp_full(event.get('event_timestamp_start'))}")
            st.caption(f"**End:** {format_timestamp_full(event.get('event_timestamp_end'))}")
        with col2:
            st.caption(f"**Max DR:** {event.get('max_domain_reliability', 'N/A')}")
            st.caption(f"**Unique Domains:** {event.get('unique_domain_count', 'N/A')}")
            st.caption(f"**Should Display:** {event.get('should_display', True)}")

        if event.get("display_filter_reason"):
            reason = event.get("display_filter_reason")
            if isinstance(reason, dict):
                st.caption("**Filter Reason (JSON):**")
                st.json(reason)
            else:
                st.caption(f"**Filter Reason:** {reason}")

        article_uuids = event.get("article_uuids", [])
        if article_uuids:
            st.caption(f"**Articles ({len(article_uuids)}):**")
            st.code("\n".join(article_uuids), language=None)


def main():
    st.set_page_config(
        page_title="Timeline Viewer",
        page_icon="📊",
        layout="wide",
    )

    # Custom CSS for cleaner look
    st.markdown(
        """
        <style>
        .stExpander {
            border: none;
            box-shadow: none;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )

    st.title("Timeline Viewer")

    # Sidebar
    with st.sidebar:
        st.header("Settings")
        redis_dsn = st.text_input(
            "Redis DSN",
            value=os.environ.get("REDIS_DSN", DEFAULT_REDIS_DSN),
        )

        st.markdown("---")

        st.header("Search")
        search_uuid = st.text_input(
            "Event UUID",
            value="",
            placeholder="Search by UUID...",
        )

        st.markdown("---")

        st.header("Display Options")
        show_duplicates = st.checkbox("Show Duplicates", value=True)
        show_details = st.checkbox("Show Event Details", value=False)

    # Main input
    default_key = "timeline:ca3f70bf-0797-4de2-9eaf-cd130bc3e757:legacy_test:brown_shooting_test"
    redis_key = st.text_input("Redis Key", value=default_key)

    if st.button("Fetch", type="primary"):
        try:
            client = redis.from_url(redis_dsn, decode_responses=False)
            with st.spinner("Loading..."):
                data_bytes = client.get(redis_key)

            if data_bytes is None:
                st.error(f"No data found for key: {redis_key}")
                return

            data = json.loads(data_bytes.decode("utf-8"))
            st.session_state["timeline_data"] = data
            st.success(f"Loaded ({len(data_bytes):,} bytes)")

        except Exception as e:
            st.error(f"Error: {e}")

    if "timeline_data" not in st.session_state:
        return

    data = st.session_state["timeline_data"]

    # Stats
    all_events = []
    for t in data.get("timelines", []):
        all_events.extend(t.get("timeline_events", []))

    displayed_events = [e for e in all_events if e.get("classification") != "EXCLUDED"]
    duplicate_events = [e for e in all_events if is_duplicate(e)]

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Timelines", len(data.get("timelines", [])))
    col2.metric("Total Events", len(all_events))
    col3.metric("Displayed", len(displayed_events))
    col4.metric("Duplicates", len(duplicate_events))

    # Search results
    if search_uuid:
        st.header("Search Results")
        results = find_events_by_uuid(data, search_uuid)
        if results:
            for _, _, timeline, event in results:
                display_event_card(event, data, show_as_duplicate=is_duplicate(event))
                if show_details:
                    display_event_details(event)
        else:
            st.warning(f"No events found matching '{search_uuid}'")
        return

    # Summary
    if data.get("single_sentence_summary"):
        st.info(data["single_sentence_summary"])

    # Collect all visible events across timelines
    all_visible_events = []
    for i, timeline in enumerate(data.get("timelines", [])):
        if timeline.get("is_outlier"):
            continue

        timeline_name = f"Timeline {i + 1}"
        if timeline.get("title"):
            # Use first few words of title
            timeline_name = timeline["title"][:30] + "..." if len(timeline.get("title", "")) > 30 else timeline["title"]

        for event in timeline.get("timeline_events", []):
            classification = event.get("classification")
            if classification != "EXCLUDED":
                all_visible_events.append((event, False, timeline_name))
            elif show_duplicates and is_duplicate(event):
                all_visible_events.append((event, True, timeline_name))

    # Sort by timestamp (newest first)
    all_visible_events.sort(key=lambda x: x[0].get("event_timestamp_start", 0), reverse=True)

    # Display events with date separators
    current_date = None
    for event, is_dup, timeline_name in all_visible_events:
        # Get event date for grouping
        event_ts = event.get("event_timestamp_start")
        if event_ts:
            try:
                if isinstance(event_ts, (int, float)):
                    event_date = datetime.fromtimestamp(event_ts).strftime("%B %d, %Y")
                else:
                    event_date = str(event_ts)[:10]
            except Exception:
                event_date = None
        else:
            event_date = None

        # Show date header if date changed
        if event_date and event_date != current_date:
            current_date = event_date
            st.markdown(
                f"""
                <div style="padding: 0.5rem 0; margin: 1.5rem 0 0.5rem 0; border-bottom: 2px solid #444; font-weight: 600; font-size: 1.1rem;">
                    {event_date}
                </div>
                """,
                unsafe_allow_html=True,
            )

        display_event_card(event, data, show_as_duplicate=is_dup, timeline_info=timeline_name)
        if show_details:
            display_event_details(event)

    # Raw JSON
    with st.expander("Raw JSON"):
        st.json(data)


if __name__ == "__main__":
    main()
