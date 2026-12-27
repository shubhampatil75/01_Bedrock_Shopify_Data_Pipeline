"""
Simple helper functions to talk to the Shopify Admin API.

Every function here handles:
  1. Adding your login token automatically
  2. Waiting and retrying if Shopify says "slow down" (HTTP 429)
  3. Reading multiple pages of results when there are many records
"""

import time
import requests

from src.shopify_auth import get_admin_base_url, get_auth_headers


def send_request(method, url, json_data=None, params=None):
    """Send a request to Shopify and retry gently if rate-limited (429)."""
    for attempt in range(1, 7):
        headers = get_auth_headers()
        response = requests.request(
            method,
            url,
            headers=headers,
            json=json_data,
            params=params,
            timeout=30,
        )

        # Shopify dev stores limit how fast we can send requests.
        # HTTP 429 means "Too Many Requests — please wait a few seconds."
        if response.status_code == 429:
            wait_time = 5 * attempt
            print("    Shopify asked us to slow down (429). Waiting", wait_time, "seconds...")
            time.sleep(wait_time)
            continue

        # Temporary Shopify server glitch -> wait a moment and try again.
        if response.status_code >= 500:
            print("    Shopify temporary error", response.status_code, "- retrying...")
            time.sleep(3)
            continue

        return response

    return response


def api_get(endpoint, params=None):
    """Read data from Shopify (GET)."""
    url = get_admin_base_url() + "/" + endpoint
    response = send_request("GET", url, params=params)
    if response.status_code != 200:
        raise RuntimeError(f"GET {endpoint} failed ({response.status_code}): {response.text}")
    return response.json()


def api_post(endpoint, data):
    """Create a new record in Shopify (POST)."""
    url = get_admin_base_url() + "/" + endpoint
    response = send_request("POST", url, json_data=data)
    if response.status_code not in (200, 201):
        raise RuntimeError(f"POST {endpoint} failed ({response.status_code}): {response.text}")
    return response.json()


def api_put(endpoint, data):
    """Update an existing record in Shopify (PUT)."""
    url = get_admin_base_url() + "/" + endpoint
    response = send_request("PUT", url, json_data=data)
    if response.status_code not in (200, 201):
        raise RuntimeError(f"PUT {endpoint} failed ({response.status_code}): {response.text}")
    return response.json()


def find_next_page_url(link_header):
    """
    Shopify puts the next-page link inside the 'Link' response header.
    Example: <https://store.myshopify.com/...>; rel="next"
    """
    if not link_header:
        return None

    parts = link_header.split(",")
    for part in parts:
        if 'rel="next"' in part:
            # Grab the URL between < and >
            start = part.find("<") + 1
            end = part.find(">")
            return part[start:end]

    return None


def api_get_all(endpoint, data_key, params=None):
    """Fetch ALL records across multiple pages (Shopify returns max 250 per page)."""
    url = get_admin_base_url() + "/" + endpoint
    query = dict(params or {})
    query["limit"] = 250

    all_items = []
    is_first_page = True

    while url is not None:
        if is_first_page:
            response = send_request("GET", url, params=query)
            is_first_page = False
        else:
            response = send_request("GET", url)

        if response.status_code != 200:
            raise RuntimeError(f"GET {endpoint} failed ({response.status_code}): {response.text}")
        page_items = response.json().get(data_key, [])
        all_items.extend(page_items)

        url = find_next_page_url(response.headers.get("Link", ""))
        if url:
            time.sleep(0.5)

    return all_items
