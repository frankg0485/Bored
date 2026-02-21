#!/usr/bin/env python3
"""
Google Places API Client
Fetches places from Google Places API (New) using nearby search
"""

import os
import requests
from typing import Optional, Dict, List
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()


class GooglePlacesClient:
    """Client for interacting with the Google Places API (New)"""

    BASE_URL = "https://places.googleapis.com/v1"

    def __init__(self, api_key: Optional[str] = None):
        """
        Initialize the Google Places client

        Args:
            api_key: Your Google Places API key. If not provided, reads from GOOGLE_PLACES_API_KEY in .env file
        """
        self.api_key = api_key or os.getenv("GOOGLE_PLACES_API_KEY")
        if not self.api_key:
            raise ValueError("API key must be provided or set as GOOGLE_PLACES_API_KEY in .env file")

        self.headers = {
            "X-Goog-Api-Key": self.api_key,
            "Content-Type": "application/json"
        }

    def search_nearby(self,
                     latitude: float,
                     longitude: float,
                     radius: float = 5000.0,
                     included_types: Optional[List[str]] = None,
                     excluded_types: Optional[List[str]] = None,
                     max_results: int = 20,
                     rank_preference: str = "POPULARITY",
                     language: str = "en") -> Dict:
        """
        Search for places near a location

        Args:
            latitude: Latitude of the search center
            longitude: Longitude of the search center
            radius: Search radius in meters (max 50,000.0)
            included_types: List of place types to include (e.g., ["restaurant", "cafe"])
                          See: https://developers.google.com/maps/documentation/places/web-service/place-types
            excluded_types: List of place types to exclude
            max_results: Number of results to return (max 20)
            rank_preference: Either "POPULARITY" or "DISTANCE"
            language: Language code for results (e.g., "en", "es")

        Returns:
            Dict containing places and metadata
        """
        endpoint = f"{self.BASE_URL}/places:searchNearby"

        # Build the request body
        body = {
            "locationRestriction": {
                "circle": {
                    "center": {
                        "latitude": latitude,
                        "longitude": longitude
                    },
                    "radius": min(radius, 50000.0)  # Cap at 50km
                }
            },
            "maxResultCount": min(max_results, 20),  # API max is 20
            "rankPreference": rank_preference,
            "languageCode": language
        }

        # Add type filters if provided
        if included_types:
            body["includedTypes"] = included_types
        if excluded_types:
            body["excludedTypes"] = excluded_types

        # Request comprehensive field mask
        # Organized by SKU tier (Basic, Standard, Advanced)
        field_mask = [
            # Basic fields (always available)
            "places.id",
            "places.name",
            "places.displayName",
            "places.types",
            "places.primaryType",
            "places.location",
            "places.formattedAddress",
            "places.addressComponents",
            "places.shortFormattedAddress",
            "places.googleMapsUri",
            "places.websiteUri",
            "places.businessStatus",

            # Standard fields (contact & atmosphere)
            "places.nationalPhoneNumber",
            "places.internationalPhoneNumber",
            "places.currentOpeningHours",
            "places.regularOpeningHours",
            "places.utcOffsetMinutes",
            "places.priceLevel",
            "places.rating",
            "places.userRatingCount",
            "places.iconMaskBaseUri",
            "places.iconBackgroundColor",

            # Advanced fields (photos, reviews)
            "places.photos",
            "places.editorialSummary",
            "places.reviews",
        ]

        headers = self.headers.copy()
        headers["X-Goog-FieldMask"] = ",".join(field_mask)

        try:
            response = requests.post(endpoint, headers=headers, json=body)
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            print(f"Error fetching places: {e}")
            if hasattr(e, 'response') and e.response is not None:
                print(f"Response: {e.response.text}")
            raise

    def search_text(self,
                   text_query: str,
                   latitude: Optional[float] = None,
                   longitude: Optional[float] = None,
                   radius: Optional[float] = None,
                   included_types: Optional[List[str]] = None,
                   max_results: int = 20,
                   rank_preference: str = "RELEVANCE",
                   language: str = "en") -> Dict:
        """
        Search for places using a text query

        Args:
            text_query: Text query to search for (e.g., "pizza restaurants in Atlanta")
            latitude: Optional latitude to bias results
            longitude: Optional longitude to bias results
            radius: Optional search radius in meters (requires lat/lng)
            included_types: List of place types to include
            max_results: Number of results to return (max 20)
            rank_preference: Either "RELEVANCE" or "DISTANCE"
            language: Language code for results

        Returns:
            Dict containing places and metadata
        """
        endpoint = f"{self.BASE_URL}/places:searchText"

        # Build the request body
        body = {
            "textQuery": text_query,
            "maxResultCount": min(max_results, 20),
            "rankPreference": rank_preference,
            "languageCode": language
        }

        # Add location bias if coordinates provided
        if latitude is not None and longitude is not None:
            if radius:
                # Use circle restriction if radius provided
                body["locationRestriction"] = {
                    "circle": {
                        "center": {
                            "latitude": latitude,
                            "longitude": longitude
                        },
                        "radius": min(radius, 50000.0)
                    }
                }
            else:
                # Use location bias without hard restriction
                body["locationBias"] = {
                    "circle": {
                        "center": {
                            "latitude": latitude,
                            "longitude": longitude
                        },
                        "radius": 5000.0  # Default 5km bias
                    }
                }

        # Add type filters if provided
        if included_types:
            body["includedTypes"] = included_types

        # Request comprehensive field mask
        field_mask = [
            "places.id",
            "places.name",
            "places.displayName",
            "places.types",
            "places.primaryType",
            "places.location",
            "places.formattedAddress",
            "places.shortFormattedAddress",
            "places.googleMapsUri",
            "places.websiteUri",
            "places.businessStatus",
            "places.nationalPhoneNumber",
            "places.internationalPhoneNumber",
            "places.currentOpeningHours",
            "places.regularOpeningHours",
            "places.priceLevel",
            "places.rating",
            "places.userRatingCount",
            "places.photos",
            "places.editorialSummary",
            "places.reviews",
        ]

        headers = self.headers.copy()
        headers["X-Goog-FieldMask"] = ",".join(field_mask)

        try:
            response = requests.post(endpoint, headers=headers, json=body)
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            print(f"Error fetching places: {e}")
            if hasattr(e, 'response') and e.response is not None:
                print(f"Response: {e.response.text}")
            raise

    def get_place_details(self, place_id: str, language: str = "en") -> Dict:
        """
        Get detailed information about a specific place

        Args:
            place_id: The Google Places ID (e.g., "places/ChIJN1t_tDeuEmsRUsoyG83frY4")
            language: Language code for results

        Returns:
            Dict containing place details
        """
        # Ensure place_id has the correct format
        if not place_id.startswith("places/"):
            place_id = f"places/{place_id}"

        endpoint = f"{self.BASE_URL}/{place_id}"

        # Request comprehensive field mask
        field_mask = [
            "id",
            "name",
            "displayName",
            "types",
            "primaryType",
            "location",
            "formattedAddress",
            "addressComponents",
            "shortFormattedAddress",
            "googleMapsUri",
            "websiteUri",
            "businessStatus",
            "nationalPhoneNumber",
            "internationalPhoneNumber",
            "currentOpeningHours",
            "regularOpeningHours",
            "utcOffsetMinutes",
            "priceLevel",
            "rating",
            "userRatingCount",
            "photos",
            "editorialSummary",
            "reviews",
            "primaryTypeDisplayName",
            "iconMaskBaseUri",
            "iconBackgroundColor",
        ]

        headers = self.headers.copy()
        headers["X-Goog-FieldMask"] = ",".join(field_mask)

        params = {
            "languageCode": language
        }

        try:
            response = requests.get(endpoint, headers=headers, params=params)
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            print(f"Error fetching place details: {e}")
            if hasattr(e, 'response') and e.response is not None:
                print(f"Response: {e.response.text}")
            raise

    def get_photo_url(self, photo_name: str, max_width: int = 400, max_height: int = 400) -> str:
        """
        Generate a URL for a place photo

        Args:
            photo_name: Photo name from places.photos[].name
            max_width: Maximum width in pixels (1-4800)
            max_height: Maximum height in pixels (1-4800)

        Returns:
            URL string for the photo
        """
        # Clean the photo_name if it already includes the path
        if photo_name.startswith("places/"):
            photo_resource = photo_name
        else:
            photo_resource = f"places/{photo_name}"

        return f"{self.BASE_URL}/{photo_resource}/media?key={self.api_key}&maxWidthPx={max_width}&maxHeightPx={max_height}"


def print_places(places_data: Dict, show_full_details: bool = False):
    """Pretty print place information"""
    places = places_data.get("places", [])
    count = len(places)

    print(f"\nFound {count} places")
    print("-" * 80)

    for place in places:
        display_name = place.get("displayName", {})
        name = display_name.get("text", "N/A") if isinstance(display_name, dict) else place.get("name", "N/A")

        types = place.get("types", [])
        primary_type = place.get("primaryType", "")

        address = place.get("formattedAddress", place.get("shortFormattedAddress", "N/A"))
        rating = place.get("rating", "N/A")
        user_ratings = place.get("userRatingCount", 0)
        price_level = place.get("priceLevel", "")
        business_status = place.get("businessStatus", "")

        print(f"\nPlace: {name}")
        print(f"Type: {primary_type}")
        if types and show_full_details:
            print(f"All Types: {', '.join(types[:5])}")
        print(f"Address: {address}")

        if rating != "N/A":
            print(f"Rating: {rating}/5.0 ({user_ratings:,} reviews)")

        if price_level:
            print(f"Price Level: {price_level}")

        if business_status and business_status != "OPERATIONAL":
            print(f"Status: {business_status}")

        # Location coordinates
        location = place.get("location", {})
        if location:
            lat = location.get("latitude", "")
            lng = location.get("longitude", "")
            if lat and lng:
                print(f"Coordinates: {lat}, {lng}")

        # Contact info
        if show_full_details:
            phone = place.get("nationalPhoneNumber", place.get("internationalPhoneNumber", ""))
            if phone:
                print(f"Phone: {phone}")

            website = place.get("websiteUri", "")
            if website:
                print(f"Website: {website}")

            maps_uri = place.get("googleMapsUri", "")
            if maps_uri:
                print(f"Google Maps: {maps_uri}")

        # Opening hours
        opening_hours = place.get("currentOpeningHours", place.get("regularOpeningHours", {}))
        if opening_hours and show_full_details:
            weekday_descriptions = opening_hours.get("weekdayDescriptions", [])
            if weekday_descriptions:
                print("Hours:")
                for desc in weekday_descriptions[:3]:  # Show first 3 days
                    print(f"  {desc}")
                if len(weekday_descriptions) > 3:
                    print(f"  ... and {len(weekday_descriptions) - 3} more days")

        # Editorial summary
        editorial = place.get("editorialSummary", {})
        if editorial and isinstance(editorial, dict):
            summary = editorial.get("text", "")
            if summary:
                if show_full_details or len(summary) <= 150:
                    print(f"Summary: {summary}")
                else:
                    print(f"Summary: {summary[:150]}...")

        # Photos
        photos = place.get("photos", [])
        if photos and show_full_details:
            print(f"Photos: {len(photos)} available")

        # Place ID
        place_id = place.get("id", "")
        if place_id and show_full_details:
            print(f"Place ID: {place_id}")


def main():
    """Example usage of the Google Places client"""

    # Initialize client (reads API key from GOOGLE_PLACES_API_KEY in .env file)
    client = GooglePlacesClient()

    # Atlanta coordinates
    atlanta_lat = 33.7490
    atlanta_lng = -84.3880

    print("=" * 80)
    print("Google Places API Search Examples")
    print("=" * 80)

    # Example 1: Search for restaurants near Atlanta
    print("\n\n1. Searching for restaurants near Atlanta...")
    try:
        results = client.search_nearby(
            latitude=atlanta_lat,
            longitude=atlanta_lng,
            radius=5000.0,  # 5km radius
            included_types=["restaurant"],
            max_results=5,
            rank_preference="POPULARITY"
        )
        print_places(results)
    except Exception as e:
        print(f"   Error: {e}")

    # Example 2: Search for attractions and museums
    print("\n\n2. Searching for tourist attractions and museums...")
    try:
        results = client.search_nearby(
            latitude=atlanta_lat,
            longitude=atlanta_lng,
            radius=10000.0,  # 10km radius
            included_types=["tourist_attraction", "museum", "art_gallery"],
            max_results=5,
            rank_preference="POPULARITY"
        )
        print_places(results)
    except Exception as e:
        print(f"   Error: {e}")

    # Example 3: Text search
    print("\n\n3. Searching for 'coffee shops in Atlanta'...")
    try:
        results = client.search_text(
            text_query="coffee shops in Atlanta Georgia",
            latitude=atlanta_lat,
            longitude=atlanta_lng,
            radius=3000.0,
            max_results=5
        )
        print_places(results)

        # Get detailed info for first result
        if results.get("places") and len(results["places"]) > 0:
            first_place = results["places"][0]
            place_id = first_place.get("id")
            if place_id:
                print("\n   Getting full details for first place...")
                print("   " + "=" * 70)
                details = client.get_place_details(place_id)

                display_name = details.get("displayName", {})
                name = display_name.get("text", "N/A") if isinstance(display_name, dict) else details.get("name", "N/A")

                print(f"   Name: {name}")
                print(f"   Type: {details.get('primaryType', 'N/A')}")
                print(f"   Address: {details.get('formattedAddress', 'N/A')}")

                rating = details.get("rating", "N/A")
                user_ratings = details.get("userRatingCount", 0)
                if rating != "N/A":
                    print(f"   Rating: {rating}/5.0 ({user_ratings:,} reviews)")

                phone = details.get("nationalPhoneNumber", "")
                if phone:
                    print(f"   Phone: {phone}")

                website = details.get("websiteUri", "")
                if website:
                    print(f"   Website: {website}")

                editorial = details.get("editorialSummary", {})
                if editorial and isinstance(editorial, dict):
                    summary = editorial.get("text", "")
                    if summary:
                        print(f"   Summary: {summary}")

                # Show photo URLs if available
                photos = details.get("photos", [])
                if photos:
                    print(f"   Photos: {len(photos)} available")
                    first_photo = photos[0]
                    photo_name = first_photo.get("name", "")
                    if photo_name:
                        photo_url = client.get_photo_url(photo_name, max_width=400, max_height=400)
                        print(f"   First Photo URL: {photo_url}")

                print("   " + "=" * 70)

    except Exception as e:
        print(f"   Error: {e}")

    # Example 4: Search for entertainment venues
    print("\n\n4. Searching for entertainment venues...")
    try:
        results = client.search_nearby(
            latitude=atlanta_lat,
            longitude=atlanta_lng,
            radius=8000.0,
            included_types=["movie_theater", "night_club", "performing_arts_theater", "bowling_alley"],
            max_results=10,
            rank_preference="POPULARITY"
        )
        print_places(results, show_full_details=True)
    except Exception as e:
        print(f"   Error: {e}")

    print("\n" + "=" * 80)
    print("Done!")
    print("=" * 80)
