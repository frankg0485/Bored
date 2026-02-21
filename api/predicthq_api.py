#!/usr/bin/env python3
"""
PredictHQ API Client
Fetches events from PredictHQ using their API
"""

import os
import requests
from typing import Optional, Dict, List
from datetime import datetime
import json
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()


class PredictHQClient:
    """Client for interacting with the PredictHQ API"""

    BASE_URL = "https://api.predicthq.com/v1"

    def __init__(self, api_key: Optional[str] = None):
        """
        Initialize the PredictHQ client

        Args:
            api_key: Your PredictHQ API access token. If not provided, reads from PREDICTHQ_API_KEY in .env file
        """
        self.api_key = api_key or os.getenv("PREDICTHQ_API_KEY")
        if not self.api_key:
            raise ValueError("API key must be provided or set as PREDICTHQ_API_KEY in .env file")

        self.headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Accept": "application/json"
        }

    def search_events(self,
                      q: Optional[str] = None,
                      location: Optional[str] = None,
                      latitude: Optional[float] = None,
                      longitude: Optional[float] = None,
                      radius: Optional[str] = "10km",
                      place_id: Optional[str] = None,
                      category: Optional[List[str]] = None,
                      start_date: Optional[str] = None,
                      end_date: Optional[str] = None,
                      rank_min: Optional[int] = None,
                      limit: int = 10,
                      offset: int = 0) -> Dict:
        """
        Search for events using various filters

        Args:
            q: Search query text (full-text search)
            location: Location name (will be geocoded)
            latitude: Latitude for radius search
            longitude: Longitude for radius search
            radius: Search radius (e.g., "10km", "5mi") - used with lat/lon
            place_id: PredictHQ place ID or airport code (e.g., "5128581" for New York)
            category: List of categories (e.g., ["concerts", "festivals", "sports"])
            start_date: Start date in ISO format (e.g., "2024-01-01")
            end_date: End date in ISO format
            rank_min: Minimum PHQ rank (0-100, higher = more impactful)
            limit: Number of results per page (max 500)
            offset: Pagination offset

        Returns:
            Dict containing events and pagination info
        """
        endpoint = f"{self.BASE_URL}/events/"

        params = {
            "limit": limit,
            "offset": offset
        }

        # Location filtering
        if latitude is not None and longitude is not None:
            params["within"] = f"{radius}@{latitude},{longitude}"
        elif place_id:
            params["place.scope"] = place_id

        # Date filtering
        if start_date:
            params["active.gte"] = start_date
        if end_date:
            params["active.lte"] = end_date

        # Category filtering
        if category:
            params["category"] = ",".join(category)

        # Text search
        if q:
            params["q"] = q

        # Rank filtering (importance/impact)
        if rank_min is not None:
            params["rank.gte"] = rank_min

        try:
            response = requests.get(endpoint, headers=self.headers, params=params)
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            print(f"Error fetching events: {e}")
            if hasattr(e, 'response') and e.response is not None:
                print(f"Response: {e.response.text}")
            raise

    def get_event_details(self, event_id: str) -> Dict:
        """
        Get detailed information about a specific event

        Args:
            event_id: The PredictHQ event ID

        Returns:
            Dict containing event details
        """
        endpoint = f"{self.BASE_URL}/events/{event_id}"

        try:
            response = requests.get(endpoint, headers=self.headers)
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            print(f"Error fetching event details: {e}")
            if hasattr(e, 'response') and e.response is not None:
                print(f"Response: {e.response.text}")
            raise

    def get_event_counts(self,
                        place_id: Optional[str] = None,
                        category: Optional[List[str]] = None,
                        start_date: Optional[str] = None,
                        end_date: Optional[str] = None) -> Dict:
        """
        Get event counts (faster than fetching all events)

        Args:
            place_id: PredictHQ place ID
            category: List of categories
            start_date: Start date in ISO format
            end_date: End date in ISO format

        Returns:
            Dict containing count information
        """
        endpoint = f"{self.BASE_URL}/events/count/"

        params = {}

        if place_id:
            params["place.scope"] = place_id
        if category:
            params["category"] = ",".join(category)
        if start_date:
            params["active.gte"] = start_date
        if end_date:
            params["active.lte"] = end_date

        try:
            response = requests.get(endpoint, headers=self.headers, params=params)
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            print(f"Error fetching event counts: {e}")
            if hasattr(e, 'response') and e.response is not None:
                print(f"Response: {e.response.text}")
            raise

    def search_places(self, q: str, limit: int = 5) -> Dict:
        """
        Search for places to get place IDs

        Args:
            q: Search query (e.g., "San Francisco")
            limit: Number of results

        Returns:
            Dict containing place information
        """
        endpoint = f"{self.BASE_URL}/places/"

        params = {
            "q": q,
            "limit": limit
        }

        try:
            response = requests.get(endpoint, headers=self.headers, params=params)
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            print(f"Error searching places: {e}")
            if hasattr(e, 'response') and e.response is not None:
                print(f"Response: {e.response.text}")
            raise


def print_events(events_data: Dict, show_full_details: bool = False):
    """Pretty print event information"""
    results = events_data.get("results", [])
    count = events_data.get("count", 0)

    print(f"\nFound {count} events")
    print("-" * 80)

    for event in results:
        title = event.get("title", "N/A")
        category = event.get("category", "N/A")
        start = event.get("start", "N/A")
        end = event.get("end", "N/A")
        rank = event.get("rank", 0)
        phq_attendance = event.get("phq_attendance", 0)
        description = event.get("description", "")
        labels = event.get("labels", [])

        print(f"\nEvent: {title}")
        print(f"Category: {category}")
        print(f"Start: {start}")
        if end and end != "N/A":
            print(f"End: {end}")
        print(f"PHQ Rank: {rank} (0-100, higher = more impactful)")
        if phq_attendance:
            print(f"Predicted Attendance: {phq_attendance:,}")

        # Description
        if description:
            # Truncate long descriptions if not showing full details
            if show_full_details or len(description) <= 200:
                print(f"Description: {description}")
            else:
                print(f"Description: {description[:200]}...")

        # Labels (event tags)
        if labels and show_full_details:
            print(f"Labels: {', '.join(labels)}")

        # Location info
        location = event.get("location", [])
        if location and len(location) >= 2:
            print(f"Coordinates: {location[1]}, {location[0]}")

        # Address/venue info
        geo = event.get("geo", {})
        if geo:
            address = geo.get("address", {})
            formatted_address = address.get("formatted_address", "")
            if formatted_address:
                print(f"Address: {formatted_address}")

            # Venue name from entities
            entities = event.get("entities", [])
            for entity in entities:
                if entity.get("type") == "venue" and entity.get("formatted_address"):
                    venue_name = entity.get("name", "")
                    if venue_name:
                        print(f"Venue: {venue_name}")
                    break

        # Event URL if available
        event_id = event.get("id", "")
        if event_id and show_full_details:
            print(f"Event ID: {event_id}")


def main():
    """Example usage of the PredictHQ client"""

    # Initialize client (reads API key from PREDICTHQ_API_KEY in .env file)
    client = PredictHQClient()

    print("=" * 80)
    print("PredictHQ Event Search Examples")
    print("=" * 80)

    # Example 1: Search for events by location name (using place search first)
    print("\n\n1. Finding place ID for Atlanta, GA...")
    try:
        places = client.search_places("Atlanta")
        print(places)
        if places.get("results"):
            atlanta = places["results"][0]
            print(f"   Found: {atlanta.get('name')} (ID: {atlanta.get('id')})")

            # Now search for events in Atlanta
            print("\n   Searching for events in Atlanta...")
            results = client.search_events(
                place_id=atlanta.get('id'),
                start_date="2026-02-20",
                end_date="2026-03-20",
                category=["concerts", "sports", "festivals"],
                limit=5
            )
            print_events(results)
    except Exception as e:
        print(f"   Error: {e}")


    # Example 2: Search by coordinates (radius search)
    print("\n\n2. Searching for events near coordinates (San Francisco)...")
    try:
        results = client.search_events(
            latitude=37.7749,
            longitude=-122.4194,
            radius="25km",
            start_date="2026-02-20",
            end_date="2026-03-20",
            category=["conferences", "expos"],
            rank_min=50,  # Only show high-impact events
            limit=5
        )
        print_events(results)
    except Exception as e:
        print(f"   Error: {e}")

    # Example 3: Search by keyword
    print("\n\n3. Searching for 'music' events...")
    try:
        results = client.search_events(
            q="music",
            start_date="2026-02-20",
            end_date="2026-03-20",
            limit=5
        )
        print_events(results)

        # Show full details for the first event if available
        if results.get("results") and len(results["results"]) > 0:
            first_event = results["results"][0]
            event_id = first_event.get("id")
            print("\n   Getting full details for first event...")
            print("   " + "=" * 70)
            event_details = client.get_event_details(event_id)

            # Display full event information
            print(f"   Title: {event_details.get('title', 'N/A')}")
            print(f"   Category: {event_details.get('category', 'N/A')}")

            description = event_details.get('description', '')
            if description:
                print(f"   Description: {description}")

            labels = event_details.get('labels', [])
            if labels:
                print(f"   Labels: {', '.join(labels)}")

            # Venue/location details
            entities = event_details.get('entities', [])
            for entity in entities:
                if entity.get('type') == 'venue':
                    print(f"   Venue: {entity.get('name', 'N/A')}")
                    if entity.get('formatted_address'):
                        print(f"   Address: {entity.get('formatted_address')}")
                    break

            print(f"   Start: {event_details.get('start', 'N/A')}")
            print(f"   End: {event_details.get('end', 'N/A')}")
            print(f"   PHQ Rank: {event_details.get('rank', 0)}")

            phq_attendance = event_details.get('phq_attendance', 0)
            if phq_attendance:
                print(f"   Predicted Attendance: {phq_attendance:,}")

            print("   " + "=" * 70)

    except Exception as e:
        print(f"   Error: {e}")

    # Example 4: Get event counts
    print("\n\n4. Getting event counts for concerts...")
    try:
        counts = client.get_event_counts(
            category=["concerts"],
            start_date="2026-02-20",
            end_date="2026-03-20"
        )
        print(f"   Total concerts in date range: {counts.get('count', 0)}")
    except Exception as e:
        print(f"   Error: {e}")

    print("\n" + "=" * 80)
    print("Done!")
    print("=" * 80)
